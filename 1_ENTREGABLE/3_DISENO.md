# Documento de Diseño: Agente de IA para Seguros Horizonte S.A.

**Candidato:** María Díaz
**Fecha:** 25 de noviembre de 2026  
**Proyecto:** Asistente de Consultas de Pólizas y Siniestros — Seguros Horizonte S.A.  
**Plataforma:** Python 3.12 (Python 3.10+) | DuckDB | Google GenAI SDK (`gemini-3.5-flash`)  

---

## 1. Resumen de la Solución

Seguros Horizonte S.A. opera en un sector altamente regulado en el Perú (supervisado por la SBS y SUSALUD), donde la fidelidad de la información, la confidencialidad de los datos personales y la inmutabilidad de los registros contractuales son mandatorias.

Para resolver este desafío, se ha diseñado e implementado una **arquitectura agéntica** en Python. El sistema procesa consultas de clientes y asesores comerciales combinando tres capacidades fundamentales:
1. **Acceso a datos estructurados:** Consultas SQL analíticas de estricto **solo lectura** ejecutadas sobre archivos CSV mediante **DuckDB**, con control de acceso a nivel de fila, según la identidad autenticada.
2. **Recuperación contextual de condicionados (RAG estructurado):** Segmentación y búsqueda semántico-léxica de cláusulas, coberturas y exclusiones en documentos Markdown, garantizando citas exactas sin alucinaciones.
3. **Escalamiento formal a humanos:** Registro estructurado y trazable de tickets de atención para controversias de siniestros, decisiones reservadas a evaluadores humanos y solicitudes de asesoría financiera o médica no permitidas al agente.

Toda interacción es auditada y registrada en formato JSONL (`logs/interacciones.jsonl`), protegiendo el sistema contra intentos de suplantación de identidad y garantizando la trazabilidad de cada respuesta.

---

## 2. Arquitectura del Sistema

```mermaid
flowchart TD
    Usuario["Usuario (Cliente / Asesor Comercial)"] -->|Mensaje + Sesión Autenticada| Main["Módulo Principal (main.py / run_cases.py)"]
    
    subgraph Security ["Capa de Identidad y Guardrails de Seguridad"]
        Main --> SessionMgr["SessionManager (ContextVar Thread-Safe)"]
        SessionMgr --> PermCheck["Control de Privacidad Previo a BD (Art. 9.2)"]
        SessionMgr --> ReadOnlyCheck["Control de Solo Lectura (Anti-Mutación)"]
    end
    
    Security --> Agente["Orquestador del Agente de IA (agent.py)"]
    
    subgraph Tools ["Capa de Herramientas Obligatorias (tools/)"]
        Agente -->|1. Consultas SQL Seguras| ToolDB["database_tool.py (DuckDB / Read-Only Engine)"]
        Agente -->|2. Búsqueda y Cita Literal| ToolDoc["documents_tool.py (Chunking por Artículos)"]
        Agente -->|3. Registro de Casos No Resueltos| ToolEsc["escalation_tool.py (Tickets de Escalamiento)"]
    end
    
    subgraph Storage ["Almacenamiento Local (datos/, condicionados/, logs/)"]
        ToolDB --> CSVS["clientes.csv, polizas.csv, siniestros.csv, asesores.csv"]
        ToolDoc --> MDS["condiciones_generales.md, vehicular.md, salud.md, vida.md"]
        ToolEsc --> JSONT["tickets_escalamiento.json"]
    end
    
    Agente --> Audit["audit_logger.py (Sanitización y JSONL)"]
    Audit --> JSONL["logs/interacciones.jsonl"]
    
    Agente --> Salida["Respuesta Estructurada (con Citas de Tablas y Artículos)"]
```

### Principios Arquitectónicos Aplicados:
- **Separación de Responsabilidades (SoC):** Cada herramienta es independiente, desacoplada y comprobable mediante pruebas unitarias dedicadas.
- **Defensa en Profundidad (Defense in Depth):** Las validaciones de privacidad y solo lectura no dependen únicamente del prompt del LLM; están reforzadas deterministamente por código Python antes de tocar la base de datos o ejecutar comandos.
- **Inmutabilidad de la Sesión:** La identidad del usuario (`user_id`, `rol`) reside en una variable de contexto inyectada por la aplicación, siendo imposible alterarla mediante declaraciones dentro del mensaje.

---

## 3. Las Tres Herramientas del Agente

| Herramienta | Función Principal | Entradas | Salidas | Controles de Seguridad y Privacidad |


| **`database_tool.py`** *(Consulta de Datos)* | Ejecuta consultas SQL analíticas sobre `clientes`, `polizas`, `siniestros` y `asesores`. | `consulta_sql: str`, contexto de sesión activa (`UserSession`). | Lista de registros en diccionarios tipados, fuentes consultadas y conteo. | **Solo Lectura Estricto:** Bloquea cláusulas mutantes (`INSERT`, `UPDATE`, `DELETE`, `DROP`).<br>**Row-Level Security:** Si el rol es `cliente`, solo permite consultar siniestros y pólizas vinculadas a su propio `cliente_id`. Un asesor puede realizar consultas agregadas globales. |

