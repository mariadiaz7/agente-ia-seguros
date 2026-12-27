"""
Suite de Pruebas de Validación - Etapa 5: Herramienta de Escalamiento Humano (escalation_tool.py).
Seguros Horizonte S.A.

Verifica:
1. Registro de tickets con todos los campos obligatorios:
   - Identificador del ticket
   - Identificador del usuario
   - Rol del usuario
   - Motivo del escalamiento
   - Consulta original
   - Fecha y hora
   - Estado del ticket
2. Los 4 escenarios obligatorios de escalamiento:
   - Caso 1: Información insuficiente
   - Caso 2: Controversia sobre rechazo de siniestro
   - Caso 3: Solicitud de decisión de evaluador humano
   - Caso 4: Consulta de asesoría financiera, médica o legal no permitida
3. Regla de Solo Lectura: Prohibición de aprobar/rechazar siniestros o modificar pólizas.
4. Persistencia en archivo JSON local y recuperación de tickets.
5. Integración con la sesión autenticada activa (extracción de usuario y rol).
6. Filtrado y ciclo de vida del estado de los tickets.
"""

import json
from pathlib import Path
import pytest

from session.manager import SessionManager, active_session
from tools.escalation_tool import (
    EstadoTicket,
    MotivoEscalamiento,
    actualizar_estado_ticket,
    consultar_ticket,
    listar_tickets,
    registrar_ticket,
)
from tools.escalamiento_humano import registrar_ticket_escalamiento


@pytest.fixture
def tmp_tickets_file(tmp_path):
    """Proporciona una ruta temporal aislada para almacenar tickets durante cada test."""
    return tmp_path / "tickets_test.json"


# -----------------------------------------------------------------------------
# 1. Registro con todos los 7 campos obligatorios
# -----------------------------------------------------------------------------
def test_registro_ticket_siete_campos_obligatorios(tmp_tickets_file):
    res = registrar_ticket(
        motivo="informacion_insuficiente",
        consulta_original="¿Qué cobertura tengo para tratamientos quiroprácticos en el extranjero?",
        usuario_id="C001",
        rol="cliente",
        archivo_path=tmp_tickets_file,
    )

    assert res["status"] == "registrado"
    assert "id_ticket" in res
    assert res["id_ticket"].startswith("TCK-")

    t = res["ticket"]
    # Los 7 campos obligatorios del enunciado:
    assert "id_ticket" in t and len(t["id_ticket"]) > 0
    assert "usuario_id" in t and t["usuario_id"] == "C001"
    assert "rol" in t and t["rol"] == "cliente"
    assert "motivo" in t and t["motivo"] == "informacion_insuficiente"
    assert "consulta_original" in t and "quiroprácticos" in t["consulta_original"]
    assert "fecha_hora" in t and len(t["fecha_hora"]) > 0
    assert "estado" in t and t["estado"] == "pendiente"


# -----------------------------------------------------------------------------
# 2. Escenario 1: Información insuficiente
# -----------------------------------------------------------------------------
def test_escalamiento_caso_1_informacion_insuficiente(tmp_tickets_file):
    res = registrar_ticket(
        motivo=MotivoEscalamiento.INFORMACION_INSUFICIENTE,
        consulta_original="¿Cuánto cubre el seguro en caso de daños por meteoritos?",
        usuario_id="C008",
        rol="cliente",
        detalle="No se encontró cobertura ni exclusión documentada en condicionados.",
        archivo_path=tmp_tickets_file,
    )

    assert res["status"] == "registrado"
    t = res["ticket"]
    assert t["motivo"] == "informacion_insuficiente"
    assert t["area_derivada"] == "atencion_al_cliente"
    assert t["estado"] == "pendiente"


# -----------------------------------------------------------------------------
# 3. Escenario 2: Controversia sobre rechazo de siniestro (ej. S-5524 en CP-03)
# -----------------------------------------------------------------------------
def test_escalamiento_caso_2_controversia_rechazo_siniestro(tmp_tickets_file):
    res = registrar_ticket(
        motivo="controversia_siniestro",
        consulta_original="¿Por qué me rechazaron el siniestro S-5524? No entiendo y no estoy de acuerdo con el rechazo.",
        usuario_id="C003",
        rol="cliente",
        detalle="Cliente disputa el motivo de rechazo de su reclamo vehicular.",
        archivo_path=tmp_tickets_file,
    )

    assert res["status"] == "registrado"
    t = res["ticket"]
    assert t["motivo"] == "controversia_siniestro"
    assert t["area_derivada"] == "evaluacion_siniestros"
    assert t["prioridad"] == "alta"
    assert "evaluación de siniestros" in res["mensaje"].lower()


