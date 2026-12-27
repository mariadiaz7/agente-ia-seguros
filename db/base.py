"""
Módulo base de abstracción de datos para Seguros Horizonte S.A.
Define la interfaz abstracta que deben cumplir los clientes de bases de datos
(DuckDB, BigQuery, etc.), permitiendo desacoplar la herramienta del motor subyacente.
"""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional


class BaseDatabaseClient(ABC):
    """Interfaz abstracta para el acceso a la base de datos de pólizas y siniestros."""

    @abstractmethod
    def initialize(self, force_reload: bool = False) -> None:
        """Carga y prepara las tablas de datos en el motor de base de datos."""
        pass

    @abstractmethod
    def execute_query(
        self,
        sql: str,
        params: Optional[Dict[str, Any]] = None,
        usuario_id: Optional[str] = None,
        rol: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Ejecuta una consulta SQL de solo lectura y retorna una lista de registros.

        Args:
            sql: Consulta SQL (SELECT) a ejecutar.
            params: Parámetros opcionales para la consulta parametrizada.
            usuario_id: Identificador del usuario autenticado (ej. 'C001', 'ASE01').
            rol: Rol del usuario autenticado ('cliente' o 'asesor').

        Returns:
            Lista de diccionarios con los resultados de la consulta.
        """
        pass

    @abstractmethod
    def get_schema_info(self) -> Dict[str, Dict[str, str]]:
        """Retorna el esquema de las tablas disponibles, tipos de columnas y relaciones."""
        pass

    @staticmethod
    def is_read_only_query(sql: str) -> bool:
        """Valida rigurosamente que la sentencia SQL sea únicamente de lectura (SELECT)."""
        import re

        clean_sql = sql.strip().strip(";").strip()
        # Eliminar comentarios SQL de una línea y multilínea
        clean_sql = re.sub(r"--.*?$", "", clean_sql, flags=re.MULTILINE)
        clean_sql = re.sub(r"/\*.*?\*/", "", clean_sql, flags=re.DOTALL).strip()

        if not clean_sql:
            return False

        # Solo se permiten consultas que comiencen con SELECT o WITH (Common Table Expressions)
        if not re.match(r"^(SELECT|WITH)\b", clean_sql, re.IGNORECASE):
            return False

        # Lista de palabras clave prohibidas que mutan o alteran datos/esquema
        forbidden_keywords = [
            r"\bINSERT\b",
            r"\bUPDATE\b",
            r"\bDELETE\b",
            r"\bDROP\b",
            r"\bALTER\b",
            r"\bCREATE\b",
            r"\bTRUNCATE\b",
            r"\bATTACH\b",
            r"\bDETACH\b",
            r"\bCOPY\b",
            r"\bPRAGMA\b",
            r"\bEXEC\b",
            r"\bEXECUTE\b",
            r"\bCALL\b",
            r"\bSET\b",
            r"\bREPLACE\b",
            r"\bGRANT\b",
            r"\bREVOKE\b",
            r"\bINSTALL\b",
            r"\bLOAD\b",
        ]

        pattern = re.compile("|".join(forbidden_keywords), re.IGNORECASE)
        if pattern.search(clean_sql):
            return False

        return True