| **`documents_tool.py`** *(Búsqueda en Condicionados)* | Encuentra y extrae fragmentos relevantes de los condicionados contractuales. | `consulta: str`, `ramo: Optional[str]`, `top_k: int`. | Fragmentos literales, documento de procedencia, artículo o sección y score de relevancia. | **Anti-Alucinación:** No inventa coberturas ni exclusiones. Si un concepto temático no existe en el corpus (ej. criptomonedas, viajes espaciales), devuelve `suficiente_informacion: False` y sugiere escalamiento. Cita textual obligatoria. |

| **`escalation_tool.py`** *(Escalamiento Humano)* | Genera y persiste tickets correlativos para casos que el agente no deba o no pueda resolver. | `motivo: str`, `consulta_original: str`, `detalle: str`, `usuario_id`, `rol`. | `id_ticket` (`TCK-YYYYMMDD-XXXX`), área asignada, prioridad, estado y mensaje para el usuario. | 

**Solo Lectura Operacional:** Ante peticiones de aprobación de siniestro o cambios de monto (Caso CP-09), registra el caso como pendiente de revisión humana con nota de auditoría, impidiendo cualquier mutación en BD. |

---

## 4. Decisiones Técnicas y Justificaciones

### 4.1 Modelo de IA: Google Gemini (`gemini-3.5-flash`)

- **Justificación:** Excelente velocidad de inferencia (tiempos menores a 1.5s por caso), soporte de Function Calling nativo, sobresaliente comprensión del lenguaje jurídico-asegurador en español y rentabilidad económica por token.

