"""
Gestor de sesiones y contexto de ejecución para Seguros Horizonte S.A.
Permite crear, validar y gestionar sesiones autenticadas de forma thread-safe y async-safe.
"""

from contextlib import contextmanager
from contextvars import ContextVar
import re
from typing import Any, Dict, Optional, Union
from db import get_database_client
from session.models import (
    PermissionDeniedError,
    RolUsuario,
    SessionNotFoundError,
    SessionValidationError,
    UserSession,
)

# Variable de contexto thread-safe para la sesión activa
_current_session_ctx: ContextVar[Optional[UserSession]] = ContextVar("current_user_session", default=None)


class SessionManager:
    """Administrador para la creación y validación estricta de sesiones."""

    @staticmethod
    def _normalizar_id_asesor(user_id: str) -> str:
        """Soporta tanto 'ASE01' como el alias 'A001' especificado en los requerimientos."""
        uid = user_id.strip().upper()
        if uid == "A001":
            return "ASE01"
        if uid == "A002":
            return "ASE02"
        return uid

    @classmethod
    def crear_sesion(
        cls,
        user_id: str,
        rol: Union[str, RolUsuario],
        db_client=None,
    ) -> UserSession:
        """Crea y valida una sesión a partir de los datos autenticados.

        Valida que:
        1. El user_id no esté vacío y tenga formato válido.
        2. El rol pertenezca a los roles permitidos ('cliente', 'asesor').
        3. El usuario exista efectivamente en la base de datos y corresponda a dicho rol.
        """
        if not user_id or not isinstance(user_id, str) or not user_id.strip():
            raise SessionValidationError("El 'user_id' es obligatorio y debe ser una cadena válida.")

        # Validar y normalizar el rol
        rol_str = str(rol.value if isinstance(rol, RolUsuario) else rol).strip().lower()
        try:
            rol_enum = RolUsuario(rol_str)
        except ValueError:
            raise SessionValidationError(
                f"Rol '{rol}' no permitido. Los roles válidos son: {[r.value for r in RolUsuario]}."
            )

        client = db_client or get_database_client()

        # Validación y búsqueda según el rol
        if rol_enum == RolUsuario.CLIENTE:
            clean_id = user_id.strip().upper()
            if not re.match(r"^C\d{3,}$", clean_id):
                raise SessionValidationError(
                    f"El formato del identificador de cliente '{user_id}' no es válido (esperado: C001, C002, etc.)."
                )

            # Verificar existencia en tabla clientes
            res = client.execute_query(
                "SELECT nombres, apellidos, email FROM clientes WHERE cliente_id = ?",
                params=[clean_id],
            )
            if not res:
                raise SessionValidationError(
                    f"El cliente con ID '{clean_id}' no existe en la base de datos de Seguros Horizonte."
                )

            cliente_data = res[0]
            nombre_completo = f"{cliente_data['nombres']} {cliente_data['apellidos']}".strip()
            return UserSession(
                user_id=clean_id,
                rol=rol_enum,
                nombre=nombre_completo,
                email=cliente_data.get("email"),
                is_authenticated=True,
            )

        elif rol_enum == RolUsuario.ASESOR:
            clean_id = cls._normalizar_id_asesor(user_id)
            if not re.match(r"^ASE\d{2,}$", clean_id):
                raise SessionValidationError(
                    f"El formato del identificador de asesor '{user_id}' no es válido (esperado: ASE01, ASE02 o A001)."
                )

            # Verificar existencia en tabla asesores
            res = client.execute_query(
                "SELECT nombres, apellidos, email FROM asesores WHERE asesor_id = ?",
                params=[clean_id],
            )
            if not res:
                raise SessionValidationError(
                    f"El asesor con ID '{clean_id}' no existe en la base de datos de asesores."
                )

            asesor_data = res[0]
            nombre_completo = f"{asesor_data['nombres']} {asesor_data['apellidos']}".strip()
            return UserSession(
                user_id=clean_id,
                rol=rol_enum,
                nombre=nombre_completo,
                email=asesor_data.get("email"),
                is_authenticated=True,
            )

        raise SessionValidationError(f"Tipo de usuario desconocido: {rol_enum}")


def get_current_session() -> Optional[UserSession]:
    """Retorna la sesión autenticada actualmente activa en el contexto de ejecución."""
    return _current_session_ctx.get()


def set_current_session(session: Optional[UserSession]) -> None:
    """Establece la sesión activa en el contexto de ejecución."""
    _current_session_ctx.set(session)


def clear_current_session() -> None:
    """Limpia la sesión activa."""
    _current_session_ctx.set(None)


@contextmanager
def active_session(session: UserSession):
    """Context manager para ejecutar código bajo el contexto de una sesión autenticada."""
    token = _current_session_ctx.set(session)
    try:
        yield session
    finally:
        _current_session_ctx.reset(token)
