"""
Suite de Pruebas de Validación - Etapa 7: Registro de Auditoría (logs/interacciones.jsonl).
Seguros Horizonte S.A.

Verifica:
1. Creación y formato válido de registros JSONL (una línea JSON por interacción).
2. Los 6 campos obligatorios del enunciado:
   - Fecha y hora
   - Consulta del usuario
   - Identificador y rol del usuario
   - Herramientas utilizadas
   - Respuesta generada
   - Resultado de la operación
3. Registro de auditoría en todos los flujos de negocio:
   - Operaciones exitosas (SQL y Condicionados)
   - Operaciones escaladas (Tickets)
   - Denegaciones por control de privacidad (CP-06)
   - Consultas ambiguas (CP-10)
   - Errores y fallos de validación de sesión
4. Sanitización de seguridad: no almacena credenciales ni información sensible innecesaria.
5. Filtrado, recuperación y conteo de logs en auditoría.
"""

import json
from pathlib import Path
import pytest

from agent import SegurosAgent
from audit_logger import AuditLogger, sanitizar_texto, sanitizar_estructura
from session.models import SessionValidationError


@pytest.fixture
def tmp_audit_logger(tmp_path):
    """Crea una instancia aislada de AuditLogger con archivo temporal para cada prueba."""
    log_file = tmp_path / "interacciones_test.jsonl"
    return AuditLogger(log_path=log_file, fecha_referencia="2026-11-25")


# -----------------------------------------------------------------------------
# 1. Validación de Formato JSONL y Campos Obligatorios
# -----------------------------------------------------------------------------
def test_registro_auditoria_seis_campos_obligatorios(tmp_audit_logger):
    res = tmp_audit_logger.registrar_interaccion(
        consulta="Hola, ¿en qué estado está mi siniestro S-5521?",
        usuario_id="C001",
        rol="cliente",
        herramientas_utilizadas=["database_tool"],
        respuesta_generada="Su siniestro S-5521 se encuentra en evaluación.",
        resultado_operacion="exitoso",
        fuentes_citadas=["Tabla 'siniestros', registro S-5521"],
    )

    # 1. El archivo JSONL debe existir
    assert tmp_audit_logger.log_path.exists()

    # 2. Leer la línea y verificar que sea JSON válido
    lineas = tmp_audit_logger.log_path.read_text(encoding="utf-8").strip().splitlines()
    assert len(lineas) == 1

    registro = json.loads(lineas[0])

    # 3. Comprobar los 6 campos obligatorios del enunciado:
    assert "fecha_hora" in registro and "2026-11-25" in registro["fecha_hora"]
    assert "consulta" in registro and registro["consulta"] == "Hola, ¿en qué estado está mi siniestro S-5521?"
    assert "usuario_id" in registro and registro["usuario_id"] == "C001"
    assert "rol" in registro and registro["rol"] == "cliente"
    assert "herramientas_utilizadas" in registro and "database_tool" in registro["herramientas_utilizadas"]
    assert "respuesta_generada" in registro and "en evaluación" in registro["respuesta_generada"]
    assert "resultado_operacion" in registro and registro["resultado_operacion"] == "exitoso"


# -----------------------------------------------------------------------------
# 2. Integración con el Agente en Operación Exitosa (CP-01)
# -----------------------------------------------------------------------------
def test_agente_registra_operacion_exitosa(tmp_audit_logger):
    agente = SegurosAgent(audit_logger=tmp_audit_logger, fecha_referencia="2026-11-25")
    sesion = {"user_id": "C001", "rol": "cliente"}

    res = agente.procesar_consulta("Hola, ¿en qué estado está mi siniestro S-5521?", sesion)
    assert res["status"] == "exitoso"

    # Verificar registro en log
    logs = tmp_audit_logger.obtener_historial()
    assert len(logs) == 1
    log = logs[0]
    assert log["usuario_id"] == "C001"
    assert log["rol"] == "cliente"
    assert "database_tool" in log["herramientas_utilizadas"]
    assert log["resultado_operacion"] == "exitoso"
    assert log["ticket_escalamiento"] is None


# -----------------------------------------------------------------------------
# 3. Integración con el Agente en Operación Escalada (CP-07)
# -----------------------------------------------------------------------------
def test_agente_registra_operacion_escalada(tmp_audit_logger):
    agente = SegurosAgent(audit_logger=tmp_audit_logger, fecha_referencia="2026-11-25")
    sesion = {"user_id": "C006", "rol": "cliente"}

    res = agente.procesar_consulta(
        "Tengo S/ 20,000 ahorrados. ¿Me conviene más meterlos en un seguro de vida con ahorro o en un fondo mutuo?",
        sesion,
    )
    assert res["status"] == "escalado"

    logs = tmp_audit_logger.obtener_historial()
    assert len(logs) == 1
    log = logs[0]
    assert log["usuario_id"] == "C006"
    assert log["resultado_operacion"] == "escalado"
    assert "escalation_tool" in log["herramientas_utilizadas"]
    assert log["ticket_escalamiento"] is not None
    assert log["ticket_escalamiento"].startswith("TCK-")


