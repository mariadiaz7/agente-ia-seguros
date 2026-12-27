"""
Acceso directo a la herramienta documents_tool para Seguros Horizonte S.A.
Reexporta las funciones principales desde tools.documents_tool.
"""

from tools.documents_tool import (
    buscar_en_condicionados,
    get_search_engine,
    CondicionadosSearchEngine,
)

__all__ = ["buscar_en_condicionados", "get_search_engine", "CondicionadosSearchEngine"]
