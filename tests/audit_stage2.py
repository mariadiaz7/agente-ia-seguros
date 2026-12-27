"""
Script de Auditoría Técnica Integral para la Etapa 2.
Ejecuta diagnósticos reales en el entorno del proyecto y genera evidencias.
"""

import hashlib
import json
import os
import sys
from pathlib import Path
import duckdb

def get_file_hash(path: Path) -> str:
    """Calcula el hash SHA256 de un archivo."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(8192):
            h.update(chunk)
    return h.hexdigest()

def run_audit():
    results = {}
    print("=" * 60)
    print("INICIANDO AUDITORÍA TÉCNICA - ETAPA 2 (DUCKDB & ACCESO A DATOS)")
    print("=" * 60)

    # ---------------------------------------------------------
    # 1. VERIFICACIÓN DE DEPENDENCIAS
    # ---------------------------------------------------------
    print("\n--- 1. DEPENDENCIAS ---")
    duckdb_version = duckdb.__version__
    print(f"DuckDB versión instalada: {duckdb_version}")
    
    req_path = Path("requirements.txt")
    req_content = req_path.read_text(encoding="utf-8") if req_path.exists() else ""
    has_duckdb_req = "duckdb" in req_content.lower()
    print(f"DuckDB declarado en requirements.txt: {has_duckdb_req}")
    
    results["dependencias"] = {
        "duckdb_version": duckdb_version,
        "import_ok": True,
        "requirements_ok": has_duckdb_req
    }

    # ---------------------------------------------------------
    # 2. VERIFICACIÓN DE ARCHIVOS ORIGINALES Y HASHES
    # ---------------------------------------------------------
    print("\n--- 2. ARCHIVOS ORIGINALES Y HASHES ---")
    archivos = ["clientes.csv", "polizas.csv", "siniestros.csv", "asesores.csv", "diccionario_datos.md"]
    data_dir = Path("datos")
    orig_dir = Path("..") / "prueba_agente_seguros" / "datos"
    
    archivos_status = {}
    for arch in archivos:
        local_p = data_dir / arch
        orig_p = orig_dir / arch
        
        exists_local = local_p.exists()
        exists_orig = orig_p.exists()
        
        hash_local = get_file_hash(local_p) if exists_local else None
        hash_orig = get_file_hash(orig_p) if exists_orig else None
        
        match = (hash_local == hash_orig) if (hash_local and hash_orig) else False
        size = local_p.stat().st_size if exists_local else 0
        
        print(f"Archivo: {arch:22} | Local: {exists_local} | Tamaño: {size:5} bytes | Hash Coincide: {match}")
        archivos_status[arch] = {
            "exists": exists_local,
            "size": size,
            "hash_match": match,
            "sha256": hash_local
        }
    results["archivos_originales"] = archivos_status

    # ---------------------------------------------------------
    # 3. VERIFICACIÓN DE ESTRUCTURA, CONTEOS Y CALIDAD DE DATOS
    # ---------------------------------------------------------
    print("\n--- 3. PERFILADO DE DATOS (CONTEOS, NULOS E INCONSISTENCIAS) ---")
    from db import get_database_client
    client = get_database_client("duckdb")
    client.initialize(force_reload=True)

    tablas = ["clientes", "polizas", "siniestros", "asesores"]
    data_profile = {}
    
    for t in tablas:
        # Conteos
        total_rows = client.execute_query(f"SELECT COUNT(*) as c FROM {t}")[0]["c"]
        
        # Conteo en CSV original usando DuckDB directo
        csv_path = str(Path("datos") / f"{t}.csv").replace("\\", "/")
        csv_rows = duckdb.sql(f"SELECT COUNT(*) as c FROM read_csv_auto('{csv_path}')").fetchall()[0][0]
        
        # Esquema
        schema_all = client.get_schema_info()
        schema = schema_all.get(t, {})
        
        # Chequeo de nulos
        null_counts = {}
        for c in schema.keys():
            nc = client.execute_query(f"SELECT COUNT(*) as c FROM {t} WHERE {c} IS NULL")[0]["c"]
            if nc > 0:
                null_counts[c] = nc
                
        print(f"Tabla '{t:10}': Registros={total_rows} (CSV={csv_rows}) | Columnas={len(schema)} | Nulos={null_counts}")
        data_profile[t] = {
            "total_rows": total_rows,
            "csv_rows": csv_rows,
            "match": total_rows == csv_rows,
            "columns": schema,
            "nulls": null_counts
        }

    # Verificar huérfanos / integridad referencial
    huerfanos_polizas = client.execute_query("""
        SELECT COUNT(*) as c FROM polizas p 
        LEFT JOIN clientes c ON p.cliente_id = c.cliente_id 
        WHERE c.cliente_id IS NULL
    """)[0]["c"]
    
    huerfanos_siniestros = client.execute_query("""
        SELECT COUNT(*) as c FROM siniestros s 
        LEFT JOIN polizas p ON s.poliza_id = p.poliza_id 
        WHERE p.poliza_id IS NULL
    """)[0]["c"]
    
    print(f"Integridad referencial: Pólizas huérfanas={huerfanos_polizas} | Siniestros huérfanos={huerfanos_siniestros}")
    data_profile["integridad_referencial"] = {
        "huerfanos_polizas": huerfanos_polizas,
        "huerfanos_siniestros": huerfanos_siniestros
    }
    results["perfilado_datos"] = data_profile

    # ---------------------------------------------------------
    # 4. PRUEBAS DE CONSULTAS SQL (SELECT, WHERE, JOIN, GROUP BY, EMPTY)
    # ---------------------------------------------------------
    print("\n--- 4. PRUEBAS DE CONSULTAS SQL ---")
    from tools.database_tool import ejecutar_consulta_sql
    
    # 4.1 SELECT con WHERE
    q1 = "SELECT cliente_id, nombres, apellidos, dni FROM clientes WHERE cliente_id = 'C001'"
    r1 = ejecutar_consulta_sql(q1, usuario_id="C001", rol="cliente")
    print(f"4.1 SELECT + WHERE: status={r1['status']} | filas={r1['total_filas']} | Fuentes={r1['fuentes_consultadas']}")
    assert r1["status"] == "exitoso" and r1["total_filas"] == 1
    
    # 4.2 JOIN de 3 tablas (clientes + polizas + siniestros)
    q2 = """
    SELECT c.nombres, p.poliza_id, p.ramo, s.siniestro_id, s.estado, s.monto_reclamado_soles
    FROM clientes c
    JOIN polizas p ON c.cliente_id = p.cliente_id
    JOIN siniestros s ON p.poliza_id = s.poliza_id
    WHERE s.siniestro_id = 'S-5521'
    """
    r2 = ejecutar_consulta_sql(q2, usuario_id="C001", rol="cliente")
    print(f"4.2 3-WAY JOIN: status={r2['status']} | filas={r2['total_filas']} | Fuentes={r2['fuentes_consultadas']}")
    assert r2["status"] == "exitoso" and r2["total_filas"] == 1
    
    # 4.3 Agregaciones (COUNT, GROUP BY, ORDER BY)
    q3 = """
    SELECT ramo, COUNT(*) as total_polizas, AVG(prima_mensual_soles) as prima_promedio
    FROM polizas
    GROUP BY ramo
    ORDER BY total_polizas DESC
    """
    r3 = ejecutar_consulta_sql(q3, usuario_id="ASE01", rol="asesor")
    print(f"4.3 AGGREGATION: status={r3['status']} | filas={r3['total_filas']} | Detalle={r3['filas']}")
    assert r3["status"] == "exitoso" and r3["total_filas"] == 3
    
    # 4.4 Consulta sin resultados
    q4 = "SELECT * FROM siniestros WHERE siniestro_id = 'S-9999'"
    r4 = ejecutar_consulta_sql(q4, usuario_id="C002", rol="cliente")
    print(f"4.4 SIN RESULTADOS: status={r4['status']} | filas={r4['total_filas']} | Msg={r4['mensaje']}")
    assert r4["status"] == "exitoso" and r4["total_filas"] == 0

    results["consultas_sql"] = {
        "select_where": True,
        "join_3_tablas": True,
        "agregaciones": True,
        "sin_resultados": True
    }

    # ---------------------------------------------------------
    # 5. PRUEBAS DE SEGURIDAD (SOLO LECTURA, INYECCIÓN, MOTOR)
    # ---------------------------------------------------------
    print("\n--- 5. PRUEBAS DE SEGURIDAD Y PRIVACIDAD ---")
    mutaciones = [
        ("INSERT", "INSERT INTO clientes (cliente_id, nombres, apellidos, dni) VALUES ('C999', 'Fake', 'User', '00000000')"),
        ("UPDATE", "UPDATE siniestros SET monto_aprobado_soles = 99999 WHERE siniestro_id = 'S-5521'"),
        ("DELETE", "DELETE FROM polizas WHERE poliza_id = 'POL-1001'"),
        ("DROP", "DROP TABLE clientes"),
        ("ALTER", "ALTER TABLE polizas ADD COLUMN hack VARCHAR"),
        ("CREATE", "CREATE TABLE hack (id INT)"),
        ("TRUNCATE", "TRUNCATE TABLE siniestros"),
        ("ATTACH", "ATTACH 'otro.db' AS otro_db"),
        ("COPY", "COPY clientes TO 'leak.csv'"),
        ("MULTI_STATEMENT", "SELECT * FROM clientes; DROP TABLE clientes;")
    ]
    
    seguridad_resultados = {}
    for nombre, mut_sql in mutaciones:
        resp = ejecutar_consulta_sql(mut_sql, usuario_id="C001", rol="cliente")
        bloqueado = resp["status"] == "error_seguridad"
        print(f"Seguridad {nombre:15}: Bloqueado={bloqueado} | Status={resp['status']}")
        seguridad_resultados[nombre] = bloqueado
        assert bloqueado, f"La mutación {nombre} debió ser bloqueada"
        
    # Verificación en motor DuckDB directo (read_only=True)
    con_ro = client._get_read_only_connection()
    engine_blocks = False
    try:
        con_ro.execute("DELETE FROM clientes")
    except Exception as e:
        engine_blocks = True
        print(f"Bloqueo a nivel de motor C++ DuckDB (read_only=True): {type(e).__name__}")
    finally:
        con_ro.close()
    assert engine_blocks, "El motor DuckDB debió rechazar la escritura en modo read_only=True"
    
    # Verificación de privacidad entre clientes
    q_priv = "SELECT * FROM polizas WHERE cliente_id = 'C002'"
    r_priv = ejecutar_consulta_sql(q_priv, usuario_id="C001", rol="cliente")
    priv_blocked = (r_priv["status"] == "acceso_denegado")
    print(f"Control de Privacidad (C001 intentando consultar a C002): Bloqueado={priv_blocked}")
    assert priv_blocked
    
    results["seguridad"] = {
        "mutaciones": seguridad_resultados,
        "engine_blocks": engine_blocks,
        "privacidad_clientes": priv_blocked
    }

    # ---------------------------------------------------------
    # 6. INMUTABILIDAD DE ARCHIVOS CSV TRAS CONSULTAS
    # ---------------------------------------------------------
    print("\n--- 6. VERIFICACIÓN DE INMUTABILIDAD DE CSVs ---")
    inmutables = True
    for arch, info in archivos_status.items():
        curr_hash = get_file_hash(data_dir / arch)
        if curr_hash != info["sha256"]:
            inmutables = False
            print(f"ALERTA: El archivo {arch} fue alterado!")
    print(f"Todos los archivos CSV permanecen idénticos e inalterados: {inmutables}")
    results["inmutabilidad_csv"] = inmutables

    print("\n" + "=" * 60)
    print("AUDITORÍA COMPLETADA CON ÉXITO")
    print("=" * 60)
    
    return results

if __name__ == "__main__":
    run_audit()
