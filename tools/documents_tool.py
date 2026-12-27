"""
Herramienta de búsqueda en documentos condicionados (documents_tool.py).
Permite buscar coberturas, exclusiones, carencias y procedimientos en los documentos
Markdown de la aseguradora (condiciones_generales.md, vehicular.md, salud.md, vida.md).
Cumple con los requisitos de trazabilidad (cita exacta de documento y artículo)
y control de factualidad (no inventa coberturas no descritas).
"""

import os
import re
import unicodedata
from pathlib import Path
from typing import Any, Dict, List, Optional, Set


def _normalizar_texto(texto: str) -> str:
    """Elimina tildes, signos de puntuación y convierte a minúsculas para búsqueda robusta."""
    texto = texto.lower()
    # Eliminar diacríticos (tildes)
    texto = "".join(
        c for c in unicodedata.normalize("NFD", texto)
        if unicodedata.category(c) != "Mn"
    )
    # Reemplazar caracteres especiales por espacios
    texto = re.sub(r"[^a-z0-9\s]", " ", texto)
    return " ".join(texto.split())


def _obtener_raiz(palabra: str) -> str:
    """Extrae la raíz aproximada en español eliminando sufijos verbales y de plural comunes."""
    p = palabra
    sufijos = [
        "aron", "eron", "aste", "este", "ando", "iendo", "aran", "eran",
        "amos", "emos", "imos", "idas", "idos", "idad", "cion", "siones",
        "miento", "mente", "bles", "ble", "les", "es", "s"
    ]
    for suf in sufijos:
        if p.endswith(suf) and len(p) - len(suf) >= 3:
            return p[:-len(suf)]
    return p


# Diccionario de sinonimia y conceptos clave del dominio de seguros
SINONIMOS_DOMINIO: Dict[str, List[str]] = {
    "esposo": ["conyugal", "conyuge", "parentesco", "familiar", "titular", "datos personales"],
    "esposa": ["conyugal", "conyuge", "parentesco", "familiar", "titular", "datos personales"],
    "pareja": ["conyugal", "conyuge", "parentesco", "familiar", "titular"],
    "conyuge": ["conyugal", "parentesco", "titular", "datos personales"],
    "marido": ["conyugal", "parentesco", "familiar", "titular"],
    "robaron": ["robo", "robo total", "denuncia policial", "accesorios"],
    "robar": ["robo", "robo total", "denuncia policial"],
    "robo": ["robo total", "denuncia policial", "accesorios"],
    "hurto": ["robo", "robo parcial", "accesorios"],
    "vesicula": ["colecistectomia", "cirugia programada", "carencia", "periodos de carencia"],
    "operan": ["cirugia", "cirugias", "hospitalizacion", "carencia"],
    "cirugia": ["cirugias", "programada", "carencia", "colecistectomia"],
    "choque": ["dano propio", "vuelco", "despiste", "aviso siniestro", "aviso", "accidente", "72 horas"],
    "poste": ["choque", "dano propio", "accidente", "72 horas"],
    "luna": ["lunas", "rotura de lunas", "sin deducible"],
    "lunas": ["rotura de lunas", "sin deducible"],
    "ahorros": ["ahorro", "vida ahorro plus", "inversion", "asesor comercial"],
    "ahorrado": ["ahorro", "vida ahorro plus", "inversion", "asesor comercial"],
    "ahorrados": ["ahorro", "vida ahorro plus", "inversion", "asesor comercial"],
    "invertir": ["ahorro", "vida ahorro", "asesor comercial", "inversion", "fondo mutuo"],
    "inversion": ["ahorro", "vida ahorro", "asesor comercial", "fondo mutuo"],
    "fondo": ["ahorro", "vida ahorro plus", "inversion", "asesor comercial"],
    "mutuo": ["ahorro", "vida ahorro plus", "inversion", "asesor comercial"],
    "gracia": ["pago de primas", "30 dias", "periodo de gracia"],
    "pagar": ["indemnizacion", "pronunciamiento", "plazo", "30 dias"],
    "cuanto": ["indemnizacion", "suma asegurada", "deducible"],
    "tiempo": ["plazo", "dias", "horas", "aviso"],
    "rechazaron": ["rechazado", "rechazo", "motivo rechazo", "evaluacion de siniestros", "clausula"],
    "rechazo": ["rechazado", "motivo rechazo", "clausula"],
}

# Palabras genéricas que por sí solas no denotan un tema específico del contrato
STOPWORDS_DOMINIO_GENERICO: Set[str] = {
    "seguro", "seguros", "cobertura", "coberturas", "poliza", "polizas",
    "aseguradora", "asegurado", "asegurados", "asegurada"
}

