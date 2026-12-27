"""
Modelos de datos y excepciones para la gestión de sesiones y control de acceso.
Seguros Horizonte S.A.
"""

from enum import Enum
from typing import Any, Dict, Optional
from pydantic import BaseModel, ConfigDict, Field


class RolUsuario(str, Enum):
    """Roles permitidos en el sistema según las reglas de negocio de la aseguradora."""
    CLIENTE = "cliente"
    ASESOR = "asesor"


class SessionValidationError(Exception):
    """Excepción lanzada cuando los datos de la sesión son inválidos o no existen en el sistema."""
    pass


class PermissionDeniedError(Exception):
    """Excepción lanzada cuando una operación viola las reglas de control de acceso o privacidad."""
    pass


class SessionNotFoundError(Exception):
    """Excepción lanzada cuando se intenta ejecutar una acción sin una sesión autenticada activa."""
    pass


class UserSession(BaseModel):
    """Modelo inmutable que representa la sesión autenticada de un usuario."""
    model_config = ConfigDict(frozen=True)

    user_id: str = Field(..., description="Identificador único del usuario (ej. C001, ASE01)")
    rol: RolUsuario = Field(..., description="Rol del usuario ('cliente' o 'asesor')")
    nombre: Optional[str] = Field(None, description="Nombre completo del usuario")
    email: Optional[str] = Field(None, description="Correo electrónico del usuario")
    is_authenticated: bool = Field(True, description="Indicador de autenticación exitosa")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Metadatos adicionales de la sesión")
