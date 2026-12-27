"""
Pruebas automatizadas para el agente de Seguros Horizonte S.A.
Permite evaluar los 12 casos de prueba obligatorios.
"""

import json
import os
import pytest

def test_casos_prueba_disponibles():
    """Verifica que el archivo de casos de prueba exista y contenga los 12 casos."""
    ruta_casos = os.path.join(os.path.dirname(__file__), "casos_prueba.json")
    assert os.path.exists(ruta_casos), "No se encontró el archivo casos_prueba.json"
    with open(ruta_casos, "r", encoding="utf-8") as f:
        data = json.load(f)
    assert len(data.get("casos", [])) == 12, "Debe contener exactamente 12 casos de prueba"