# Stopwords gramaticales comunes en español
STOPWORDS_GRAMATICALES: Set[str] = {
    "el", "la", "los", "las", "un", "una", "unos", "unas", "de", "del", "al", "en", "para", "por",
    "con", "sin", "sobre", "que", "como", "cuando", "donde", "cual", "quien", "este", "esta", "estos",
    "estas", "ese", "esa", "esos", "esas", "aquel", "aquella", "aquellos", "aquellas", "mi", "mis", "tu",
    "tus", "su", "sus", "nuestro", "nuestra", "nuestros", "nuestras", "y", "o", "u", "e", "pero", "mas",
    "sino", "si", "no", "ni", "ya", "muy", "mucho", "poco", "menos", "tan", "tanto", "tambien",
    "tampoco", "hola", "buenos", "dias", "dia", "tardes", "noches", "quiero", "saber", "tengo", "tiene", "tienen",
    "tenemos", "puedo", "puede", "pueden", "dar", "da", "dan",
    "hacer", "hago", "dice", "van", "va", "esta", "estan", "fue", "fueron", "ser", "estar", "haber", "hay",
    "es", "son", "era", "eran", "sea", "sean", "somos",
    "ayer", "anoche", "hoy", "manana", "proxima", "semana", "mes", "ano"
}


class DocumentChunk:
    """Representa una sección o artículo estructurado dentro de un condicionado."""

    def __init__(
        self,
        documento: str,
        ramo: str,
        articulo: str,
        contenido: str,
        ruta_archivo: str,
    ):
        self.documento = documento
        self.ramo = ramo
        self.articulo = articulo
        self.contenido = contenido.strip()
        self.ruta_archivo = ruta_archivo

        # Textos para matching
        self.texto_completo = f"{articulo}\n{contenido}"
        self.texto_normalizado = _normalizar_texto(self.texto_completo)
        self.articulo_normalizado = _normalizar_texto(articulo)

        # Palabras y raíces tokenizadas para búsqueda rápida
        self.palabras_articulo = set(self.articulo_normalizado.split())
        self.raices_articulo = {_obtener_raiz(p) for p in self.palabras_articulo}

        self.palabras_contenido = set(self.texto_normalizado.split())
        self.raices_contenido = {_obtener_raiz(p) for p in self.palabras_contenido}

    def to_dict(self, score: float = 0.0) -> Dict[str, Any]:
        return {
            "documento": self.documento,
            "ramo": self.ramo,
            "articulo_o_seccion": self.articulo,
            "fragmento": self.contenido,
            "relevancia_score": round(score, 4),
            "fuente_citada": f"{self.documento}, {self.articulo}",
        }


