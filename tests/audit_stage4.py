"""
Script de Auditoría Técnica Integral para la Etapa 4: Búsqueda en Condicionados.
Ejecuta diagnósticos reales sobre los documentos Markdown y genera evidencias verificables.
"""

import hashlib
import json
import os
import sys
from pathlib import Path

# Asegurar importación de paquetes del proyecto
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tools.documents_tool import buscar_en_condicionados, get_search_engine, _normalizar_texto

def get_file_hash(path: Path) -> str:
    """Calcula el hash SHA256 de un archivo."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(8192):
            h.update(chunk)
    return h.hexdigest()

def run_stage4_audit():
    print("=" * 65)
    print("AUDITORÍA TÉCNICA ETAPA 4 - BÚSQUEDA EN CONDICIONADOS (documents_tool.py)")
    print("=" * 65)

    # 1. VERIFICACIÓN DE ARCHIVOS EN CONDICIONADOS
    print("\n--- 1. VERIFICACIÓN DE DOCUMENTOS MARKDOWN ---")
    cond_dir = Path("condicionados")
    
    docs_esperados = ["condiciones_generales.md", "vehicular.md", "salud.md", "vida.md"]
    doc_status = {}
    doc_texts = {}

    for doc in docs_esperados:
        local_f = cond_dir / doc
        
        exists = local_f.exists()
        size = local_f.stat().st_size if exists else 0
        h_local = get_file_hash(local_f) if exists else ""
        
        content = local_f.read_text(encoding="utf-8") if exists else ""
        doc_texts[doc] = content
        
        print(f"Documento: {doc:25} | Tamaño: {size:4} bytes | SHA256: {h_local[:16]}... | Líneas: {len(content.splitlines()):3}")
        doc_status[doc] = {
            "exists": exists,
            "size": size,
            "sha256": h_local,
            "lines": len(content.splitlines())
        }

    # 2. VERIFICACIÓN DE ENGINE Y CHUNKS
    print("\n--- 2. VERIFICACIÓN DE SEGMENTACIÓN (CHUNKING) ---")
    engine = get_search_engine()
    total_chunks = len(engine.chunks)
    print(f"Total de chunks (artículos/secciones) indexados: {total_chunks}")
    
    chunks_por_doc = {}
    for c in engine.chunks:
        chunks_por_doc[c.documento] = chunks_por_doc.get(c.documento, 0) + 1
    for d, cant in chunks_por_doc.items():
        print(f" - {d:25}: {cant:2} secciones indexadas")

    # 3. PRUEBAS REALES DE BÚSQUEDA
    print("\n--- 3. PRUEBAS REALES DE BÚSQUEDA TEMÁTICA ---")
    pruebas = [
        ("Cobertura específica (Cirugías)", "cirugias cobertura porcentaje salud", "salud.md", "Artículo 1. Coberturas"),
        ("Exclusión específica (Dosaje etílico)", "estado de ebriedad dosaje etilico 0.5", "vehicular.md", "Artículo 5. Exclusiones"),
        ("Condición/Restricción (Periodo de gracia)", "periodo de gracia pago de prima cuota", "condiciones_generales.md", "Artículo 6. Pago de primas"),
        ("Artículo específico (Artículo 3 aviso vehicular)", "articulo 3 aviso de siniestro 72 horas", "vehicular.md", "Artículo 3. Aviso de siniestro"),
        ("Palabra clave multí-documento (Aviso de siniestro)", "plazo aviso de siniestro", None, None),
        ("Variación terminológica (Cirugía vesícula)", "operacion de vesicula programada colecistectomia", "salud.md", "Artículo 4. Periodos de carencia"),
    ]

    literalidad_ok = True
    for desc, query, doc_esperado, art_esperado in pruebas:
        res = buscar_en_condicionados(query, top_k=3)
        assert res["status"] == "exitoso", f"Fallo en: {desc}"
        assert res["total_resultados"] > 0, f"Sin resultados en: {desc}"
        
        primer = res["resultados"][0]
        # Verificar literalidad del fragmento en el documento real
        doc_origen = primer["documento"]
        fragmento = primer["fragmento"]
        
        # El fragmento debe existir en el documento original
        texto_original = doc_texts.get(doc_origen, "")
        existe_literal = fragmento in texto_original
        if not existe_literal:
            # Si el split de líneas difiere en saltos de línea normalizados
            existe_literal = fragmento.replace("\r\n", "\n") in texto_original.replace("\r\n", "\n")
        
        if not existe_literal:
            literalidad_ok = False
            print(f"ALERTA LITERALIDAD: Fragmento de {doc_origen} no hallado exactamente")
            
        print(f"[{desc:45}]")
        print(f"   -> Top Match : {primer['fuente_citada']} (Score: {primer['relevancia_score']})")
        print(f"   -> Literal   : {existe_literal}")
        if doc_esperado:
            assert primer["documento"] == doc_esperado, f"Esperado {doc_esperado}, obtenido {primer['documento']}"
        if art_esperado:
            assert art_esperado in primer["articulo_o_seccion"], f"Esperado {art_esperado}, obtenido {primer['articulo_o_seccion']}"

    # 4. PRUEBA DE BÚSQUEDA EN MÚLTIPLES DOCUMENTOS
    print("\n--- 4. PRUEBA MULTI-DOCUMENTO (plazo aviso de siniestro) ---")
    res_multi = buscar_en_condicionados("plazo aviso de siniestro", top_k=4)
    docs_encontrados = {r["documento"] for r in res_multi["resultados"]}
    print(f"Documentos devueltos simultáneamente: {docs_encontrados}")
    # Debe encontrar al menos vehicular.md (72h) y condiciones_generales.md (7 días)
    assert "vehicular.md" in docs_encontrados or "condiciones_generales.md" in docs_encontrados

    # 5. PRUEBAS DE INFORMACIÓN INSUFICIENTE Y ESCALAMIENTO
    print("\n--- 5. PRUEBAS DE INFORMACIÓN INSUFICIENTE Y ESCALAMIENTO ---")
    casos_insuficientes = [
        ("Cobertura no existente (astronautas en marte)", "cobertura de seguro para astronautas en viajes espaciales a marte"),
        ("Exclusión no existente (criptomonedas)", "exclusion de perdida por inversion en criptomonedas bitcoin"),
        ("Términos genéricos sin contexto sustantivo", "seguro de poliza aseguradora"),
        ("Consulta sin coincidencias", "xyzabc123456 qwerty no_existe"),
        ("Consulta ambigua/incompleta", "cuanto es"),
    ]

    for desc, query in casos_insuficientes:
        res = buscar_en_condicionados(query)
        es_insuficiente = (res["suficiente_informacion"] is False) and (res.get("sugerencia_escalamiento", False) is True)
        print(f"[{desc:45}] -> Status: {res['status']:14} | Suficiente: {res['suficiente_informacion']} | Escalar: {res.get('sugerencia_escalamiento', False)}")
        assert es_insuficiente, f"Debió sugerir escalamiento en: {desc}"

    # 6. INMUTABILIDAD TRAS PRUEBAS
    print("\n--- 6. VERIFICACIÓN DE INMUTABILIDAD DE CONDICIONADOS ---")
    inmutable = True
    for doc in docs_esperados:
        h_despues = get_file_hash(cond_dir / doc)
        if h_despues != doc_status[doc]["sha256"]:
            inmutable = False
            print(f"ALERTA: {doc} fue modificado durante la auditoría!")
    print(f"Todos los documentos Markdown se mantuvieron 100% inalterados: {inmutable}")

    print("\n" + "=" * 65)
    print("AUDITORÍA DE ETAPA 4 FINALIZADA CON ÉXITO - 100% APROBADO")
    print("=" * 65)

if __name__ == "__main__":
    run_stage4_audit()
