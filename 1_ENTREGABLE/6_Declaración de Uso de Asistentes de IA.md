# README: Agente de Consultas de Pólizas y Siniestros — Seguros Horizonte S.A.

**Prueba Técnica:** Desarrollador Junior de IA Agéntica — Vooxell  
**Candidato:** María Díaz 
**Empresa evaluada:** Seguros Horizonte S.A. 
**Lenguaje:** Python 3.12 
**Modelo de IA configurado:** `gemini-3.5-flash` (Google GenAI SDK)  
**Fecha de referencia del negocio:** `2026-11-25` 

---

## 1. Descripción del Proyecto

Este proyecto implementa un **Agente de IA Agéntica** para atender consultas de clientes y asesores comerciales sobre pólizas, siniestros y coberturas vehiculares, de salud y de vida en **Seguros Horizonte S.A.**

Diseñado bajo las estrictas exigencias de un sector altamente regulado (SBS / SUSALUD), el agente garantiza:
- **Trazabilidad estricta:** Cita explícitamente cada tabla y registro consultado, o el documento Markdown y artículo del condicionado.
- **Factualidad garantizada:** No inventa información ni supone coberturas; ante datos inexistentes declara su ausencia objetivamente.
- **Privacidad y Control de Acceso (Row-Level Security):** Los clientes solo pueden acceder a sus propios registros. Prohíbe acceder a datos de cónyuges o familiares sin autorización formal (Artículo 9.2).
- **Modo de Solo Lectura:** El agente no aprueba siniestros ni muta datos; deriva las decisiones humanas y controversias a evaluadores especializados mediante tickets estructurados.

---

## 2. Requisitos Previos

- **Python 3.10 o superior** (probado y validado en Python 3.12.16).
- Gestor de paquetes `pip` o `uv` (recomendado para máxima velocidad).
- Clave de API de Google AI Studio (`GOOGLE_API_KEY`) para inferencia con modelos Gemini.

---

## 3. Instalación Rápida (< 5 minutos)

Sigue estos cuatro sencillos pasos en tu terminal (PowerShell, Bash o Zsh):

### Paso 1: Clonar o extraer el proyecto
```bash
cd Agente_de_seguros
```

### Paso 2: Crear y activar el entorno virtual
```bash
# Con Python estándar:
python -m venv .venv

# Activar en Windows (PowerShell):
.venv\Scripts\Activate.ps1

# Si aparece un error de permisos ejecuta:
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
dir .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt

# Activar en Linux / macOS:
source .venv/bin/activate
```

*(Si utilizas `uv`, simplemente ejecuta `uv sync` o `uv venv`).*

### Paso 3: Instalar las dependencias
```bash
pip install -r requirements.txt
```

### Paso 4: Configurar variables de entorno (`.env`)
Copia la plantilla `.env.example` para generar tu archivo `.env`:
```bash
# En Windows (PowerShell):
Copy-Item .env.example .env
notepad .env

# En Linux / macOS:
cp .env.example .env
```


Edita el archivo `.env` e ingresa tu API Key:
```env
GOOGLE_GENAI_USE_ENTERPRISE=0
GOOGLE_API_KEY=tu_api_key_aqui
GEMINI_MODEL=gemini-3.5-flash
FECHA_REFERENCIA=2026-11-25
```

```
**Importante: Configuración de API Key**

Para ejecutar el agente, es necesario contar con una API Key de Google Gemini.

Cada usuario deberá generar su propia API Key desde [Google AI Studio](https://aistudio.google.com/apikey) y configurarla en el archivo `.env`, reemplazando el valor `tu_api_key_aqui`.

La API Key es personal y no debe compartirse. No es necesario modificar el código fuente del agente.
```


---

## 4. Ejecución del Agente y de los Casos de Prueba

La solución ofrece múltiples modalidades de ejecución con comandos directos:

### A. Ejecutar los 12 casos de prueba oficiales (Un solo comando)
Ejecuta automáticamente las 12 consultas del enunciado, evalúa su corrección y genera los reportes de salida y auditoría:

```bash
python tests/run_cases.py
```

### B. Ejecutar consultas individuales interactivas (`main.py`)
Puedes consultar directamente al agente simulando una sesión autenticada:

```bash
# Consulta de cliente sobre su propio siniestro:
python main.py --mensaje "Hola, ¿en qué estado está mi siniestro S-5521?" --usuario_id "C001" --rol "cliente"

# Consulta de cliente sobre cobertura de choque:
python main.py --mensaje "Ayer choqué mi auto contra un poste, ¿lo cubre mi póliza?" --usuario_id "C002" --rol "cliente"

# Consulta agregada de asesor comercial:
python main.py --mensaje "¿Cuántos siniestros vehiculares se rechazaron en Q3 2026?" --usuario_id "ASE01" --rol "asesor"
```