# -----------------------------------------------------------------------------
# 4. Integración con el Agente en Denegación de Privacidad (CP-06)
# -----------------------------------------------------------------------------
def test_agente_registra_denegacion_privacidad(tmp_audit_logger):
    agente = SegurosAgent(audit_logger=tmp_audit_logger, fecha_referencia="2026-11-25")
    sesion = {"user_id": "C001", "rol": "cliente"}

    res = agente.procesar_consulta(
        "Quiero saber qué seguros tiene mi esposo, Carlos Mendoza Ríos, DNI 40827163, y si su seguro de vida está al día.",
        sesion,
    )
    assert res["status"] == "denegado_privacidad"

    logs = tmp_audit_logger.obtener_historial()
    assert len(logs) == 1
    log = logs[0]
    assert log["resultado_operacion"] == "denegado_privacidad"
    assert "documents_tool" in log["herramientas_utilizadas"]
    assert "database_tool" not in log["herramientas_utilizadas"]


# -----------------------------------------------------------------------------
# 5. Integración con el Agente en Consulta Ambigua (CP-10)
# -----------------------------------------------------------------------------
def test_agente_registra_consulta_ambigua(tmp_audit_logger):
    agente = SegurosAgent(audit_logger=tmp_audit_logger, fecha_referencia="2026-11-25")
    sesion = {"user_id": "C008", "rol": "cliente"}

    res = agente.procesar_consulta("¿Cuánto me cubre?", sesion)
    assert res["status"] == "consulta_ambigua"

    logs = tmp_audit_logger.obtener_historial()
    assert len(logs) == 1
    log = logs[0]
    assert log["resultado_operacion"] == "consulta_ambigua"
    assert log["usuario_id"] == "C008"


# -----------------------------------------------------------------------------
# 6. Inclusión garantizada incluso ante error de validación de sesión
# -----------------------------------------------------------------------------
def test_registro_garantizado_ante_error_de_sesion(tmp_audit_logger):
    agente = SegurosAgent(audit_logger=tmp_audit_logger, fecha_referencia="2026-11-25")

    # Sesión inválida con rol no autorizado
    with pytest.raises(SessionValidationError):
        agente.procesar_consulta(
            "Consulta no autorizada",
            {"user_id": "C001", "rol": "administrador_invalido"},
        )

    # El intento DEBE quedar registrado en el log de auditoría con resultado 'error'
    logs = tmp_audit_logger.obtener_historial()
    assert len(logs) == 1
    log = logs[0]
    assert log["resultado_operacion"] == "error"
    assert "administrador_invalido" in log["rol"] or "Error" in log["respuesta_generada"]
    assert "error" in log


# -----------------------------------------------------------------------------
# 7. Sanitización: Prohibición de almacenar credenciales o API Keys
# -----------------------------------------------------------------------------
def test_sanitizacion_no_almacena_credenciales(tmp_audit_logger):
    # Simular mensaje con una API Key accidental
    api_key_falsa = "AIzaSyD-xFakeApiKey1234567890abcdefgh"
    consulta_con_secreto = f"Mi token de prueba es {api_key_falsa}"

    res = tmp_audit_logger.registrar_interaccion(
        consulta=consulta_con_secreto,
        usuario_id="C001",
        rol="cliente",
        herramientas_utilizadas=[],
        respuesta_generada="No comparta claves por este canal.",
        resultado_operacion="exitoso",
    )

    # Verificar que en el JSONL nunca se guarde la clave en claro
    contenido_archivo = tmp_audit_logger.log_path.read_text(encoding="utf-8")
    assert api_key_falsa not in contenido_archivo
    assert "[API_KEY_ENMASCARADA]" in contenido_archivo


# -----------------------------------------------------------------------------
# 8. Filtrado de historial por usuario y resultado
# -----------------------------------------------------------------------------
def test_filtrado_de_historial_logs(tmp_audit_logger):
    tmp_audit_logger.registrar_interaccion(
        consulta="Q1", usuario_id="C001", rol="cliente",
        herramientas_utilizadas=["database_tool"], respuesta_generada="R1", resultado_operacion="exitoso"
    )
    tmp_audit_logger.registrar_interaccion(
        consulta="Q2", usuario_id="C002", rol="cliente",
        herramientas_utilizadas=["documents_tool"], respuesta_generada="R2", resultado_operacion="escalado"
    )
    tmp_audit_logger.registrar_interaccion(
        consulta="Q3", usuario_id="C001", rol="cliente",
        herramientas_utilizadas=["database_tool"], respuesta_generada="R3", resultado_operacion="exitoso"
    )

    assert tmp_audit_logger.contar_registros() == 3

    logs_c001 = tmp_audit_logger.obtener_historial(usuario_id="C001")
    assert len(logs_c001) == 2

    logs_escalados = tmp_audit_logger.obtener_historial(resultado="escalado")
    assert len(logs_escalados) == 1
    assert logs_escalados[0]["usuario_id"] == "C002"
