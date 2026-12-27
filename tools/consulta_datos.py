"""
Herramienta 1: Consulta de datos.
Permite al agente ejecutar consultas SQL de solo lectura sobre las tablas
de clientes, pólizas y siniestros con soporte para DuckDB y BigQuery,
vinculada al contexto de sesión autenticada.
"""

from typing import Any, Dict, Optional
from tools.database_tool import ejecutar_consulta_sql, obtener_esquema_tablas


def consultar_datos_sql(
    consulta_sql: str,
    usuario_id: Optional[str] = None,
    rol: Optional[str] = None,
) -> Dict[str, Any]:
    """Ejecuta una consulta SQL de solo lectura aplicando reglas de privacidad y validación.

    Args:
        consulta_sql: Sentencia SQL SELECT a ejecutar.
        usuario_id: Opcional. Si no se pasa, se obtiene de la sesión autenticada activa en el contexto.
        rol: Opcional. Si no se pasa, se obtiene de la sesión autenticada activa en el contexto.

    Returns:
        dict con los registros resultantes o mensaje de error/control de acceso.
    """
    return ejecutar_consulta_sql(consulta_sql=consulta_sql, usuario_id=usuario_id, rol=rol)