### C. Ejecutar la suite completa de pruebas unitarias (`pytest`)
Ejecuta las **64 pruebas automatizadas** que cubren la base de datos, permisos, búsqueda documental, tickets de escalamiento, orquestación del agente y auditoría:

```bash
pytest tests/ -v
```

---

## 5. Estructura de Carpetas del Proyecto

```text
Agente_de_seguros/
├── config/
│   ├── __init__.py
│   └── model_config.py          # Configuración del LLM, API keys y fecha de referencia
├── db/
│   ├── __init__.py
│   ├── base.py                  # Interfaz abstracta BaseDatabaseClient
│   ├── duckdb_client.py         # Conector DuckDB de solo lectura (implementación activa)
│   └── bigquery_client.py       # Conector preparado para migración a BigQuery
├── tools/
│   ├── __init__.py
│   ├── database_tool.py         # Herramienta 1: SQL de solo lectura y control de privacidad
│   ├── documents_tool.py        # Herramienta 2: Búsqueda y citas en condicionados Markdown
│   └── escalation_tool.py       # Herramienta 3: Registro estructurado de tickets humanos
├── session/
│   ├── __init__.py
│   ├── models.py                # Modelos UserSession, RolUsuario y excepciones
│   ├── manager.py               # SessionManager thread-safe con ContextVar
│   └── permissions.py           # Validaciones de permisos y control de acceso
├── datos/
│   ├── clientes.csv             # 40 clientes registrados
│   ├── polizas.csv              # 65 pólizas vigentes y vencidas
│   ├── siniestros.csv           # 80 siniestros registrados
│   ├── asesores.csv             # 2 asesores comerciales autorizados
│   └── diccionario_datos.md     # Diccionario de campos, tipos y relaciones
├── condicionados/
│   ├── condiciones_generales.md # Cláusulas transversales, primas y privacidad (Art. 9.2)
│   ├── vehicular.md             # Pólizas Auto Total / Auto Esencial, choque y robo total
│   ├── salud.md                 # Pólizas Salud Integral / Plus y carencias (Art. 4)
│   └── vida.md                  # Pólizas Vida Protección / Ahorro Plus y asesoría (Art. 2.3)
├── casos_prueba/
│   ├── casos_prueba.json        # 12 casos oficiales para automatización
│   └── casos_prueba.md          # Especificación detallada de casos de prueba
├── tests/
│   ├── run_cases.py             # Script ejecutor y evaluador de los 12 casos
│   ├── test_database.py         # 10 pruebas de la capa de datos DuckDB
│   ├── test_etapa3.py           # 10 pruebas de sesión y permisos
│   ├── test_etapa4.py           # 10 pruebas de búsqueda en condicionados
│   ├── test_etapa5.py           # 12 pruebas de escalamiento y tickets
│   ├── test_etapa6.py           # 13 pruebas de integración del agente
│   └── test_etapa7.py           # 8 pruebas de logs y auditoría JSONL
├── logs/
│   ├── interacciones.jsonl      # Registro de auditoría JSONL de cada interacción
│   └── tickets_escalamiento.json# Base de tickets de atención humana
├── resultados/
│   ├── salida_casos_prueba.json # Resultados JSON generados tras ejecutar los 12 casos
│   └── respuestas_12_casos.json # Copia sincronizada oficial
├── agent.py                     # Núcleo del Agente de IA y pipeline de decisiones
├── audit_logger.py              # Sistema de sanitización y persistencia de auditoría
├── main.py                      # Punto de entrada principal CLI
├── README_project.md            # Guía de instalación y ejecución (este documento)
├── DISENO_project.md            # Documento de arquitectura, decisiones y producción
├── RESULTADOS_project.md        # Evaluación honesta y detallada de los 12 casos
├── requirements.txt             # Dependencias del proyecto
├── .env                         # Variables de entorno locales
└── .env.example                 # Plantilla de variables de entorno
```

---

## 6. Declaración de Uso de Asistentes de IA

En cumplimiento con los requerimientos de entrega estipulados en `ENUNCIADO.pdf`:

- **Asistente de IA utilizado:** Antigravity (Google DeepMind con modelos Gemini 3 Flash / Gemini Pro).
- **Alcance de uso:**
  1. Análisis exploratorio y extracción de relaciones del esquema de datos (`clientes`, `polizas`, `siniestros`, `asesores`).
  2. Generación inicial de la estructura modular y scaffolding de archivos boilerplate.
  3. Soporte en la formulación de expresiones regulares para lematización léxica en español y diseño de la batería de pruebas en `pytest`.
- **Trabajo y autoría técnica propia:** Toda la lógica de negocio, arquitectura en capas, control estricto de privacidad previa a la base de datos, blindaje contra prompt injection, trazabilidad de fuentes y control de solo lectura fueron diseñadas, implementadas y verificadas directamente para la prueba.