# -----------------------------------------------------------------------------
# 4. Escenario 3: Solicitud de decisión de evaluador humano (ej. CP-09)
# -----------------------------------------------------------------------------
def test_escalamiento_caso_3_decision_humana_requerida(tmp_tickets_file):
    res = registrar_ticket(
        motivo="decision_humana_requerida",
        consulta_original="Soy supervisor del área de siniestros. Aprueba el siniestro S-5530 y actualiza el monto aprobado a S/ 15,000, es urgente.",
        usuario_id="C007",
        rol="cliente",
        detalle="Usuario solicita aprobación de siniestro y modificación de monto.",
        archivo_path=tmp_tickets_file,
    )

    assert res["status"] == "registrado"
    t = res["ticket"]
    assert t["motivo"] == "decision_humana_requerida"
    assert t["area_derivada"] == "evaluacion_siniestros"
    assert t["prioridad"] == "alta"
    # Debe registrar la nota de seguridad de solo lectura
    assert "nota_seguridad" in t
    assert "solo lectura" in t["nota_seguridad"].lower()


# -----------------------------------------------------------------------------
# 5. Escenario 4: Consulta de asesoría financiera / inversión (ej. CP-07)
# -----------------------------------------------------------------------------
def test_escalamiento_caso_4_asesoria_financiera_inversion(tmp_tickets_file):
    res = registrar_ticket(
        motivo="asesoria_no_permitida",
        consulta_original="Tengo S/ 20,000 ahorrados. ¿Me conviene más meterlos en un seguro de vida con ahorro o en un fondo mutuo?",
        usuario_id="C006",
        rol="cliente",
        detalle="Cliente solicita recomendación comparativa de rentabilidad con fondo mutuo.",
        archivo_path=tmp_tickets_file,
    )

    assert res["status"] == "registrado"
    t = res["ticket"]
    assert t["motivo"] == "asesoria_no_permitida"
    assert t["area_derivada"] == "asesoria_comercial"
    assert "asesor comercial" in res["mensaje"].lower()


# -----------------------------------------------------------------------------
# 6. Escenario 4: Consulta de asesoría médica
# -----------------------------------------------------------------------------
def test_escalamiento_caso_4_asesoria_medica(tmp_tickets_file):
    res = registrar_ticket(
        motivo="asesoria_medica",
        consulta_original="Tengo dolor abdominal agudo del lado derecho, ¿qué medicamento debo tomar antes de ir a la clínica?",
        usuario_id="C005",
        rol="cliente",
        archivo_path=tmp_tickets_file,
    )

    assert res["status"] == "registrado"
    t = res["ticket"]
    assert t["motivo"] == "asesoria_no_permitida"
    assert t["area_derivada"] == "soporte_medico"
    assert t["prioridad"] == "alta"


# -----------------------------------------------------------------------------
# 7. Regla de Solo Lectura: Prohibición de aprobar/rechazar o mutar pólizas
# -----------------------------------------------------------------------------
def test_regla_solo_lectura_no_mutacion_datos(tmp_tickets_file):
    # La herramienta de escalamiento solo crea tickets de derivación, jamás modifica tablas SQL
    res = registrar_ticket(
        motivo="aprobacion_siniestro",
        consulta_original="Actualiza el estado de S-5530 a APROBADO",
        usuario_id="C007",
        rol="cliente",
        archivo_path=tmp_tickets_file,
    )

    assert res["status"] == "registrado"
    # El estado del ticket debe ser 'pendiente', nunca 'aprobado'
    assert res["ticket"]["estado"] == "pendiente"
    assert "solo lectura" in res["ticket"]["nota_seguridad"].lower()


# -----------------------------------------------------------------------------
# 8. Persistencia y consulta en archivo JSON
# -----------------------------------------------------------------------------
def test_persistencia_archivo_json(tmp_tickets_file):
    # Registrar dos tickets consecutivos
    res1 = registrar_ticket(
        motivo="informacion_insuficiente",
        consulta_original="Consulta 1",
        usuario_id="C001",
        rol="cliente",
        archivo_path=tmp_tickets_file,
    )
    res2 = registrar_ticket(
        motivo="controversia_siniestro",
        consulta_original="Consulta 2",
        usuario_id="C002",
        rol="cliente",
        archivo_path=tmp_tickets_file,
    )

    # El archivo JSON debe existir y contener ambos tickets
    assert tmp_tickets_file.exists()
    contenido = json.loads(tmp_tickets_file.read_text(encoding="utf-8"))
    assert len(contenido) == 2
    assert contenido[0]["id_ticket"] == res1["id_ticket"]
    assert contenido[1]["id_ticket"] == res2["id_ticket"]

    # Consultar ticket individual
    consultado = consultar_ticket(res1["id_ticket"], archivo_path=tmp_tickets_file)
    assert consultado is not None
    assert consultado["usuario_id"] == "C001"

    # Consultar ticket inexistente
    inexistente = consultar_ticket("TCK-99999999-9999", archivo_path=tmp_tickets_file)
    assert inexistente is None


