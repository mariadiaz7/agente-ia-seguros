"""
Implementación de la capa de acceso a datos utilizando DuckDB.
Carga los archivos CSV de clientes, pólizas, siniestros y asesores respetando
el diccionario de datos y las relaciones de clave foránea.
Garantiza el modo de solo lectura (read-only) a nivel de motor y aplicación.
"""

import os
from pathlib import Path
from typing import Any, Dict, List, Optional
import duckdb

from db.base import BaseDatabaseClient


class DuckDBClient(BaseDatabaseClient):
    """Cliente de base de datos embebida con DuckDB para Seguros Horizonte S.A."""

    def __init__(self, data_dir: Optional[str] = None, db_path: Optional[str] = None):
        """Inicializa las rutas y el estado del cliente."""
        self.project_root = Path(__file__).resolve().parent.parent
        self.data_dir = Path(data_dir) if data_dir else (self.project_root / "datos")
        self.db_path = Path(db_path) if db_path else (self.project_root / "seguros_horizonte.duckdb")
        self._is_initialized = False

    def initialize(self, force_reload: bool = False) -> None:
        """Crea las tablas relacionales y carga los CSVs con tipado estricto."""
        if self._is_initialized and not force_reload and self.db_path.exists():
            return

        # Si se fuerza la recarga y existe el archivo, se elimina
        if force_reload and self.db_path.exists():
            try:
                os.remove(self.db_path)
            except OSError:
                pass

        # Conectar en modo escritura para inicializar el esquema y cargar datos
        con = duckdb.connect(str(self.db_path), read_only=False)

        try:
            # 1. Tabla de Clientes
            con.execute("""
            CREATE TABLE IF NOT EXISTS clientes (
                cliente_id VARCHAR PRIMARY KEY,
                nombres VARCHAR NOT NULL,
                apellidos VARCHAR NOT NULL,
                dni VARCHAR NOT NULL,
                fecha_nacimiento DATE,
                distrito VARCHAR,
                telefono VARCHAR,
                email VARCHAR,
                fecha_alta DATE
            );
            """)

            # 2. Tabla de Pólizas (FK -> clientes.cliente_id)
            con.execute("""
            CREATE TABLE IF NOT EXISTS polizas (
                poliza_id VARCHAR PRIMARY KEY,
                cliente_id VARCHAR NOT NULL REFERENCES clientes(cliente_id),
                ramo VARCHAR NOT NULL,
                producto VARCHAR NOT NULL,
                fecha_inicio DATE NOT NULL,
                fecha_fin DATE NOT NULL,
                prima_mensual_soles DOUBLE,
                suma_asegurada_soles DOUBLE,
                deducible_soles DOUBLE,
                estado VARCHAR NOT NULL,
                placa_vehiculo VARCHAR
            );
            """)

            # 3. Tabla de Siniestros (FK -> polizas.poliza_id)
            con.execute("""
            CREATE TABLE IF NOT EXISTS siniestros (
                siniestro_id VARCHAR PRIMARY KEY,
                poliza_id VARCHAR NOT NULL REFERENCES polizas(poliza_id),
                fecha_ocurrencia DATE NOT NULL,
                fecha_aviso DATE NOT NULL,
                tipo_evento VARCHAR NOT NULL,
                descripcion VARCHAR,
                monto_reclamado_soles DOUBLE,
                monto_aprobado_soles DOUBLE,
                estado VARCHAR NOT NULL,
                motivo_rechazo VARCHAR,
                clausula_referencia VARCHAR,
                fecha_ultima_actualizacion DATE
            );
            """)

            # 4. Tabla de Asesores
            con.execute("""
            CREATE TABLE IF NOT EXISTS asesores (
                asesor_id VARCHAR PRIMARY KEY,
                nombres VARCHAR NOT NULL,
                apellidos VARCHAR NOT NULL,
                rol VARCHAR NOT NULL,
                email VARCHAR NOT NULL
            );
            """)

            # Carga de datos desde CSV usando rutas absolutas normalizadas
            ruta_clientes = str(self.data_dir / "clientes.csv").replace("\\", "/")
            ruta_polizas = str(self.data_dir / "polizas.csv").replace("\\", "/")
            ruta_siniestros = str(self.data_dir / "siniestros.csv").replace("\\", "/")
            ruta_asesores = str(self.data_dir / "asesores.csv").replace("\\", "/")

            con.execute(f"""
            DELETE FROM siniestros;
            DELETE FROM polizas;
            DELETE FROM clientes;
            DELETE FROM asesores;

            INSERT INTO clientes 
            SELECT 
                cliente_id, 
                nombres, 
                apellidos, 
                CAST(dni AS VARCHAR) as dni, 
                fecha_nacimiento, 
                distrito, 
                CAST(telefono AS VARCHAR) as telefono, 
                email, 
                fecha_alta 
            FROM read_csv_auto('{ruta_clientes}');

            INSERT INTO polizas 
            SELECT 
                poliza_id, 
                cliente_id, 
                ramo, 
                producto, 
                fecha_inicio, 
                fecha_fin, 
                prima_mensual_soles, 
                suma_asegurada_soles, 
                deducible_soles, 
                estado, 
                placa_vehiculo 
            FROM read_csv_auto('{ruta_polizas}');

            INSERT INTO siniestros 
            SELECT 
                siniestro_id, 
                poliza_id, 
                fecha_ocurrencia, 
                fecha_aviso, 
                tipo_evento, 
                descripcion, 
                monto_reclamado_soles, 
                monto_aprobado_soles, 
                estado, 
                motivo_rechazo, 
                clausula_referencia, 
                fecha_ultima_actualizacion 
            FROM read_csv_auto('{ruta_siniestros}');

            INSERT INTO asesores 
            SELECT 
                asesor_id, 
                nombres, 
                apellidos, 
                rol, 
                email 
            FROM read_csv_auto('{ruta_asesores}');
            """)

        finally:
            con.close()

        self._is_initialized = True

    def _get_read_only_connection(self):
        """Abre y retorna una conexión físicamente restringida a solo lectura."""
        if not self._is_initialized or not self.db_path.exists():
            self.initialize()
        return duckdb.connect(str(self.db_path), read_only=True)

    def execute_query(
        self,
        sql: str,
        params: Optional[Dict[str, Any]] = None,
        usuario_id: Optional[str] = None,
        rol: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Ejecuta una consulta SQL de solo lectura con doble capa de protección."""
        # Capa 1: Validación sintáctica y léxica
        if not self.is_read_only_query(sql):
            raise PermissionError(
                "Operación rechazada: Solo se permiten sentencias SQL de lectura (SELECT / WITH). "
                "Cualquier intento de mutación (INSERT, UPDATE, DELETE, DROP, etc.) está prohibido."
            )

        # Capa 2: Conexión protegida por el motor DuckDB (read_only=True)
        con = self._get_read_only_connection()
        try:
            if params:
                cursor = con.execute(sql, params)
            else:
                cursor = con.execute(sql)

            columns = [desc[0] for desc in cursor.description]
            rows = cursor.fetchall()

            results = []
            for row in rows:
                row_dict = {}
                for col_name, val in zip(columns, row):
                    # Convertir fechas a string ISO para serialización JSON segura
                    if hasattr(val, "isoformat"):
                        val = val.isoformat()
                    row_dict[col_name] = val
                results.append(row_dict)

            return results
        finally:
            con.close()

    def get_schema_info(self) -> Dict[str, Dict[str, str]]:
        """Retorna metadatos de las tablas para contextualizar al agente."""
        con = self._get_read_only_connection()
        schema_info = {}
        try:
            tables = ["clientes", "polizas", "siniestros", "asesores"]
            for table in tables:
                rows = con.execute(f"DESCRIBE {table}").fetchall()
                schema_info[table] = {row[0]: row[1] for row in rows}
            return schema_info
        finally:
            con.close()