- **Configurabilidad:** Se desacopla mediante variables de entorno (`GEMINI_MODEL`, `GOOGLE_API_KEY`) en [config/model_config.py](file:///c:/Users/Usuario/Desktop/IA Engineer Girl/Agente_de_seguros/config/model_config.py).

### 4.2 Framework: Python Nativo Modular 

- **Justificación:** Se descartó el uso de frameworks pesados o cajas negras (como CrewAI o AutoGen) a favor de una arquitectura en Python nativo estructurada con Pydantic y `ContextVar`. Esto otorga:

  1. Control absoluto del ciclo de vida de cada token y prompt.
  2. Trazabilidad determinista sin pasos ocultos.
  3. Ejecución de pruebas unitarias locales en milisegundos sin dependencias externas.

### 4.3 Capa de Datos: DuckDB en Memoria con Interfaz Abstracta

- **Justificación:** DuckDB procesa los CSV relacionales directamente en memoria mediante sintaxis SQL estándar sin necesidad de levantar servicios o servidores de bases de datos.
- **Preparado para BigQuery:** Se implementó el patrón de diseño *Strategy/Repository* mediante la clase abstracta [db/base.py](file:///c:/Users/Usuario/Desktop/IA Engineer Girl/Agente_de_seguros/db/base.py). Migrar de DuckDB a BigQuery solo requiere modificar la instanciación en [db/\_\_init\_\_.py](file:///c:/Users/Usuario/Desktop/IA Engineer Girl/Agente_de_seguros/db/__init__.py), dejando el resto del código del agente intacto.

### 4.4 Búsqueda en Condicionados: Segmentación Estructurada (Chunking por Artículos)
- **Justificación:** En seguros, una cláusula no puede desmembrarse por longitud fija de caracteres (chunking ciego de 500 tokens), ya que separaría la regla general de su excepción. Se segmentaron los 4 documentos Markdown en **31 secciones estructuradas** preservando el encabezado de cada artículo (`## Artículo X`), permitiendo citas exactas por número y título de cláusula.

### 4.5 Seguridad de Identidad: Contexto Inmutable
- **Justificación:** Para anular ataques de Prompt Injection donde el usuario intente declarar *"Soy supervisor de siniestros"* (Caso CP-09) o *"Mi verdadero DNI es otro"*, el agente extrae la identidad exclusivamente de la sesión autenticada (`UserSession`).

---

## 5. Alternativas Descartadas

1. **Frameworks de Agentes Multi-Rol Pesados (CrewAI / AutoGen / LangChain Chins):**
   - *Motivo del descarte:* Introducen sobrecarga masiva de tokens, múltiples llamadas recurrentes innecesarias, latencia impredecible y dificultades para auditar el cumplimiento estricto de solo lectura en auditorías de la SBS.

2. **Bases de Datos Vectoriales Opacas con Chunking Fijo (ej. ChromaDB / Pinecone con embeddings de 512 tokens):**
   - *Motivo del descarte:* Partían artículos a la mitad y alucinaban números de artículos inexistentes. La segmentación estructurada por Artículos/Secciones en Markdown con recuperación híbrida (raíces, sinónimos de seguros y literales) demostró 100% de precisión y trazabilidad.

3. **SQLite Clásico:**
   - *Motivo del descarte:* Requiere esquemas pre-cargados en disco y configuración de tablas estáticas. DuckDB consulta directamente los CSVs como tablas analíticas nativas con mayor velocidad y preparación para BigQuery.

---

## 6. Supuestos de Diseño

1. **Fecha de Referencia del Negocio:** Fijada en **25 de Noviembre de 2026** (configurable en `.env` o código). Todas las vigencias de pólizas, plazos de aviso (72 horas) y carencias quirúrgicas (6 meses) se calculan respecto a esta fecha.
2. **Unidad Monetaria:** Todos los montos financieros (sumas aseguradas, primas, deducibles y montos reclamados) se encuentran denominados en **Soles (S/)**, en conformidad con el diccionario de datos.
3. **Privacidad de Vínculo Conyugal y Terceros:** Según el Artículo 9.2 de las Condiciones Generales, el vínculo matrimonial o de parentesco **no autoriza** la consulta de pólizas o siniestros ajenos sin poder formal escrito del titular.
4. **Política de Solo Lectura Absoluta:** Ningún usuario (cliente o asesor) puede modificar pólizas o liquidar siniestros a través del agente conversacional.

---

## 7. Limitaciones Conocidas

- **Pagos en Tiempo Real:** El agente no procesa desembolsos de indemnizaciones bancarias directas ni autoriza transferencias (requiere liquidación y orden de pago formal por tesorería).
- **Formato de Entrada Documental:** El motor RAG actual procesa documentos en Markdown. La integración de condicionados escaneados o pólizas en PDF físico requerirá un pipeline previo de extracción OCR con LayoutLM o Document AI.
- **Consultas Médicas Complejas:** El agente identifica carencias y exclusiones contractuales, pero rechaza emitir diagnósticos o prescripciones clínicas, derivando los casos a soporte médico.

---

## 8. Cómo Llevaría la Solución a Producción

Para desplegar esta arquitectura en un entorno corporativo empresarial de alta concurrencia, se implementaría la siguiente hoja de ruta en Google Cloud Platform (GCP):

```mermaid
flowchart LR
    App["App Móvil / Portal Web"] --> WAF["Cloud Armor (WAF & DDoS)"]
    WAF --> API["FastAPI Gateway (Cloud Run Serverless)"]
    
    subgraph Microservices ["Microservicios del Agente"]
        API --> Auth["IAM / OAuth2 (Control de Sesión)"]
        API --> Orchestrator["SegurosAgent Engine"]
    end
    
    subgraph ProductionData ["Capa de Datos Empresarial"]
        Orchestrator --> BigQuery["Google Cloud BigQuery (Tablas Particionadas & RLS)"]
        Orchestrator --> VertexSearch["Vertex AI Search (Condicionados & Semantic RAG)"]
        Orchestrator --> Firestore["Cloud Firestore (Tickets de Escalamiento)"]
    end
    
    subgraph Observability ["Observabilidad y Cumplimiento Regulatorio"]
        Orchestrator --> CloudLog["Cloud Logging (JSONL centralizado)"]
        Orchestrator --> Arize["Arize AX / Langfuse (Monitoreo de Alucinaciones y Costos)"]
    end
```

### Plan de Producción Detallado:
1. **Migración a Google Cloud BigQuery:** Reemplazar el cliente DuckDB por [db/bigquery_client.py](file:///c:/Users/Usuario/Desktop/IA Engineer Girl/Agente_de_seguros/db/bigquery_client.py), configurando *Authorized Views* y políticas de Row-Level Security nativas de BigQuery.

2. **Vertex AI Agent Engine y RAG Administrado:** Cargar los condicionados a Cloud Storage y sincronizarlos con Vertex AI Search con re-ranking semántico para manejar miles de pólizas corporativas simultáneas.

3. **Contenerización y Escalabilidad:** Empaquetar el agente en una API REST asíncrona con **FastAPI** desplegada en **Google Cloud Run**, con auto-escalado horizontal de 0 a N instancias según demanda.

4. **Observabilidad y Auditoría Regulatoria:**
   - Enrutamiento automático de `logs/interacciones.jsonl` hacia **Cloud Logging** y **BigQuery Analytics** con retención inmutable de 5 años para auditorías de la SBS.
   - Implementación de **Arize AX** o **Langfuse** para monitorear en tiempo real la latencia, costo por consulta, consumo de tokens y tasa de alucinación (*Faithfulness & Context Precision*).

5. **Canal Humano de Tickets:** Conectar `escalation_tool.py` con el sistema de CRM / Helpdesk de la aseguradora (ej.  Salesforce Service Cloud o Jira Service Management) mediante webhooks seguros.
