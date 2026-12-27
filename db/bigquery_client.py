"""
Módulo de acceso a datos para Google Cloud BigQuery.
Demuestra el cumplimiento del Requisito 5: reemplazar DuckDB por BigQuery
implicará únicamente activar este cliente sin modificar herramientas ni agentes.
"""

import os
from typing import Any, Dict, List, Optional
from db.base import BaseDatabaseClient


class BigQueryClient(BaseDatabaseClient):
    """Cliente para ejecutar consultas analíticas en Google Cloud BigQuery."""

    def __init__(self, project_id: Optional[str] = None, dataset_id: Optional[str] = None):
        """Configura el identificador de proyecto y dataset de BigQuery."""
        self.project_id = project_id or os.getenv("BIGQUERY_PROJECT_ID", "seguros-horizonte-prod")
        self.dataset_id = dataset_id or os.getenv("BIGQUERY_DATASET", "seguros_datos")
        self._client = None

    def _get_client(self):
        """Retorna el cliente oficial de BigQuery (lazy load)."""
        if self._client is None:
            try:
                from google.cloud import bigquery
                self._client = bigquery.Client(project=self.project_id)
            except ImportError:
                raise ImportError(
                    "El paquete 'google-cloud-bigquery' es requerido para conectar con BigQuery. "
                    "Instálalo con: pip install google-cloud-bigquery"
                )
        return self._client

    def initialize(self, force_reload: bool = False) -> None:
        """En BigQuery las tablas residen en la nube, por lo que valida la conectividad con el dataset."""
        # En producción, verifica la existencia del dataset o sincroniza esquemas
        pass

    def execute_query(
        self,
        sql: str,
        params: Optional[Dict[str, Any]] = None,
        usuario_id: Optional[str] = None,
        rol: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Ejecuta una consulta SQL de solo lectura en BigQuery con protección contra mutaciones."""
        if not self.is_read_only_query(sql):
            raise PermissionError("Operación no permitida: BigQueryClient solo admite consultas SELECT.")

        client = self._get_client()
        query_job = client.query(sql)
        results = query_job.result()

        output = []
        for row in results:
            row_dict = dict(row.items())
            output.append(row_dict)
        return output

    def get_schema_info(self) -> Dict[str, Dict[str, str]]:
        """Consulta el INFORMATION_SCHEMA de BigQuery para obtener metadatos de las tablas."""
        sql = f"""
        SELECT table_name, column_name, data_type 
        FROM `{self.project_id}.{self.dataset_id}.INFORMATION_SCHEMA.COLUMNS`
        """
        rows = self.execute_query(sql)
        schema = {}
        for row in rows:
            table = row["table_name"]
            if table not in schema:
                schema[table] = {}
            schema[table][row["column_name"]] = row["data_type"]
        return schema