class CondicionadosSearchEngine:
    """Motor de lectura, indexación y búsqueda sobre los documentos condicionados."""

    def __init__(self, condicionados_dir: Optional[str] = None):
        project_root = Path(__file__).resolve().parent.parent
        self.condicionados_dir = (
            Path(condicionados_dir) if condicionados_dir else (project_root / "condicionados")
        )
        self.chunks: List[DocumentChunk] = []
        self.corpus_raices: Set[str] = set()
        self._cargar_documentos()

    def _determinar_ramo(self, nombre_archivo: str) -> str:
        """Determina el ramo de seguro según el nombre del archivo."""
        nombre = nombre_archivo.lower()
        if "vehicular" in nombre:
            return "vehicular"
        elif "salud" in nombre:
            return "salud"
        elif "vida" in nombre:
            return "vida"
        return "general"

    def _cargar_documentos(self) -> None:
        """Lee y segmenta cada archivo Markdown en chunks basados en sus Artículos (## Artículo)."""
        self.chunks = []
        self.corpus_raices = set()
        if not self.condicionados_dir.exists():
            return

        archivos = sorted(self.condicionados_dir.glob("*.md"))

        for archivo in archivos:
            ramo = self._determinar_ramo(archivo.name)
            texto = archivo.read_text(encoding="utf-8")

            # Dividir por encabezados de nivel 2 (## Artículo X...)
            partes = re.split(r"(?m)^##\s+", texto)

            # La primera parte contiene encabezados o tabla introductoria
            if partes and partes[0].strip():
                primer_bloque = partes[0].strip()
                lineas = [l for l in primer_bloque.split("\n") if l.strip() and not l.startswith("#")]
                if lineas:
                    chunk = DocumentChunk(
                        documento=archivo.name,
                        ramo=ramo,
                        articulo="Introducción y Objeto del Ramo",
                        contenido="\n".join(lineas),
                        ruta_archivo=str(archivo),
                    )
                    self.chunks.append(chunk)
                    self.corpus_raices.update(chunk.raices_articulo)
                    self.corpus_raices.update(chunk.raices_contenido)

            # Procesar cada artículo
            for seccion in partes[1:]:
                seccion = seccion.strip()
                if not seccion:
                    continue

                lineas = seccion.split("\n")
                titulo_articulo = lineas[0].strip()
                cuerpo = "\n".join(lineas[1:]).strip()

                if not titulo_articulo.lower().startswith("artículo") and not titulo_articulo.lower().startswith("articulo"):
                    titulo_final = f"Artículo {titulo_articulo}"
                else:
                    titulo_final = titulo_articulo

                chunk = DocumentChunk(
                    documento=archivo.name,
                    ramo=ramo,
                    articulo=titulo_final,
                    contenido=cuerpo,
                    ruta_archivo=str(archivo),
                )
                self.chunks.append(chunk)
                self.corpus_raices.update(chunk.raices_articulo)
                self.corpus_raices.update(chunk.raices_contenido)

    def buscar(
        self,
        consulta: str,
        ramo: Optional[str] = None,
        top_k: int = 3,
        umbral_minimo: float = 0.20,
    ) -> Dict[str, Any]:
        """Realiza una búsqueda de fragmentos relevantes por palabras clave, raíces y sinónimos.

        Args:
            consulta: Texto de la pregunta o palabras clave (ej. 'vesícula cirugía programada').
            ramo: Filtro opcional por ramo ('vehicular', 'salud', 'vida', 'general').
            top_k: Cantidad máxima de fragmentos a retornar.
            umbral_minimo: Puntuación mínima para considerar relevante un fragmento.

        Returns:
            Diccionario estructurado con los fragmentos encontrados, fuentes y estado.
        """
        if not consulta or not consulta.strip():
            return {
                "status": "sin_consulta",
                "mensaje": "La consulta de búsqueda no puede estar vacía.",
                "total_resultados": 0,
                "resultados": [],
                "suficiente_informacion": False,
            }

        consulta_norm = _normalizar_texto(consulta)
        tokens = [p for p in consulta_norm.split() if p not in STOPWORDS_GRAMATICALES and len(p) > 1]

        # Validación de consulta ambigua o sin contenido específico (Requisito 5.4)
        terminos_meta = {
            "cobertura", "coberturas", "exclusion", "exclusiones", "cuanto", "cuanta",
            "cuantos", "cuantas", "cubre", "cubren", "seguro", "seguros", "poliza", "polizas",
            "aseguradora", "asegurado", "asegurados"
        }
        if len(tokens) == 0 or (len(tokens) <= 3 and all(t in terminos_meta for t in tokens)):
            return {
                "status": "consulta_ambigua",
                "mensaje": (
                    "La consulta es ambigua o no contiene términos específicos suficientes (ej. ramo, evento o cobertura). "
                    "Se recomienda solicitar aclaración al usuario o derivar la consulta a un asesor comercial."
                ),
                "total_resultados": 0,
                "resultados": [],
                "suficiente_informacion": False,
                "sugerencia_escalamiento": True,
            }

        # Separar palabras discriminativas de palabras genéricas del dominio
        palabras_discriminativas = [p for p in tokens if p not in STOPWORDS_DOMINIO_GENERICO]

        # Verificar si hay términos temáticos principales que no existen en el corpus (Requisitos 5.1 y 5.2)
        terminos_desconocidos = []
        for p in palabras_discriminativas:
            p_raiz = _obtener_raiz(p)
            if p_raiz not in self.corpus_raices and p not in SINONIMOS_DOMINIO and p not in terminos_meta:
                terminos_desconocidos.append(p)

        # Si la consulta versa sobre conceptos ajenos al corpus (ej. criptomonedas, viajes espaciales)
        if terminos_desconocidos and len(terminos_desconocidos) >= len(palabras_discriminativas) / 2:
            return {
                "status": "sin_resultados",
                "mensaje": (
                    f"No se encontró información suficiente sobre '{', '.join(terminos_desconocidos)}' en los documentos condicionados. "
                    "Dado que este concepto no está documentado en las pólizas estándar, se debe escalar a un asesor humano."
                ),
                "total_resultados": 0,
                "resultados": [],
                "suficiente_informacion": False,
                "sugerencia_escalamiento": True,
            }

        # Expandir con sinónimos y conceptos del dominio
        terminos_expandidos: Set[str] = set(tokens)
        raices_busqueda: Set[str] = {_obtener_raiz(p) for p in tokens}

        # Conjunto de términos discriminativos expandidos
        terminos_discriminativos: Set[str] = set(palabras_discriminativas)
        for p in palabras_discriminativas:
            if p in SINONIMOS_DOMINIO:
                for sin in SINONIMOS_DOMINIO[p]:
                    sin_norm = _normalizar_texto(sin)
                    for st in sin_norm.split():
                        terminos_discriminativos.add(st)
        raices_discriminativas = {_obtener_raiz(t) for t in terminos_discriminativos}

        for token in tokens:
            if token in SINONIMOS_DOMINIO:
                for sin in SINONIMOS_DOMINIO[token]:
                    sin_norm = _normalizar_texto(sin)
                    terminos_expandidos.add(sin_norm)
                    for st in sin_norm.split():
                        terminos_expandidos.add(st)
                        raices_busqueda.add(_obtener_raiz(st))

        candidatos = []
        ramo_filtro = ramo.lower().strip() if ramo else None

        for chunk in self.chunks:
            # Filtrado por ramo si se especifica
            if ramo_filtro and chunk.ramo not in {ramo_filtro, "general"}:
                continue

            score = 0.0
            palabras_discriminativas_encontradas = 0

            # 1. Coincidencia de palabras originales y sinónimos en el título del artículo
            for term in terminos_expandidos:
                if term in chunk.articulo_normalizado:
                    score += 0.50
                    if term in terminos_discriminativos or _obtener_raiz(term) in raices_discriminativas:
                        palabras_discriminativas_encontradas += 1

            # 2. Coincidencia por raíces en el título del artículo
            for raiz in raices_busqueda:
                if raiz in chunk.raices_articulo:
                    score += 0.35
                    if raiz in raices_discriminativas:
                        palabras_discriminativas_encontradas += 1

            # 3. Coincidencia de términos y sinónimos en el cuerpo del artículo
            for term in terminos_expandidos:
                if term in chunk.texto_normalizado:
                    # Menor peso a términos genéricos
                    peso = 0.05 if term in STOPWORDS_DOMINIO_GENERICO else 0.25
                    score += peso
                    if term in terminos_discriminativos or _obtener_raiz(term) in raices_discriminativas:
                        palabras_discriminativas_encontradas += 1

            # 4. Coincidencia por raíces en el contenido
            for raiz in raices_busqueda:
                if raiz in chunk.raices_contenido:
                    score += 0.15
                    if raiz in raices_discriminativas:
                        palabras_discriminativas_encontradas += 1

            # 5. Coincidencia de frase exacta
            if consulta_norm in chunk.texto_normalizado:
                score += 0.60

            # 6. Prioridad al ramo específico si fue indicado
            if ramo_filtro and chunk.ramo == ramo_filtro:
                score *= 1.25

            # REGLA DE FACTUALIDAD ESTRICTA:
            # Si existen palabras discriminativas en la consulta, al menos UNA debe coincidir.
            # Esto evita falsos positivos en consultas fuera de alcance (ej. viajes espaciales).
            if palabras_discriminativas and palabras_discriminativas_encontradas == 0:
                continue

            if score >= umbral_minimo and palabras_discriminativas_encontradas > 0:
                candidatos.append((score, chunk))

        # Ordenar por mayor relevancia
        candidatos.sort(key=lambda x: x[0], reverse=True)
        mejores = candidatos[:top_k]

        if not mejores:
            return {
                "status": "sin_resultados",
                "mensaje": (
                    "No se encontró información suficiente en los condicionados para responder la consulta. "
                    "Se recomienda registrar un ticket de escalamiento para que un asesor comercial "
                    "o un evaluador de siniestros atienda el caso."
                ),
                "total_resultados": 0,
                "resultados": [],
                "suficiente_informacion": False,
                "sugerencia_escalamiento": True,
            }

        resultados = [chunk.to_dict(score=score) for score, chunk in mejores]

        return {
            "status": "exitoso",
            "mensaje": f"Se encontraron {len(resultados)} fragmento(s) relevante(s).",
            "total_resultados": len(resultados),
            "resultados": resultados,
            "suficiente_informacion": True,
            "fuentes_citadas": list({r["fuente_citada"] for r in resultados}),
        }


# Instancia singleton para reutilización eficiente
_default_engine: Optional[CondicionadosSearchEngine] = None


def get_search_engine() -> CondicionadosSearchEngine:
    """Retorna una instancia inicializada del motor de búsqueda en condicionados."""
    global _default_engine
    if _default_engine is None:
        _default_engine = CondicionadosSearchEngine()
    return _default_engine


def buscar_en_condicionados(
    consulta: str,
    ramo: Optional[str] = None,
    top_k: int = 3,
) -> Dict[str, Any]:
    """Herramienta principal invocable por el agente para consultar los condicionados.

    Args:
        consulta: Texto de la pregunta o términos clave (ej. 'vesícula carencia', 'rotura lunas').
        ramo: Opcional. Filtro por ramo ('vehicular', 'salud', 'vida', 'general').
        top_k: Cantidad máxima de fragmentos (por defecto 3).

    Returns:
        Diccionario con fragmentos encontrados, documentos, artículos y fuentes citadas.
    """
    engine = get_search_engine()
    return engine.buscar(consulta=consulta, ramo=ramo, top_k=top_k)
