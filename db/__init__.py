"""
Fábrica de clientes de bases de datos para Seguros Horizonte S.A.
Permite alternar entre motores (DuckDB o BigQuery) de manera transparente.
"""

import os
from typing import Optional
from db.base import BaseDatabaseClient
from db.duckdb_client import DuckDBClient

_default_client: Optional[BaseDatabaseClient] = None

def get_database_client(engine: Optional[str] = None) -> BaseDatabaseClient:
    """Retorna una instancia configurada del cliente de base de datos activo.

    Args:
        engine: 'duckdb' (por defecto) o 'bigquery'. Si no se pasa, lee la variable DB_ENGINE.

    Returns:
        Instancia de BaseDatabaseClient lista para ejecutar consultas.
    """
    global _default_client
    selected_engine = (engine or os.getenv("DB_ENGINE", "duckdb")).lower().strip()

    if selected_engine == "duckdb":
        if _default_client is None or not isinstance(_default_client, DuckDBClient):
            _default_client = DuckDBClient()
            _default_client.initialize()
        return _default_client

    elif selected_engine == "bigquery":
        from db.bigquery_client import BigQueryClient
        return BigQueryClient()

    else:
        raise ValueError(f"Motor de base de datos no soportado: '{selected_engine}'. Use 'duckdb' o 'bigquery'.")
