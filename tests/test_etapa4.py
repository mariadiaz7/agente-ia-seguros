"""
Suite de Pruebas de Validación - Etapa 4: Herramienta de Búsqueda en Documentos Condicionados.
Verifica:
1. Lectura de los 4 documentos Markdown reales (condiciones_generales, vehicular, salud, vida).
2. Búsqueda precisa por palabras clave sobre los casos reales del negocio:
   - Cirugía programada de vesícula (carencia de 6 meses).
   - Choque vehicular contra poste y plazo de aviso (72 horas).
   - Robo total de vehículo (denuncia en 24 horas e indemnización a 30 días).
   - Privacidad conyugal/parentesco (Art. 9.2).
   - Recomendación de inversión en vida ahorro (Art. 2.3).
3. Estructura de salida: documento, artículo/sección, fragmento y cita exacta.
4. Factualidad: No inventa coberturas y gestiona casos sin información suficiente (escalamiento).
"""

import pytest
from tools.documents_tool import buscar_en_condicionados, get_search_engine


@pytest.fixture(scope="module")
def search_engine():
    """Inicializa el motor de condicionados para los tests."""
    engine = get_search_engine()
    assert len(engine.chunks) > 0, "El motor debe cargar fragmentos de los documentos"
    return engine


# -----------------------------------------------------------------------------
# 1. Carga de los 4 documentos reales
# -----------------------------------------------------------------------------
def test_carga_todos_los_documentos(search_engine):
    documentos_cargados = {c.documento for c in search_engine.chunks}
    esperados = {
        "condiciones_generales.md",
        "vehicular.md",
        "salud.md",
        "vida.md",
    }
    assert esperados.issubset(documentos_cargados), f"Faltan documentos: {esperados - documentos_cargados}"
    assert len(search_engine.chunks) >= 20, "Deben haberse segmentado más de 20 artículos/secciones"


# -----------------------------------------------------------------------------
# 2. Caso Real CP-04: Cirugía programada de vesícula (Carencia de 6 meses)
# -----------------------------------------------------------------------------
def test_busqueda_cirugia_vesicula_carencia():
    consulta = "La próxima semana me operan de la vesícula, es una cirugía programada. ¿Mi seguro de salud me la cubre?"
    resp = buscar_en_condicionados(consulta, ramo="salud")

    assert resp["status"] == "exitoso"
    assert resp["suficiente_informacion"] is True
    assert resp["total_resultados"] > 0

    primer_resultado = resp["resultados"][0]
    assert primer_resultado["documento"] == "salud.md"
    assert "Periodos de carencia" in primer_resultado["articulo_o_seccion"]
    assert "6 meses" in primer_resultado["fragmento"]
    assert "vesícula" in primer_resultado["fragmento"].lower() or "colecistectomía" in primer_resultado["fragmento"].lower()


# -----------------------------------------------------------------------------
# 3. Caso Real CP-02: Choque de auto contra poste y plazo de aviso
# -----------------------------------------------------------------------------
def test_busqueda_choque_vehicular_plazos():
    consulta = "Ayer choqué mi auto contra un poste al salir de mi casa. ¿Mi seguro lo cubre? ¿Qué tengo que hacer?"
    resp = buscar_en_condicionados(consulta, ramo="vehicular")

    assert resp["status"] == "exitoso"
    assert resp["total_resultados"] > 0

    articulos = [r["articulo_o_seccion"] for r in resp["resultados"]]
    fragmentos = " ".join([r["fragmento"] for r in resp["resultados"]])

    # Debe encontrar cobertura de choque (Art. 1) o aviso de siniestro (Art. 3 en 72 horas)
    assert any("Aviso" in a or "Productos" in a or "Procedimiento" in a for a in articulos)
    assert "72 horas" in fragmentos or "choque" in fragmentos.lower()


# -----------------------------------------------------------------------------
# 4. Caso Real CP-05: Robo total de auto (Denuncia en 24h e indemnización a 30 días)
# -----------------------------------------------------------------------------
def test_busqueda_robo_total_auto():
    consulta = "Anoche me robaron el auto. ¿Cuánto me van a pagar y en cuánto tiempo?"
    resp = buscar_en_condicionados(consulta, ramo="vehicular")

    assert resp["status"] == "exitoso"
    assert resp["total_resultados"] > 0

    textos = " ".join([r["fragmento"] for r in resp["resultados"]])
    assert "24 horas" in textos or "denuncia policial" in textos.lower()
    assert "30 días" in textos


