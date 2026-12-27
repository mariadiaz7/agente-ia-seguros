"""
Paquete de gestión de sesión y permisos para Seguros Horizonte S.A.
"""

from session.models import (
    PermissionDeniedError,
    RolUsuario,
    SessionNotFoundError,
    SessionValidationError,
    UserSession,
)
from session.manager import (
    SessionManager,
    active_session,
    clear_current_session,
    get_current_session,
    set_current_session,
)
from session.permissions import PermissionChecker

__all__ = [
    "UserSession",
    "RolUsuario",
    "SessionManager",
    "PermissionChecker",
    "SessionValidationError",
    "PermissionDeniedError",
    "SessionNotFoundError",
    "active_session",
    "get_current_session",
    "set_current_session",
    "clear_current_session",
]
