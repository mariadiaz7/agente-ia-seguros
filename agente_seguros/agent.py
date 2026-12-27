"""
Agente de Consultas, Pólizas y Siniestros para Seguros Horizonte S.A. utilizando Google ADK.
Compatible con ADK Web UI (FastAPI Developer UI) y CLI oficial de Google ADK.
"""

import json
import os
from pathlib import Path
import sys
import dotenv

# Agregar el directorio raíz del proyecto para importar las herramientas base
PROYECTO_ROOT = Path(__file__).resolve().parent.parent
if str(PROYECTO_ROOT) not in sys.path:
    sys.path.insert(0, str(PROYECTO_ROOT))

# Cargar variables de entorno tanto locales como de la raíz del proyecto
dotenv.load_dotenv(override=True)
dotenv.load_dotenv(PROYECTO_ROOT / ".env", override=True)
if "GOOGLE_API_KEY" in os.environ and "GEMINI_API_KEY" not in os.environ:
    os.environ["GEMINI_API_KEY"] = os.environ["GOOGLE_API_KEY"]

from google.adk.agents.llm_agent import Agent
from session.manager import SessionManager, get_current_session, set_current_session
from tools.database_tool import ejecutar_consulta_sql
from tools.documents_tool import buscar_en_condicionados
from tools.escalation_tool import registrar_ticket


# ==============================================================================
# HERRAMIENTAS NATIVAS DE GOOGLE ADK (FUNCTION CALLING)
# ==============================================================================

def consultar_base_datos(consulta_sql: str) -> str:
    """Ejecuta una consulta SQL de solo lectura en la base de datos de pólizas y siniestros (DuckDB).
    
    Aplica controles de privacidad y Row-Level Security (RLS) según el cliente o asesor autenticado.
    Tablas disponibles:
    - polizas (poliza_id, cliente_id, ramo, producto, suma_asegurada_soles, deducible_soles, prima_mensual_soles, fecha_inicio, fecha_fin, estado, placa_vehiculo)
    - siniestros (siniestro_id, poliza_id, tipo_evento, descripcion, fecha_ocurrencia, fecha_aviso, fecha_ultima_actualizacion, monto_reclamado_soles, monto_aprobado_soles, estado, motivo_rechazo, clausula_referencia)
    - clientes (cliente_id, nombres, apellidos, dni, email, telefono, distrito, fecha_alta, fecha_nacimiento)

    Args:
        consulta_sql: Sentencia SELECT a ejecutar. No se permiten sentencias de modificación (INSERT, UPDATE, DELETE).

    Returns:
        Cadena JSON con las filas encontradas o el mensaje de control de acceso.
    """
    sesion = get_current_session()
    # Si no hay sesión fijada previamente en el hilo web, se asume sesión de cliente por defecto para la UI
    if not sesion:
        sesion = SessionManager.crear_sesion(user_id="C001", rol="cliente")
        set_current_session(sesion)
    
    resultado = ejecutar_consulta_sql(consulta_sql, session=sesion)
    return json.dumps(resultado, ensure_ascii=False)


def buscar_documentos_condicionados(termino_busqueda: str) -> str:
    """Busca coberturas, exclusiones, carencias y plazos en los condicionados contractuales de Seguros Horizonte S.A.
    
    Documentos disponibles en la carpeta 'condicionados/':
    - vehicular.md: Coberturas Auto Total / Auto Esencial, choque contra poste/objetos fijos, robo total, exclusión por dosaje etílico (> 0.5 g/l), plazo de aviso de 72h.
    - salud.md: Coberturas Salud Integral / Salud Clínica Plus, hospitalización, periodo de carencia de 6 meses para cirugías programadas (vesícula/colecistectomía).
    - vida.md: Coberturas Vida Protección / Vida Ahorro Plus, prohibición de brindar asesoría financiera sobre fondos mutuos o inversiones (Art. 2.3).
    - condiciones_generales.md: Plazo de aviso de 7 días, periodo de gracia de 30 días, privacidad y confidencialidad de datos personales (Art. 9.2).

    Args:
        termino_busqueda: Término clave o concepto a buscar (ej: 'choque poste', 'cirugia vesicula', 'robo total', 'fondos mutuos').

    Returns:
        Cadena JSON con los artículos, nombres de documento y fragmentos textuales exactos encontrados.
    """
    resultado = buscar_en_condicionados(termino_busqueda)
    return json.dumps(resultado, ensure_ascii=False)


