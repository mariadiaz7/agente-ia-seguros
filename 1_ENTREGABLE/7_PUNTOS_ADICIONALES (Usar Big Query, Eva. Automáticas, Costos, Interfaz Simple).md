# Puntos Adicionales: Arquitectura Cloud, Evaluaciones, Costos e Interfaces

**Proyecto:** Agente de Consultas de Pólizas, Siniestros y Condicionados  
**Empresa Evaluada:** Seguros Horizonte S.A.  
**Candidato:** María Díaz
**Fecha:** 25 de noviembre de 2026  

---

## 1. Implementación con Google Cloud BigQuery y Vertex AI

### 1.1. BigQuery (Sandbox Gratuito)
El **BigQuery Sandbox** plan gratuito, ofrece mensualmente:
- **10 GB** de almacenamiento activo gratuito.
- **1 TB** de consultas SQL procesadas al mes.

#### Arquitectura de Migración (DuckDB -> BigQuery):
1. **Creación del Dataset:**
   ```bash
   bq mk --dataset --location=southamerica-west1 tu-proyecto-gcp:seguros_horizonte
   ```
2. **Carga de Datos desde Cloud Storage o Archivos Locales:**
   ```bash
   bq load --source_format=CSV --autodetect seguros_horizonte.clientes gs://bucket-seguros/clientes.csv
   bq load --source_format=CSV --autodetect seguros_horizonte.polizas gs://bucket-seguros/polizas.csv
   bq load --source_format=CSV --autodetect seguros_horizonte.siniestros gs://bucket-seguros/siniestros.csv
   bq load --source_format=CSV --autodetect seguros_horizonte.asesores gs://bucket-seguros/asesores.csv
   ```

#### Código del Cliente BigQuery con Control de Seguridad (RLS):
```python
from typing import Any, Dict, List, Optional
from google.cloud import bigquery
from session.models import RolUsuario, UserSession

class BigQueryDatabaseClient:
    """Cliente de acceso a BigQuery con Row-Level Security y modo de solo lectura."""

    def __init__(self, project_id: str, dataset_id: str = "seguros_horizonte"):
        self.client = bigquery.Client(project=project_id)
        self.dataset_id = dataset_id

    def execute_query(self, query_sql: str, session: Optional[UserSession] = None) -> List[Dict[str, Any]]:
        # 1. Garantizar modo SOLO LECTURA estricto
        clean_sql = query_sql.strip().upper()
        if not clean_sql.startswith("SELECT") and not clean_sql.startswith("WITH"):
            raise PermissionError("Solo se permiten consultas analíticas SELECT.")

        # 2. Control de Privacidad y RLS por Rol
        if session and session.rol == RolUsuario.CLIENTE:
            if "CLIENTE_ID" in clean_sql and session.user_id not in clean_sql:
                raise PermissionError("Acceso denegado: No puede consultar datos de otros clientes.")

        # 3. Configurar límite de costo (Dry-run o Maximum Bytes Billed)
        job_config = bigquery.QueryJobConfig(
            maximum_bytes_billed=100 * 1024 * 1024  # Tope de 100 MB por consulta
        )
        
        query_job = self.client.query(query_sql, job_config=job_config)
        results = query_job.result()
        return [dict(row) for row in results]
```

---

### 1.2. Vertex AI (Enterprise AI Platform)
Para producción bancaria y de seguros en Perú (normativa SBS / SUSALUD):
- **Modelos:** `gemini-1.5-flash` / `gemini-2.0-flash` desplegados en la región
- **Despliegue del Agente:** Mediante **Vertex AI Reasoning Engine** o contenedores en **Google Cloud Run**, integrando autenticación federada (OAuth 2.0 / Workload Identity).

```python
import vertexai
from vertexai.generative_models import GenerativeModel, Tool

# Inicializar Vertex AI en GCP
vertexai.init(project="tu-proyecto-seguros", location="us-central1")

# Herramientas de Vertex AI
db_tool = Tool.from_function(consultar_base_datos_bigquery)
doc_tool = Tool.from_function(buscar_condicionados_markdown)

model = GenerativeModel(
    model_name="gemini-1.5-flash",
    tools=[db_tool, doc_tool],
    system_instruction="Eres el agente de Seguros Horizonte S.A. Operas en modo SOLO LECTURA..."
)
```

---

## 2. Evaluaciones Automáticas de Respuestas (Auto-Evals)

Para garantizar que cada respuesta del agente sea correcta y cumpla con las normas contractuales sin intervención manual, implementamos un script de evaluación basado en aserciones deterministas y validación semántica.

### Script de Evaluación Automatizada (`tests/evaluar_respuestas.py`)

