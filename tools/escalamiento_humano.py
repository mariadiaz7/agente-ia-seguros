"""
Herramienta de Escalamiento a Humano (adaptador hacia escalation_tool.py).
Seguros Horizonte S.A.

Reexporta y adapta la interfaz para compatibilidad con la estructura inicial del proyecto.
"""

from typing import Any, Dict, Optional, Union
from tools.escalation_tool import (
    registrar_ticket as _registrar_ticket_impl,
    consultar_ticket,
    listar_tickets,
    actualizar_estado_ticket,
    MotivoEscalamiento,
    EstadoTicket,
)


def registrar_ticket_escalamiento(
    usuario_id: str,
    rol: str,
    motivo: str,
    detalle: str,
    consulta_original: Optional[str] = None,
) -> Dict[str, Any]:
    """Registra un ticket de atención humana.

    Args:
        usuario_id: ID del usuario solicitante (ej. 'C001', 'ASE01').
        rol: Rol autenticado del usuario ('cliente' o 'asesor').
        motivo: Causa del escalamiento ('informacion_insuficiente', 'controversia_siniestro', etc.).
        detalle: Resumen del contexto o consulta que requiere atención.
        consulta_original: Texto original de la consulta (si es None, se utiliza 'detalle').

    Returns:
        dict con el identificador del ticket, estado, área asignada y mensaje para el usuario.
    """
    consulta = consulta_original or detalle
    return _registrar_ticket_impl(
        motivo=motivo,
        consulta_original=consulta,
        usuario_id=usuario_id,
        rol=rol,
        detalle=detalle,
    )


__all__ = [
    "registrar_ticket_escalamiento",
    "consultar_ticket",
    "listar_tickets",
    "actualizar_estado_ticket",
    "MotivoEscalamiento",
    "EstadoTicket",
]