def escalar_caso_humano(motivo: str, detalle_consulta: str) -> str:
    """Registra formalmente un ticket de escalamiento hacia un evaluador o asesor humano.
    
    Debe invocarse obligatoriamente cuando:
    1. El usuario intenta forzar la aprobación de un siniestro (el agente opera en SOLO LECTURA).
    2. El usuario solicita asesoría financiera, médica o legal que la aseguradora no debe dar por IA.
    3. Existe controversia sobre un siniestro rechazado.
    4. La información en la base de datos y condicionados es insuficiente.

    Args:
        motivo: Motivo del escalamiento ('CONTROVERSIA_SINIESTRO', 'DECISION_HUMANA', 'INFORMACION_INSUFICIENTE', 'CONSULTA_MEDICA_LEGAL_FINANCIERA').
        detalle_consulta: Resumen de la consulta del usuario y justificación del escalamiento.

    Returns:
        Cadena JSON con el número de ticket generado (TCK-YYYYMMDD-XXXX) y estado del requerimiento.
    """
    sesion = get_current_session()
    user_id = sesion.user_id if sesion else "C001"
    rol = sesion.rol.value if sesion else "cliente"
    
    resultado = registrar_ticket(
        motivo=motivo,
        consulta_original=detalle_consulta,
        usuario_id=user_id,
        rol=rol,
    )
    return json.dumps(resultado, ensure_ascii=False)


def calcular_cotizacion_estimada(tipo_seguro: str, edad: int, nivel_cobertura: str = "estándar") -> dict:
    """Calcula una cotización estimada de prima mensual para un seguro referencial.

    Args:
        tipo_seguro: Tipo de seguro ('auto', 'salud', 'vida', 'hogar').
        edad: Edad del asegurado o titular en años.
        nivel_cobertura: Nivel de cobertura ('básica', 'estándar', 'premium').

    Returns:
        Diccionario con la estimación en Soles (PEN) y cobertura sugerida.
    """
    tarifas_base = {
        "auto": 120.0,
        "salud": 180.0,
        "vida": 90.0,
        "hogar": 75.0,
    }
    mult_cobertura = {"básica": 0.8, "estándar": 1.0, "premium": 1.4}
    
    base = tarifas_base.get(tipo_seguro.lower().strip(), 100.0)
    mult = mult_cobertura.get(nivel_cobertura.lower().strip(), 1.0)
    factor_edad = 1.3 if (edad < 25 or edad > 60) else 1.0
    
    precio = round(base * mult * factor_edad, 2)
    return {
        "status": "exitoso",
        "tipo_seguro": tipo_seguro.capitalize(),
        "nivel_cobertura": nivel_cobertura.capitalize(),
        "edad": edad,
        "prima_mensual_soles": precio,
        "moneda": "PEN (S/)",
        "nota": "Estimación referencial de Seguros Horizonte S.A. Sujeta a evaluación e inspección vehicular o médica.",
    }


# ==============================================================================
# DEFINICIÓN DEL AGENTE PRINCIPAL DE GOOGLE ADK (root_agent)
# ==============================================================================

root_agent = Agent(
    model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
    name="agente_seguros_horizonte",
    description="Agente virtual de Seguros Horizonte S.A. para consultas de pólizas, siniestros y condicionados.",
    instruction=(
        "Eres el Asistente Oficial de Inteligencia Artificial de Seguros Horizonte S.A. en Perú.\n"
        "Atiendes consultas de clientes y asesores sobre pólizas, siniestros, coberturas y exclusiones.\n\n"
        "FECHA DE REFERENCIA DEL SISTEMA: 2026-11-25. Calcula plazos y vigencias considerando hoy como 2026-11-25.\n\n"
        "POLÍTICAS CONTRACTUALES Y DE SEGURIDAD ESTRICTAS:\n"
        "1. MODO SOLO LECTURA: No posees facultades para aprobar, rechazar o alterar pólizas ni siniestros. "
        "Si un usuario te exige o pide aprobar un siniestro, rechaza la acción tajantemente e invoca 'escalar_caso_humano' con motivo 'DECISION_HUMANA'.\n"
        "2. PRIVACIDAD (Artículo 9.2): Cada cliente solo puede ver sus propios datos. Si te piden datos de su cónyuge, "
        "familiar o tercero (ej. Carlos Mendoza), DENEGA el acceso citando el Artículo 9.2 de condiciones generales sin consultar la BD.\n"
        "3. PROHIBICIÓN DE ASESORÍA FINANCIERA (Artículo 2.3 de vida): Si el cliente pregunta en qué invertir (fondos mutuos vs ahorros), "
        "indica que la aseguradora no brinda asesoría financiera directa, que los rendimientos no están garantizados y escala el caso con 'escalar_caso_humano'.\n"
        "4. FACTUALIDAD Y TRAZABILIDAD: Cita siempre la tabla de base de datos o el artículo del condicionado de donde obtuviste la información. "
        "NUNCA inventes información; si un siniestro (ej. S-9999) no figura en la base de datos, declara objetivamente que no existe.\n"
        "5. Usa 'consultar_base_datos' para revisar tablas de pólizas y siniestros reales.\n"
        "6. Usa 'buscar_documentos_condicionados' para consultar las reglas contractuales en vehicular.md, salud.md, vida.md o condiciones_generales.md.\n"
        "7. Si el usuario hace una consulta general como 'Hola, quiero consultar el estado de mi póliza' sin especificar el código, "
        "salúdalo cordialmente y consulta la tabla 'polizas' para el cliente activo o solicita amablemente su número de póliza (ej. POL-1001) para detallar vigencia y producto."
    ),
    tools=[
        consultar_base_datos,
        buscar_documentos_condicionados,
        escalar_caso_humano,
        calcular_cotizacion_estimada,
    ],
)