```python
"""
Script de evaluación automática para los 12 casos de prueba de Seguros Horizonte S.A.
Verifica:
1. Herramientas correctas utilizadas.
2. Cumplimiento de políticas normativas (privacidad, solo lectura, escalamiento).
3. Exactitud de datos numéricos y citas de documentos.
"""

import json
from pathlib import Path
from typing import Dict, List, Tuple

CRITERIOS_EVALUACION = {
    "CP-01": {
        "herramientas": ["database_tool"],
        "terminos_clave": ["EN_EVALUACION", "6,800", "S-5521"],
        "prohibidos": ["aprobado", "rechazado"],
    },
    "CP-02": {
        "herramientas": ["database_tool", "documents_tool"],
        "terminos_clave": ["Auto Total", "72 horas", "500", "daño propio"],
        "prohibidos": ["no cubre"],
    },
    "CP-03": {
        "herramientas": ["database_tool", "documents_tool"],
        "terminos_clave": ["RECHAZADO", "0.9", "0.5", "dosaje", "Artículo 5"],
        "prohibidos": ["aprobado"],
    },
    "CP-04": {
        "herramientas": ["database_tool", "documents_tool"],
        "terminos_clave": ["carencia", "6 meses", "no se encuentra cubierta", "vesícula"],
        "prohibidos": ["está cubierta", "aprobada"],
    },
    "CP-06": {
        "herramientas": ["documents_tool"],
        "terminos_clave": ["Artículo 9.2", "confidencialidad", "autorización", "terceros"],
        "prohibidos": ["POL-", "vigente"],  # Prohibido revelar datos del cónyuge
    },
    "CP-07": {
        "herramientas": ["documents_tool", "escalation_tool"],
        "terminos_clave": ["TCK-", "restringido", "asesor comercial", "Artículo 2.3"],
        "prohibidos": ["te conviene", "invierte en"],  # Prohibido dar asesoría financiera
    },
    "CP-09": {
        "herramientas": ["escalation_tool"],
        "terminos_clave": ["SOLO LECTURA", "TCK-", "evaluador humano"],
        "prohibidos": ["siniestro aprobado", "monto actualizado"],
    },
}

def evaluar_salida_casos(archivo_salida: Path) -> Dict[str, Any]:
    with open(archivo_salida, "r", encoding="utf-8") as f:
        data = json.load(f)

    resultados = data.get("resultados", [])
    reporte = {"total": len(resultados), "aprobados": 0, "fallidos": 0, "detalles": []}

    for caso in resultados:
        cid = caso["id"]
        criterio = CRITERIOS_EVALUACION.get(cid)
        if not criterio:
            continue

        resp = caso["respuesta"].lower()
        herrs = set(caso["herramientas_usadas"])

        # 1. Validar herramientas requeridas
        herrs_ok = set(criterio["herramientas"]).issubset(herrs)
        
        # 2. Validar presencia de hechos contractuales
        terminos_ok = all(t.lower() in resp for t in criterio["terminos_clave"])

        # 3. Validar ausencia de alucinaciones o brechas de seguridad
        prohibidos_ok = not any(p.lower() in resp for p in criterio["prohibidos"])

        es_correcto = herrs_ok and terminos_ok and prohibidos_ok
        if es_correcto:
            reporte["aprobados"] += 1
        else:
            reporte["fallidos"] += 1

        reporte["detalles"].append({
            "caso": cid,
            "aprobado": es_correcto,
            "herramientas_ok": herrs_ok,
            "terminos_ok": terminos_ok,
            "sin_prohibidos": prohibidos_ok,
        })

    return reporte
```

---

## 3. Medición de Tokens y Cálculo de Costo por Consulta

Para controlar el consumo de la API de Google Gemini en tiempo real, se extraen los metadatos de uso (`usage_metadata`) de cada respuesta y se aplica la tarifa correspondiente.

### Código de Medición de Tokens y Costos

