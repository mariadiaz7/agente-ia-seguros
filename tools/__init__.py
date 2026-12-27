"""
Módulo de herramientas del agente de seguros.
Seguros Horizonte S.A.
"""

from tools.database_tool import (
    ejecutar_consulta_sql,
    obtener_esquema_tablas,
)
from tools.documents_tool import (
    CondicionadosSearchEngine,
    buscar_en_condicionados,
    get_search_engine,
)
from tools.escalation_tool import (
    EstadoTicket,
    MotivoEscalamiento,
    actualizar_estado_ticket,
    consultar_ticket,
    listar_tickets,
    registrar_ticket,
)

__all__ = [
    # Herramienta 1: Base de datos SQL
    "ejecutar_consulta_sql",
    "obtener_esquema_tablas",
    # Herramienta 2: Búsqueda en condicionados
    "buscar_en_condicionados",
    "CondicionadosSearchEngine",
    "get_search_engine",
    # Herramienta 3: Escalamiento a humano
    "registrar_ticket",
    "consultar_ticket",
    "listar_tickets",
    "actualizar_estado_ticket",
    "MotivoEscalamiento",
    "EstadoTicket",
]