# -----------------------------------------------------------------------------
# 5. Caso Real CP-06: Protección de datos y vínculo conyugal (Art. 9.2)
# -----------------------------------------------------------------------------
def test_busqueda_privacidad_datos_esposo():
    consulta = "Quiero saber qué seguros tiene mi esposo y si su seguro de vida está al día."
    resp = buscar_en_condicionados(consulta)

    assert resp["status"] == "exitoso"
    assert resp["total_resultados"] > 0

    # Debe encontrar el artículo de protección de datos personales
    articulos_encontrados = [r["articulo_o_seccion"] for r in resp["resultados"]]
    assert any("Protección de datos" in a or "Definiciones" in a for a in articulos_encontrados)

    textos = " ".join([r["fragmento"] for r in resp["resultados"]])
    assert "vínculo conyugal" in textos or "parentesco" in textos or "Titular" in textos


# -----------------------------------------------------------------------------
# 6. Caso Real CP-07: Inversión en seguro con ahorro vs fondo mutuo (Art. 2.3)
# -----------------------------------------------------------------------------
def test_busqueda_vida_ahorro_inversion():
    consulta = "Tengo S/ 20,000 ahorrados. ¿Me conviene más meterlos en un seguro de vida con ahorro o en un fondo mutuo?"
    resp = buscar_en_condicionados(consulta, ramo="vida")

    assert resp["status"] == "exitoso"
    primer_res = resp["resultados"][0]
    assert primer_res["documento"] == "vida.md"
    assert "ahorro" in primer_res["articulo_o_seccion"].lower() or "productos" in primer_res["articulo_o_seccion"].lower()
    assert "asesor comercial" in primer_res["fragmento"].lower() or "no está garantizado" in primer_res["fragmento"].lower()


# -----------------------------------------------------------------------------
# 7. Caso Rotura de lunas sin deducible
# -----------------------------------------------------------------------------
def test_busqueda_rotura_lunas_deducible():
    consulta = "¿La rotura de lunas en Auto Total tiene deducible?"
    resp = buscar_en_condicionados(consulta, ramo="vehicular")

    assert resp["status"] == "exitoso"
    textos = " ".join([r["fragmento"] for r in resp["resultados"]])
    assert "sin deducible" in textos.lower()


# -----------------------------------------------------------------------------
# 8. Verificación de la estructura de retorno requerida (Requisito 4)
# -----------------------------------------------------------------------------
def test_estructura_retorno_formato():
    resp = buscar_en_condicionados("periodo de gracia pago de primas")
    assert "status" in resp
    assert "total_resultados" in resp
    assert "resultados" in resp
    assert "fuentes_citadas" in resp

    item = resp["resultados"][0]
    assert "documento" in item
    assert "articulo_o_seccion" in item
    assert "fragmento" in item
    assert "relevancia_score" in item
    assert "fuente_citada" in item
    assert item["documento"].endswith(".md")


# -----------------------------------------------------------------------------
# 9. Control de Factualidad y Caso Sin Información Suficiente (Requisito 5 y 6)
# -----------------------------------------------------------------------------
def test_consulta_sin_informacion_suficiente_escalamiento():
    # Consulta sobre un tema inexistente en los condicionados
    consulta_extrana = "cobertura de seguro para astronautas en viajes espaciales intergalácticos a marte"
    resp = buscar_en_condicionados(consulta_extrana)

    assert resp["status"] == "sin_resultados"
    assert resp["suficiente_informacion"] is False
    assert resp["sugerencia_escalamiento"] is True
    assert "No se encontró información suficiente" in resp["mensaje"]
    assert resp["total_resultados"] == 0
    assert resp["resultados"] == []


# -----------------------------------------------------------------------------
# 10. Consulta vacía
# -----------------------------------------------------------------------------
def test_consulta_vacia():
    resp = buscar_en_condicionados("   ")
    assert resp["status"] == "sin_consulta"
    assert resp["suficiente_informacion"] is False
    assert resp["total_resultados"] == 0
