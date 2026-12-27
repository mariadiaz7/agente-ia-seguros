"""
Acceso directo a la herramienta de escalamiento humano para Seguros Horizonte S.A.
Reexporta las funciones principales desde tools.escalation_tool.
"""

from tools.escalation_tool import (
    registrar_ticket,
    consultar_ticket,
    listar_tickets,
    actualizar_estado_ticket,
    MotivoEscalamiento,
    EstadoTicket,
    DEFAULT_TICKETS_FILE,
)

__all__ = [
    "registrar_ticket",
    "consultar_ticket",
    "listar_tickets",
    "actualizar_estado_ticket",
    "MotivoEscalamiento",
    "EstadoTicket",
    "DEFAULT_TICKETS_FILE",
]
