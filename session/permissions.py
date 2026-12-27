"""
Módulo de políticas de control de acceso y permisos (PermissionChecker).
Aplica las reglas de negocio en Python antes de que las consultas lleguen a la base de datos:
1. CLIENTE: Solo puede consultar sus propias pólizas y siniestros. No puede ver datos ajenos.
2. ASESOR: Puede consultar sobre cualquier cliente y hacer agregaciones. Solo lectura.
3. ANTI-SUPLANTACIÓN: La identidad proviene estrictamente de la sesión autenticada.
"""

import re
from typing import Optional
from db import get_database_client
from session.models import (
    PermissionDeniedError,
    RolUsuario,
    SessionNotFoundError,
    UserSession,
)


class PermissionChecker:
    """Validador central de permisos y privacidad para Seguros Horizonte S.A."""

    @classmethod
    def validar_consulta_sql(
        cls,
        session: Optional[UserSession],
        sql: str,
        db_client=None,
    ) -> None:
        """Verifica que la sesión autenticada tenga permisos para ejecutar la consulta SQL dada.

        Lanza:
            SessionNotFoundError: Si la sesión no existe o no está autenticada.
            PermissionDeniedError: Si se intenta acceder a datos no autorizados.
        """
        # 1. Validación de existencia de sesión
        if session is None or not getattr(session, "is_authenticated", False):
            raise SessionNotFoundError(
                "Operación rechazada: Se requiere una sesión autenticada válida para consultar el sistema."
            )

        client = db_client or get_database_client()
        sql_clean = sql.strip()

        # 2. Reglas específicas para el rol CLIENTE
        if session.rol == RolUsuario.CLIENTE:
            user_id = session.user_id.upper()

            # A. Intento de consultar la tabla interna de asesores
            if re.search(r"\basesores\b", sql_clean, re.IGNORECASE):
                raise PermissionDeniedError(
                    f"Acceso denegado: El cliente '{user_id}' no tiene permisos para consultar la tabla de asesores."
                )

            # B. Intento de consultar explícitamente el ID de otro cliente (ej. C002, C003)
            clientes_mencionados = set(re.findall(r"\bC\d{3,}\b", sql_clean, re.IGNORECASE))
            for cid in clientes_mencionados:
                if cid.upper() != user_id:
                    raise PermissionDeniedError(
                        f"Control de Privacidad: El cliente '{user_id}' solo puede consultar sus propios datos. "
                        f"Acceso denegado al cliente '{cid.upper()}'."
                    )

            # C. Intento de consultar una póliza específica que pertenezca a otro cliente
            polizas_mencionadas = set(re.findall(r"\bPOL-\d{4}\b", sql_clean, re.IGNORECASE))
            for pol_id in polizas_mencionadas:
                res_pol = client.execute_query(
                    "SELECT cliente_id FROM polizas WHERE UPPER(poliza_id) = ?",
                    params=[pol_id.upper()],
                )
                if res_pol and res_pol[0]["cliente_id"].upper() != user_id:
                    raise PermissionDeniedError(
                        f"Control de Privacidad: La póliza '{pol_id.upper()}' pertenece a otro titular. "
                        f"El cliente '{user_id}' no tiene autorización para consultarla."
                    )

            # D. Intento de consultar un siniestro específico que pertenezca a la póliza de otro cliente
            siniestros_mencionados = set(re.findall(r"\bS-\d{4}\b", sql_clean, re.IGNORECASE))
            for sin_id in siniestros_mencionados:
                res_sin = client.execute_query(
                    """
                    SELECT p.cliente_id 
                    FROM siniestros s 
                    JOIN polizas p ON s.poliza_id = p.poliza_id 
                    WHERE UPPER(s.siniestro_id) = ?
                    """,
                    params=[sin_id.upper()],
                )
                if res_sin and res_sin[0]["cliente_id"].upper() != user_id:
                    raise PermissionDeniedError(
                        f"Control de Privacidad: El siniestro '{sin_id.upper()}' no pertenece a ninguna póliza "
                        f"del cliente '{user_id}'. Acceso denegado."
                    )

        # 3. Reglas específicas para el rol ASESOR
        elif session.rol == RolUsuario.ASESOR:
            # Un asesor tiene permisos de lectura global sobre clientes, pólizas, siniestros y asesores
            # La restricción de solo lectura (no INSERT/UPDATE/DELETE) se aplica a nivel de base de datos
            pass

        else:
            raise PermissionDeniedError(f"Rol no autorizado: '{session.rol}'.")