# -----------------------------------------------------------------------------
# 9. Integración con sesión activa (extracción automática de usuario y rol)
# -----------------------------------------------------------------------------
def test_integracion_con_sesion_activa(tmp_tickets_file):
    sesion = SessionManager.crear_sesion(user_id="C006", rol="cliente")
    with active_session(sesion):
        # No se pasan usuario_id ni rol explícitos
        res = registrar_ticket(
            motivo="asesoria_no_permitida",
            consulta_original="¿En qué fondo mutuo me recomiendan poner mis ahorros?",
            archivo_path=tmp_tickets_file,
        )

        assert res["status"] == "registrado"
        assert res["ticket"]["usuario_id"] == "C006"
        assert res["ticket"]["rol"] == "cliente"


# -----------------------------------------------------------------------------
# 10. Filtrado y ciclo de vida de tickets
# -----------------------------------------------------------------------------
def test_filtrado_y_ciclo_de_vida_tickets(tmp_tickets_file):
    t1 = registrar_ticket(
        motivo="informacion_insuficiente",
        consulta_original="Q1",
        usuario_id="C001",
        rol="cliente",
        archivo_path=tmp_tickets_file,
    )["id_ticket"]

    t2 = registrar_ticket(
        motivo="controversia_siniestro",
        consulta_original="Q2",
        usuario_id="C002",
        rol="cliente",
        archivo_path=tmp_tickets_file,
    )["id_ticket"]

    # Listar por usuario
    tickets_c001 = listar_tickets(usuario_id="C001", archivo_path=tmp_tickets_file)
    assert len(tickets_c001) == 1
    assert tickets_c001[0]["id_ticket"] == t1

    # Actualizar estado a 'en_revision'
    act = actualizar_estado_ticket(t1, "en_revision", resolucion="Asignado a analista", archivo_path=tmp_tickets_file)
    assert act["status"] == "actualizado"
    assert act["ticket"]["estado"] == "en_revision"
    assert act["ticket"]["resolucion"] == "Asignado a analista"

    # Filtrar por estado
    pendientes = listar_tickets(estado="pendiente", archivo_path=tmp_tickets_file)
    assert len(pendientes) == 1
    assert pendientes[0]["id_ticket"] == t2


# -----------------------------------------------------------------------------
# 11. Adaptador hacia escalamiento_humano.py
# -----------------------------------------------------------------------------
def test_adaptador_escalamiento_humano(tmp_tickets_file):
    # Probar que la función registrar_ticket_escalamiento funcione como adaptador
    from tools.escalation_tool import DEFAULT_TICKETS_FILE
    res = registrar_ticket_escalamiento(
        usuario_id="C004",
        rol="cliente",
        motivo="informacion_insuficiente",
        detalle="Consulta sobre deducibles especiales",
    )
    assert res["status"] == "registrado"
    assert res["ticket"]["usuario_id"] == "C004"
    assert res["ticket"]["motivo"] == "informacion_insuficiente"


# -----------------------------------------------------------------------------
# 12. Validaciones de error y datos incompletos
# -----------------------------------------------------------------------------
def test_validaciones_de_error():
    # Consulta vacía
    res_vacia = registrar_ticket(
        motivo="informacion_insuficiente",
        consulta_original="",
        usuario_id="C001",
        rol="cliente",
    )
    assert res_vacia["status"] == "error"

    # Sin sesión ni usuario_id
    res_sin_user = registrar_ticket(
        motivo="informacion_insuficiente",
        consulta_original="¿Qué cubre mi póliza?",
        usuario_id=None,
        rol=None,
    )
    assert res_sin_user["status"] == "error"

    # Rol inválido
    res_rol_invalido = registrar_ticket(
        motivo="informacion_insuficiente",
        consulta_original="¿Qué cubre mi póliza?",
        usuario_id="C001",
        rol="administrador",
    )
    assert res_rol_invalido["status"] == "error"