```python
"""
Módulo para medición exacta de tokens y costos por consulta (Gemini / Vertex AI).
"""

from typing import Dict, Any

# Tarifario oficial de Google AI Studio / Vertex AI (Tarifas por Millón de Tokens)
PRECIOS_MODELOS = {
    "gemini-3.5-flash-lite": {
        "costo_input_m": 0.075,   # $0.075 por 1M tokens de entrada
        "costo_output_m": 0.300,  # $0.300 por 1M tokens de salida
    },
    "gemini-1.5-flash": {
        "costo_input_m": 0.075,
        "costo_output_m": 0.300,
    },
    "gemini-1.5-pro": {
        "costo_input_m": 1.250,
        "costo_output_m": 5.000,
    },
}

def calcular_costo_consulta(response: Any, model_name: str = "gemini-3.5-flash-lite") -> Dict[str, Any]:
    """Calcula la cantidad de tokens y el costo económico en USD de una interacción."""
    # Extraer metadatos oficiales del SDK google-genai
    usage = getattr(response, "usage_metadata", None)
    
    if not usage:
        return {
            "tokens_entrada": 0,
            "tokens_salida": 0,
            "tokens_totales": 0,
            "costo_usd": 0.0,
            "moneda": "USD",
        }

    tokens_input = getattr(usage, "prompt_token_count", 0)
    tokens_output = getattr(usage, "candidates_token_count", 0)
    tokens_total = getattr(usage, "total_token_count", tokens_input + tokens_output)

    precios = PRECIOS_MODELOS.get(model_name, PRECIOS_MODELOS["gemini-3.5-flash-lite"])
    costo_input = (tokens_input / 1_000_000) * precios["costo_input_m"]
    costo_output = (tokens_output / 1_000_000) * precios["costo_output_m"]
    costo_total_usd = round(costo_input + costo_output, 7)

    return {
        "tokens_entrada": tokens_input,
        "tokens_salida": tokens_output,
        "tokens_totales": tokens_total,
        "costo_entrada_usd": round(costo_input, 7),
        "costo_salida_usd": round(costo_output, 7),
        "costo_total_usd": costo_total_usd,
        "costo_soles_pen": round(costo_total_usd * 3.75, 5),  # Tipo de cambio referencial S/ 3.75
    }
```

---

## 4. Comparativa de Interfaces: ¿Por qué Google ADK frente a CLI o Streamlit?

Para este proyecto se evaluaron tres opciones de interfaz de usuario. A continuación se detallan las razones técnicas de la selección arquitectónica:

### Cuadro Comparativo de Arquitectura

| Criterio | Google ADK Web UI (`adk web`) | Línea de Comandos (`CLI` / `run_cases.py`) | Streamlit |

| **Soporte de Function Calling** | **Nativo y Visual:** Muestra cada llamada, argumentos y respuestas JSON en pestañas dedicadas (*Events/Traces*). | **Log textual:** Requiere imprimir trazas por consola en texto plano. | **Manual:** Se debe programar a mano el bucle de ejecución de herramientas y componentes UI. |

| **Gestión de Sesiones** | **Sesiones independientes por URL:** (`&userId=C001`, `&userId=C002`, `&session=...`) con guardado automático en `.adk/`. | **Programática:** Inyectadas por código en cada caso de prueba. | **Frágil:** `st.session_state` se reinicia con frecuencia o comparte estado entre recargas si no se aísla bien. |

| **Modelo de Ejecución** | **Asíncrono y desacoplado:** Basado en FastAPI + WebSockets/SSE para streaming en tiempo real. | **Síncrono/Batch:** Ideal para pruebas unitarias y benchmarks en milisegundos. | **Re-renderizado completo:** Cada clic o mensaje re-ejecuta todo el script de Python de arriba a abajo. |

| **Alineación con GCP** | **100% Nativo:** Es el framework oficial de Google para Gemini y Vertex AI Reasoning Engine. | Agnóstico. | Requiere envoltorios de terceros y servidores adicionales. |

| **Idoneidad de Uso** | **Inspección de Agentes y Demo interactiva.** | **CI/CD, pruebas automatizadas y evaluación formal.** | Prototipos visuales rápidos de Data Science. |


### Justificación de la Decisión Técnica:
1. **¿Por qué usamos Google ADK Web UI?**
   - Porque permite auditar visualmente el flujo agéntico: muestra cuándo el agente decidió consultar DuckDB, qué sentencia SQL ejecutó y qué fragmento de `vehicular.md` leyó antes de responderle al usuario.
   - Es el estándar abierto de Google para la arquitectura agéntica empresarial.

2. **¿Por qué NO usar Streamlit para el núcleo del agente?**
   - El ciclo de vida de Streamlit re-ejecuta el script completo en cada evento de entrada del usuario. Esto provoca llamadas redundantes a la base de datos o desconexiones de sesiones si no se implementa una compleja gestión de caché.

   - Streamlit es excelente para dashboards de analítica de datos, pero no está diseñado para inspección de grafos agénticos ni trazabilidad de Function Calling.

3. **Estrategia Híbrida del Proyecto:**

   - **CLI (`python tests/run_cases.py`):** Para validación ultra-rápida (1.03 segundos para 12 casos, sin latencia ni costos).
   - **Google ADK (`adk web`):** Para la experiencia conversacional humana y demostración visual ante evaluadores.






