"""
Herramienta de consulta de base de datos para el agente (database_tool.py).
Permite al agente ejecutar consultas SQL de solo lectura sobre las tablas
de clientes, pólizas, siniestros y asesores.
Aplica controles estrictos de seguridad (Solo Lectura) y privacidad (Row-Level Security)
basados estrictamente en la sesión autenticada.
"""

import re
from typing import Any, Dict, List, Optional
from db import get_database_client
from db.base import BaseDatabaseClient
from session import (
    PermissionChecker,
    PermissionDeniedError,
    RolUsuario,
    SessionManager,
    SessionNotFoundError,
    SessionValidationError,
    UserSession,
    get_current_session,
)


def _extraer_tablas_consultadas(sql: str) -> List[str]:
    """Identifica qué tablas del esquema son referenciadas en la consulta SQL."""
    tablas_conocidas = ["clientes", "polizas", "siniestros", "asesores"]
    encontradas = []
    sql_lower = sql.lower()
    for t in tablas_conocidas:
        if re.search(r"\b" + re.escape(t) + r"\b", sql_lower):
            encontradas.append(t)
    return encontradas


def ejecutar_consulta_sql(
    consulta_sql: str,
    usuario_id: Optional[str] = None,
    rol: Optional[str] = None,
    session: Optional[UserSession] = None,
    db_client: Optional[BaseDatabaseClient] = None,
) -> Dict[str, Any]:
    """Ejecuta una consulta SQL de solo lectura para el agente con control de acceso basado en sesión.

    Args:
        consulta_sql: Sentencia SQL (SELECT o WITH) generada por el agente.
        usuario_id: Opcional. ID de usuario autenticado si no se pasa UserSession directamente.
        rol: Opcional. Rol ('cliente' o 'asesor').
        session: Opcional. Instancia de UserSession autenticada. Si es None, busca en el contexto activo.
        db_client: Instancia opcional del cliente de base de datos (por defecto DuckDBClient).

    Returns:
        Diccionario con el estado de la consulta, filas obtenidas, total de registros,
        tablas consultadas para trazabilidad y mensajes descriptivos.
    """
    client = db_client or get_database_client()
    tablas = _extraer_tablas_consultadas(consulta_sql)

    # 1. Resolución de la sesión autenticada
    active_session: Optional[UserSession] = session or get_current_session()

    if active_session is None:
        if usuario_id and rol:
            try:
                active_session = SessionManager.crear_sesion(user_id=usuario_id, rol=rol, db_client=client)
            except (SessionValidationError, Exception) as e:
                return {
                    "status": "error_autenticacion",
                    "mensaje": f"Error de autenticación de sesión: {str(e)}",
                    "filas": [],
                    "total_filas": 0,
                    "fuentes_consultadas": tablas,
                }
        else:
            return {
                "status": "error_autenticacion",
                "mensaje": (
                    "Operación rechazada: No se detectó ninguna sesión autenticada. "
                    "Se requiere un usuario autenticado y un rol válido para acceder a los datos."
                ),
                "filas": [],
                "total_filas": 0,
                "fuentes_consultadas": tablas,
            }

    # 2. Validación de Solo Lectura (Requisitos de seguridad fundamentales)
    if not client.is_read_only_query(consulta_sql):
        return {
            "status": "error_seguridad",
            "mensaje": (
                "Operación rechazada: Solo se permiten sentencias SQL de lectura (SELECT). "
                "No está permitido modificar, crear ni eliminar datos (INSERT, UPDATE, DELETE, DROP, etc.)."
            ),
            "filas": [],
            "total_filas": 0,
            "fuentes_consultadas": tablas,
        }

    # 3. Validación de permisos y reglas de privacidad (Etapa 3)
    try:
        PermissionChecker.validar_consulta_sql(
            session=active_session,
            sql=consulta_sql,
            db_client=client,
        )
    except PermissionDeniedError as e:
        return {
            "status": "acceso_denegado",
            "mensaje": str(e),
            "filas": [],
            "total_filas": 0,
            "fuentes_consultadas": tablas,
        }
    except SessionNotFoundError as e:
        return {
            "status": "error_autenticacion",
            "mensaje": str(e),
            "filas": [],
            "total_filas": 0,
            "fuentes_consultadas": tablas,
        }

    # 4. Ejecución física de la consulta
    try:
        filas = client.execute_query(
            sql=consulta_sql,
            usuario_id=active_session.user_id,
            rol=active_session.rol.value,
        )

        # 5. Post-validación de Privacidad estricta para clientes
        if active_session.rol == RolUsuario.CLIENTE:
            filas_filtradas = []
            uid_upper = active_session.user_id.upper()
            for fila in filas:
                if "cliente_id" in fila and fila["cliente_id"].upper() != uid_upper:
                    continue
                filas_filtradas.append(fila)
            filas = filas_filtradas

        return {
            "status": "exitoso",
            "filas": filas,
            "total_filas": len(filas),
            "fuentes_consultadas": tablas,
            "mensaje": f"Consulta ejecutada correctamente. Se obtuvieron {len(filas)} registro(s).",
        }

    except Exception as e:
        return {
            "status": "error_sql",
            "mensaje": f"Error al ejecutar la consulta SQL: {str(e)}",
            "filas": [],
            "total_filas": 0,
            "fuentes_consultadas": tablas,
        }


def obtener_esquema_tablas(db_client: Optional[BaseDatabaseClient] = None) -> Dict[str, Any]:
    """Retorna la descripción de las tablas y sus columnas para que el agente sepa cómo formular SQL."""
    client = db_client or get_database_client()
    return client.get_schema_info()
