"""
Configuración general y de modelos de IA para Seguros Horizonte S.A.
"""

from config.model_config import (
    FECHA_REFERENCIA,
    DEFAULT_MODEL,
    GOOGLE_API_KEY,
    get_model_client,
    get_model_name,
    get_fecha_referencia,
)

__all__ = [
    "FECHA_REFERENCIA",
    "DEFAULT_MODEL",
    "GOOGLE_API_KEY",
    "get_model_client",
    "get_model_name",
    "get_fecha_referencia",
]
