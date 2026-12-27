"""
Servicio de orquestación y ejecución del agente para Seguros Horizonte S.A.
Reexporta y conecta con agent.py para compatibilidad total con la arquitectura.
"""

from typing import Any, Dict, Union
from agent import SegurosAgent, get_agent, procesar_consulta
from session.models import UserSession

# Alias para compatibilidad con suites de pruebas existentes
procesar_consulta_usuario = procesar_consulta
construir_prompt_contexto_sesion = SegurosAgent.construir_prompt_contexto_sesion

__all__ = ["SegurosAgent", "get_agent", "procesar_consulta", "procesar_consulta_usuario", "construir_prompt_contexto_sesion"]
