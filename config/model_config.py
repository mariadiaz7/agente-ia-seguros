"""
Módulo de Configuración del Modelo de IA y Entorno para Seguros Horizonte S.A.
Permite alternar proveedores y modelos de lenguaje (Gemini, Vertex AI, Ollama, etc.)
mediante variables de entorno sin modificar el código del agente.
"""

import os
from pathlib import Path
from typing import Any, Optional
from dotenv import load_dotenv

# Cargar variables de entorno desde .env
load_dotenv(override=True)

# Fecha de referencia de negocio fijada por la aseguradora
FECHA_REFERENCIA = os.getenv("FECHA_REFERENCIA", "2026-11-25")

# Configuración del modelo LLM
DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash")
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY", "")


def get_model_client() -> Optional[Any]:
    """Inicializa y retorna el cliente oficial de Gemini (google-genai).
    
    Returns:
        Instancia de genai.Client si las credenciales están presentes, o None si está en modo offline.
    """
    api_key = os.getenv("GOOGLE_API_KEY", GOOGLE_API_KEY).strip()
    if not api_key or api_key == "tu_api_key_aqui":
        return None

    try:
        from google import genai
        return genai.Client(api_key=api_key)
    except Exception:
        return None


def get_model_name() -> str:
    """Retorna el nombre del modelo configurado en el entorno."""
    return os.getenv("GEMINI_MODEL", DEFAULT_MODEL)


def get_fecha_referencia() -> str:
    """Retorna la fecha de referencia del sistema (por defecto 2026-11-25)."""
    return os.getenv("FECHA_REFERENCIA", FECHA_REFERENCIA)
