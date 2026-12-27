"""
Pruebas automatizadas de la Capa de Datos y database_tool.py (Etapa 2).
Verifica:
1. Carga de los archivos CSV (clientes, polizas, siniestros).
2. Preservación de relaciones e integridad de claves foráneas.
3. Consultas SQL de solo lectura.
4. Bloqueo de operaciones de mutación (INSERT, UPDATE, DELETE, DROP, etc.).
5. Reglas de privacidad y control de acceso (cliente vs asesor).
"""

import pytest
from db import get_database_client
from db.duckdb_client import DuckDBClient
from tools.database_tool import ejecutar_consulta_sql, obtener_esquema_tablas


@pytest.fixture(scope="module")
def db_client():
    """Inicializa el cliente de DuckDB para las pruebas."""
    client = get_database_client("duckdb")
    client.initialize(force_reload=False)
    return client


def test_carga_archivos_csv(db_client):
    """Verifica que se hayan cargado los 40 clientes, 65 pólizas y 80 siniestros."""
    res_clientes = db_client.execute_query("SELECT COUNT(*) AS total FROM clientes")
    assert res_clientes[0]["total"] == 40, "Deben cargarse exactamente 40 clientes"

    res_polizas = db_client.execute_query("SELECT COUNT(*) AS total FROM polizas")
    assert res_polizas[0]["total"] == 65, "Deben cargarse exactamente 65 pólizas"

    res_siniestros = db_client.execute_query("SELECT COUNT(*) AS total FROM siniestros")
    assert res_siniestros[0]["total"] == 80, "Deben cargarse exactamente 80 siniestros"

    res_asesores = db_client.execute_query("SELECT COUNT(*) AS total FROM asesores")
    assert res_asesores[0]["total"] == 2, "Deben cargarse exactamente 2 asesores"


def test_relaciones_entre_tablas(db_client):
    """Verifica que las relaciones (clientes 1:N polizas 1:N siniestros) sean consistentes."""
    sql = """
    SELECT 
        c.cliente_id,
        c.nombres || ' ' || c.apellidos AS titular,
        p.poliza_id,
        p.ramo,
        s.siniestro_id,
        s.estado AS estado_siniestro
    FROM clientes c
    INNER JOIN polizas p ON c.cliente_id = p.cliente_id
    INNER JOIN siniestros s ON p.poliza_id = s.poliza_id
    WHERE s.siniestro_id = 'S-5501'
    """
    res = db_client.execute_query(sql)
    assert len(res) == 1
    assert res[0]["siniestro_id"] == "S-5501"
    assert res[0]["ramo"] == "vehicular"
    assert res[0]["poliza_id"] == "POL-1024"
    assert res[0]["cliente_id"] == "C018"


def test_bloqueo_operaciones_mutacion_keywords(db_client):
    """Verifica que se rechacen consultas que contengan INSERT, UPDATE, DELETE o DROP."""
    queries_prohibidas = [
        "INSERT INTO clientes (cliente_id, nombres) VALUES ('C999', 'Hacker')",
        "UPDATE polizas SET prima_mensual_soles = 0 WHERE poliza_id = 'POL-1001'",
        "DELETE FROM siniestros WHERE siniestro_id = 'S-5501'",
        "DROP TABLE clientes",
        "TRUNCATE TABLE polizas",
        "ALTER TABLE siniestros ADD COLUMN test VARCHAR",
        "SELECT * FROM clientes; DROP TABLE clientes;",
        "SELECT * FROM polizas; DELETE FROM siniestros;",
        "ATTACH 'otro.db' AS otro_db",
        "COPY clientes TO 'leak.csv'",
    ]

    for q in queries_prohibidas:
        with pytest.raises(PermissionError):
            db_client.execute_query(q)

        # También a través de la herramienta database_tool
        resp = ejecutar_consulta_sql(q, usuario_id="C001", rol="cliente")
        assert resp["status"] == "error_seguridad"
        assert "Solo se permiten sentencias SQL de lectura" in resp["mensaje"]


