"""
Herramienta 2: Búsqueda en condicionados.
Encuentra los fragmentos relevantes de los documentos de condiciones
(condiciones_generales.md, vehicular.md, salud.md, vida.md)
mediante indexación estructurada por artículos y búsqueda por palabras clave.
"""

from typing import Any, Dict, Optional
from tools.documents_tool import buscar_en_condicionados as _buscar_en_condicionados


def buscar_en_condicionados(
    consulta: str,
    ramo: Optional[str] = None,
    top_k: int = 3,
) -> Dict[str, Any]:
    """Busca artículos y cláusulas relevantes en los documentos de condicionados.

    Args:
        consulta: Término de búsqueda, pregunta o descripción del evento.
        ramo: Ramo opcional para filtrar ('vehicular', 'salud', 'vida', 'general').
        top_k: Número máximo de fragmentos relevantes a retornar.

    Returns:
        dict con los fragmentos encontrados, documento de origen y artículo/cláusula.
    """
    return _buscar_en_condicionados(consulta=consulta, ramo=ramo, top_k=top_k)
