"""
Acceso directo a la herramienta database_tool para el agente de Seguros Horizonte S.A.
Reexporta las funciones principales desde tools.database_tool.
"""

from tools.database_tool import (
    ejecutar_consulta_sql,
    obtener_esquema_tablas,
)

__all__ = ["ejecutar_consulta_sql", "obtener_esquema_tablas"]