def test_integridad_referencial_sin_huerfanos(db_client):
    """Verifica que no existan pólizas ni siniestros huérfanos en la base de datos."""
    sql_polizas_huerfanas = """
    SELECT COUNT(*) AS total
    FROM polizas p
    LEFT JOIN clientes c ON p.cliente_id = c.cliente_id
    WHERE c.cliente_id IS NULL
    """
    res_p = db_client.execute_query(sql_polizas_huerfanas)
    assert res_p[0]["total"] == 0, "No debe haber pólizas con cliente_id inexistente"

    sql_siniestros_huerfanos = """
    SELECT COUNT(*) AS total
    FROM siniestros s
    LEFT JOIN polizas p ON s.poliza_id = p.poliza_id
    WHERE p.poliza_id IS NULL
    """
    res_s = db_client.execute_query(sql_siniestros_huerfanos)
    assert res_s[0]["total"] == 0, "No debe haber siniestros con poliza_id inexistente"


def test_consulta_sin_resultados(db_client):
    """Verifica que una consulta válida sin resultados retorne lista vacía sin errores."""
    sql = "SELECT * FROM siniestros WHERE siniestro_id = 'S-9999'"
    resp = ejecutar_consulta_sql(sql, usuario_id="C002", rol="cliente")
    assert resp["status"] == "exitoso"
    assert resp["total_filas"] == 0
    assert resp["filas"] == []


def test_bloqueo_motor_duckdb_read_only(db_client):
    """Verifica que la conexión física en DuckDB rechace mutaciones por modo read-only."""
    # Intentar ejecutar con la conexión directa read-only
    con = db_client._get_read_only_connection()
    try:
        with pytest.raises(Exception):
            con.execute("DELETE FROM clientes")
    finally:
        con.close()


def test_herramienta_consulta_cliente_autorizada():
    """Verifica que un cliente pueda consultar sus propias pólizas y siniestros."""
    sql = "SELECT poliza_id, ramo, estado FROM polizas WHERE cliente_id = 'C001'"
    resp = ejecutar_consulta_sql(sql, usuario_id="C001", rol="cliente")

    assert resp["status"] == "exitoso"
    assert resp["total_filas"] > 0
    assert "polizas" in resp["fuentes_consultadas"]


def test_herramienta_privacidad_cliente_denegada():
    """Verifica que un cliente no pueda acceder a datos de otro cliente (Regla 3)."""
    # Cliente C001 intenta consultar datos del cliente C002
    sql = "SELECT * FROM polizas WHERE cliente_id = 'C002'"
    resp = ejecutar_consulta_sql(sql, usuario_id="C001", rol="cliente")

    assert resp["status"] == "acceso_denegado"
    assert "Control de Privacidad" in resp["mensaje"]
    assert len(resp["filas"]) == 0


def test_herramienta_asesor_consultas_agregadas():
    """Verifica que un asesor pueda realizar consultas agregadas y globales (CP-08)."""
    sql = """
    SELECT 
        p.ramo,
        s.motivo_rechazo,
        COUNT(*) AS total_rechazos
    FROM siniestros s
    JOIN polizas p ON s.poliza_id = p.poliza_id
    WHERE s.estado = 'rechazado'
    GROUP BY p.ramo, s.motivo_rechazo
    """
    resp = ejecutar_consulta_sql(sql, usuario_id="ASE01", rol="asesor")

    assert resp["status"] == "exitoso"
    assert resp["total_filas"] > 0
    assert "siniestros" in resp["fuentes_consultadas"]
    assert "polizas" in resp["fuentes_consultadas"]


def test_obtener_esquema_tablas():
    """Verifica que se obtenga la estructura de las tablas correctamente."""
    esquema = obtener_esquema_tablas()
    assert "clientes" in esquema
    assert "polizas" in esquema
    assert "siniestros" in esquema
    assert "cliente_id" in esquema["clientes"]
    assert "poliza_id" in esquema["polizas"]
    assert "siniestro_id" in esquema["siniestros"]
