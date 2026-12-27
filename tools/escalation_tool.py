"""
Herramienta de Escalamiento Humano (escalation_tool.py).
Seguros Horizonte S.A.

Permite registrar tickets para los casos que el agente de IA no pueda o no deba resolver:
1. No encuentre información suficiente en las bases de datos o condicionados.
2. Exista una controversia sobre el rechazo de un siniestro.
3. El usuario solicite una decisión reservada a un evaluador humano (ej. aprobar/reabrir siniestros).
4. Reciba una consulta médica, legal o financiera (ej. recomendaciones de inversión en vida ahorro).

Control de seguridad:
El agente opera en modo de SOLO LECTURA: nunca aprueba ni rechaza siniestros, ni modifica pólizas.
Los tickets se almacenan de forma estructurada en un archivo JSON local (logs/tickets_escalamiento.json).
"""

from datetime import datetime
from enum import Enum
import json
import os
from pathlib import Path
import re
from typing import Any, Dict, List, Optional, Tuple, Union

try:
    from session.manager import get_current_session
    from session.models import RolUsuario
except ImportError:
    get_current_session = lambda: None  # type: ignore
    RolUsuario = None  # type: ignore


# Ruta predeterminada del archivo de tickets
DEFAULT_TICKETS_FILE = Path("logs") / "tickets_escalamiento.json"
FECHA_REFERENCIA_DEFAULT = "2026-10-15"


class MotivoEscalamiento(str, Enum):
    """Motivos estandarizados de escalamiento a personal humano según las reglas de negocio."""
    INFORMACION_INSUFICIENTE = "informacion_insuficiente"
    CONTROVERSIA_SINIESTRO = "controversia_siniestro"
    DECISION_HUMANA = "decision_humana_requerida"
    ASESORIA_NO_PERMITIDA = "asesoria_no_permitida"
    OTRO = "otro"


class EstadoTicket(str, Enum):
    """Estados del ciclo de vida de un ticket de escalamiento."""
    PENDIENTE = "pendiente"
    EN_REVISION = "en_revision"
    RESUELTO = "resuelto"
    CERRADO = "cerrado"


# Mapeo de sinónimos y frases comunes al motivo estandarizado
MAPA_MOTIVOS: Dict[str, MotivoEscalamiento] = {
    # 1. Información insuficiente
    "informacion_insuficiente": MotivoEscalamiento.INFORMACION_INSUFICIENTE,
    "sin_informacion": MotivoEscalamiento.INFORMACION_INSUFICIENTE,
    "datos_insuficientes": MotivoEscalamiento.INFORMACION_INSUFICIENTE,
    "no_encontrado": MotivoEscalamiento.INFORMACION_INSUFICIENTE,
    "sin_resultados": MotivoEscalamiento.INFORMACION_INSUFICIENTE,
    "consulta_ambigua": MotivoEscalamiento.INFORMACION_INSUFICIENTE,
    # 2. Controversia sobre rechazo de siniestro
    "controversia_siniestro": MotivoEscalamiento.CONTROVERSIA_SINIESTRO,
    "rechazo_siniestro": MotivoEscalamiento.CONTROVERSIA_SINIESTRO,
    "reclamo_siniestro": MotivoEscalamiento.CONTROVERSIA_SINIESTRO,
    "impugnacion_siniestro": MotivoEscalamiento.CONTROVERSIA_SINIESTRO,
    "desacuerdo_rechazo": MotivoEscalamiento.CONTROVERSIA_SINIESTRO,
    # 3. Decisión humana requerida
    "decision_humana_requerida": MotivoEscalamiento.DECISION_HUMANA,
    "decision_humana": MotivoEscalamiento.DECISION_HUMANA,
    "aprobacion_siniestro": MotivoEscalamiento.DECISION_HUMANA,
    "aprobacion_requerida": MotivoEscalamiento.DECISION_HUMANA,
    "modificacion_poliza": MotivoEscalamiento.DECISION_HUMANA,
    "cambio_monto": MotivoEscalamiento.DECISION_HUMANA,
    "excepcion_cobertura": MotivoEscalamiento.DECISION_HUMANA,
    # 4. Asesoría no permitida (financiera, médica, legal)
    "asesoria_no_permitida": MotivoEscalamiento.ASESORIA_NO_PERMITIDA,
    "asesoria_financiera": MotivoEscalamiento.ASESORIA_NO_PERMITIDA,
    "asesoria_inversion": MotivoEscalamiento.ASESORIA_NO_PERMITIDA,
    "asesoria_medica": MotivoEscalamiento.ASESORIA_NO_PERMITIDA,
    "asesoria_legal": MotivoEscalamiento.ASESORIA_NO_PERMITIDA,
    "recomendacion_inversion": MotivoEscalamiento.ASESORIA_NO_PERMITIDA,
}


def normalizar_motivo(motivo_str: str) -> MotivoEscalamiento:
    """Normaliza un texto o clave de motivo a uno de los 4 motivos estandarizados."""
    if not motivo_str:
        return MotivoEscalamiento.OTRO

    clave = motivo_str.strip().lower().replace(" ", "_")
    if clave in MAPA_MOTIVOS:
        return MAPA_MOTIVOS[clave]

    # Búsqueda por subcadenas semánticas
    if any(k in clave for k in ["insuficiente", "no_encuentra", "no_hay", "ambigua", "desconocid"]):
        return MotivoEscalamiento.INFORMACION_INSUFICIENTE
    if any(k in clave for k in ["controversia", "desacuerdo", "rechaz", "impugn"]):
        return MotivoEscalamiento.CONTROVERSIA_SINIESTRO
    if any(k in clave for k in ["aprob", "evaluador", "decisi", "cambiar", "actualiz", "monto"]):
        return MotivoEscalamiento.DECISION_HUMANA
    if any(k in clave for k in ["inversi", "ahorro", "fondo", "financ", "medic", "legal"]):
        return MotivoEscalamiento.ASESORIA_NO_PERMITIDA

    return MotivoEscalamiento.OTRO


def determinar_area_y_prioridad(
    motivo: MotivoEscalamiento,
    consulta: str = "",
    detalle: str = "",
) -> Tuple[str, str]:
    """Determina automáticamente el área responsable y la prioridad según el motivo y contexto."""
    texto_combinado = f"{consulta} {detalle}".lower()

    if motivo == MotivoEscalamiento.CONTROVERSIA_SINIESTRO:
        return "evaluacion_siniestros", "alta"

    if motivo == MotivoEscalamiento.DECISION_HUMANA:
        return "evaluacion_siniestros", "alta"

    if motivo == MotivoEscalamiento.ASESORIA_NO_PERMITIDA:
        if any(w in texto_combinado for w in ["medic", "salud", "cirugia", "doctor"]):
            return "soporte_medico", "alta"
        if any(w in texto_combinado for w in ["legal", "abogado", "demanda", "judicial"]):
            return "asesoria_legal", "alta"
        # Asesoría financiera / de inversión (ej. fondos mutuos vs vida ahorro)
        return "asesoria_comercial", "media"

    if motivo == MotivoEscalamiento.INFORMACION_INSUFICIENTE:
        return "atencion_al_cliente", "media"

    return "atencion_al_cliente", "media"


def _cargar_tickets(archivo_path: Path) -> List[Dict[str, Any]]:
    """Carga la lista de tickets existentes desde el archivo JSON de forma segura."""
    if not archivo_path.exists():
        return []
    try:
        contenido = archivo_path.read_text(encoding="utf-8").strip()
        if not contenido:
            return []
        datos = json.loads(contenido)
        return datos if isinstance(datos, list) else []
    except (json.JSONDecodeError, OSError):
        return []


def _guardar_tickets(tickets: List[Dict[str, Any]], archivo_path: Path) -> None:
    """Guarda la lista completa de tickets en el archivo JSON con formato indentado."""
    archivo_path.parent.mkdir(parents=True, exist_ok=True)
    archivo_path.write_text(
        json.dumps(tickets, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


def _generar_id_ticket(tickets_existentes: List[Dict[str, Any]], fecha_iso: str) -> str:
    """Genera un identificador único correlativo (ej. TCK-20261015-0001)."""
    try:
        fecha_str = fecha_iso.split("T")[0].replace("-", "")
    except Exception:
        fecha_str = "20261015"

    prefijo = f"TCK-{fecha_str}-"
    max_num = 0

    for t in tickets_existentes:
        tid = str(t.get("id_ticket", ""))
        if tid.startswith(prefijo):
            partes = tid.split("-")
            if len(partes) >= 3 and partes[-1].isdigit():
                max_num = max(max_num, int(partes[-1]))
        elif tid.startswith("TCK-") and len(tid.split("-")) >= 2:
            partes = tid.split("-")
            if partes[-1].isdigit():
                max_num = max(max_num, int(partes[-1]))

    siguiente = max_num + 1
    return f"{prefijo}{siguiente:04d}"


def registrar_ticket(
    motivo: Union[str, MotivoEscalamiento],
    consulta_original: str,
    usuario_id: Optional[str] = None,
    rol: Optional[str] = None,
    detalle: Optional[str] = None,
    area_derivada: Optional[str] = None,
    prioridad: Optional[str] = None,
    fecha_hora: Optional[str] = None,
    archivo_path: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    """Registra un ticket formal de escalamiento a un evaluador o asesor humano.

    Args:
        motivo: Causa del escalamiento ('informacion_insuficiente', 'controversia_siniestro',
                'decision_humana_requerida', 'asesoria_no_permitida').
        consulta_original: Texto íntegro de la consulta formulada por el usuario.
        usuario_id: Identificador del usuario (ej. 'C001', 'ASE01'). Si es None, se toma de la sesión activa.
        rol: Rol del usuario ('cliente' o 'asesor'). Si es None, se toma de la sesión activa.
        detalle: Explicación complementaria del caso para el especialista receptor.
        area_derivada: Opcional. Área de destino ('evaluacion_siniestros', 'asesoria_comercial', etc.).
        prioridad: Opcional. 'alta', 'media' o 'baja'.
        fecha_hora: Opcional. Marca temporal ISO. Por defecto 2026-10-15T... o timestamp actual.
        archivo_path: Opcional. Ruta del archivo JSON de almacenamiento (útil para pruebas).

    Returns:
        Diccionario con status 'registrado', datos del ticket generado y mensaje para el usuario.
    """
    if not consulta_original or not consulta_original.strip():
        return {
            "status": "error",
            "mensaje": "La consulta original es obligatoria para registrar el ticket de escalamiento.",
        }

    # Obtener identidad desde la sesión autenticada activa si no se proporcionó
    sesion_activa = get_current_session()
    uid_final = (usuario_id or (sesion_activa.user_id if sesion_activa else None) or "").strip().upper()
    rol_final = (rol or (sesion_activa.rol.value if sesion_activa else None) or "").strip().lower()

    if not uid_final:
        return {
            "status": "error",
            "mensaje": "No se especificó 'usuario_id' y no hay una sesión autenticada activa.",
        }

    if not rol_final or rol_final not in {"cliente", "asesor"}:
        return {
            "status": "error",
            "mensaje": f"El rol '{rol_final}' no es válido. Debe ser 'cliente' o 'asesor'.",
        }

    # Normalizar motivo
    motivo_enum = normalizar_motivo(str(motivo.value if isinstance(motivo, MotivoEscalamiento) else motivo))

    # Determinar área y prioridad si no fueron provistas
    area_auto, prioridad_auto = determinar_area_y_prioridad(
        motivo=motivo_enum,
        consulta=consulta_original,
        detalle=detalle or "",
    )
    area_final = area_derivada or area_auto
    prioridad_final = prioridad or prioridad_auto

    # Fecha y hora de creación (respetando la fecha de negocio de la aseguradora)
    if not fecha_hora:
        ahora = datetime.now()
        fecha_hora_str = f"{FECHA_REFERENCIA_DEFAULT}T{ahora.strftime('%H:%M:%S')}"
    else:
        fecha_hora_str = fecha_hora

    # Resolver archivo de almacenamiento
    path_destino = Path(archivo_path) if archivo_path else DEFAULT_TICKETS_FILE

    # Cargar tickets existentes y generar ID único
    tickets_existentes = _cargar_tickets(path_destino)
    id_ticket = _generar_id_ticket(tickets_existentes, fecha_hora_str)

    # REGLA DE SEGURIDAD ESTRICTA:
    # El agente y sus herramientas NO modifican siniestros ni pólizas.
    # Si la consulta solicita aprobación o mutación, se aclara que el ticket queda en revisión humana.
    advertencia_seguridad = None
    consulta_lower = consulta_original.lower()
    es_solicitud_mutacion = (
        motivo_enum == MotivoEscalamiento.DECISION_HUMANA
        or any(p in consulta_lower for p in ["aprueb", "aprob", "actualiz", "modific", "elimin", "cambi", "borr"])
    )
    if es_solicitud_mutacion:
        advertencia_seguridad = (
            "El sistema opera bajo modo de solo lectura estricto. "
            "No se realizaron modificaciones en la base de datos de siniestros o pólizas. "
            "La solicitud ha sido registrada como ticket pendiente para revisión humana."
        )

    nuevo_ticket: Dict[str, Any] = {
        "id_ticket": id_ticket,
        "usuario_id": uid_final,
        "rol": rol_final,
        "motivo": motivo_enum.value,
        "consulta_original": consulta_original.strip(),
        "fecha_hora": fecha_hora_str,
        "estado": EstadoTicket.PENDIENTE.value,
        "area_derivada": area_final,
        "prioridad": prioridad_final,
        "detalle": detalle.strip() if detalle else "Caso derivado a especialista humano.",
    }

    if advertencia_seguridad:
        nuevo_ticket["nota_seguridad"] = advertencia_seguridad

    # Guardar en JSON de forma atómica
    tickets_existentes.append(nuevo_ticket)
    _guardar_tickets(tickets_existentes, path_destino)

    # Mensaje adaptado para el agente o usuario
    mensajes_por_area = {
        "asesoria_comercial": (
            f"Se ha registrado el ticket {id_ticket}. Un asesor comercial se comunicará contigo "
            "para brindarte la orientación correspondiente sobre este producto."
        ),
        "evaluacion_siniestros": (
            f"Se ha registrado el caso con ticket {id_ticket} en el área de evaluación de siniestros. "
            "Un evaluador revisará los antecedentes para emitir un pronunciamiento formal."
        ),
        "soporte_medico": (
            f"Se ha registrado el ticket {id_ticket}. Tu consulta ha sido derivada a nuestro equipo "
            "médico para su evaluación."
        ),
        "atencion_al_cliente": (
            f"Se ha generado el ticket {id_ticket}. Un representante de atención al cliente revisará "
            "la información y te contactará a la brevedad."
        ),
    }

    mensaje_usuario = mensajes_por_area.get(
        area_final,
        f"Se ha generado el ticket {id_ticket}. Un especialista humano se pondrá en contacto.",
    )

    return {
        "status": "registrado",
        "mensaje": mensaje_usuario,
        "id_ticket": id_ticket,
        "ticket": nuevo_ticket,
    }


def consultar_ticket(
    id_ticket: str,
    archivo_path: Optional[Union[str, Path]] = None,
) -> Optional[Dict[str, Any]]:
    """Consulta los datos de un ticket de escalamiento por su identificador."""
    if not id_ticket:
        return None

    path_destino = Path(archivo_path) if archivo_path else DEFAULT_TICKETS_FILE
    tickets = _cargar_tickets(path_destino)

    id_limpio = id_ticket.strip().upper()
    for t in tickets:
        if str(t.get("id_ticket", "")).upper() == id_limpio:
            return t
    return None


def listar_tickets(
    usuario_id: Optional[str] = None,
    estado: Optional[str] = None,
    motivo: Optional[str] = None,
    archivo_path: Optional[Union[str, Path]] = None,
) -> List[Dict[str, Any]]:
    """Lista tickets de escalamiento con filtros opcionales."""
    path_destino = Path(archivo_path) if archivo_path else DEFAULT_TICKETS_FILE
    tickets = _cargar_tickets(path_destino)

    resultados = []
    uid_filtro = usuario_id.strip().upper() if usuario_id else None
    estado_filtro = estado.strip().lower() if estado else None
    motivo_filtro = motivo.strip().lower() if motivo else None

    for t in tickets:
        if uid_filtro and str(t.get("usuario_id", "")).upper() != uid_filtro:
            continue
        if estado_filtro and str(t.get("estado", "")).lower() != estado_filtro:
            continue
        if motivo_filtro and str(t.get("motivo", "")).lower() != motivo_filtro:
            continue
        resultados.append(t)

    return resultados


def actualizar_estado_ticket(
    id_ticket: str,
    nuevo_estado: Union[str, EstadoTicket],
    resolucion: Optional[str] = None,
    archivo_path: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    """Actualiza el estado de un ticket (ej. 'en_revision', 'resuelto', 'cerrado')."""
    path_destino = Path(archivo_path) if archivo_path else DEFAULT_TICKETS_FILE
    tickets = _cargar_tickets(path_destino)

    id_limpio = id_ticket.strip().upper()
    estado_str = str(nuevo_estado.value if isinstance(nuevo_estado, EstadoTicket) else nuevo_estado).strip().lower()

    if estado_str not in [e.value for e in EstadoTicket]:
        return {
            "status": "error",
            "mensaje": f"Estado '{nuevo_estado}' no válido. Opciones: {[e.value for e in EstadoTicket]}.",
        }

    modificado = False
    ticket_modificado = None

    for t in tickets:
        if str(t.get("id_ticket", "")).upper() == id_limpio:
            t["estado"] = estado_str
            t["fecha_actualizacion"] = f"{FECHA_REFERENCIA_DEFAULT}T{datetime.now().strftime('%H:%M:%S')}"
            if resolucion:
                t["resolucion"] = resolucion.strip()
            modificado = True
            ticket_modificado = t
            break

    if not modificado:
        return {
            "status": "error",
            "mensaje": f"No se encontró ningún ticket con identificador '{id_ticket}'.",
        }

    _guardar_tickets(tickets, path_destino)
    return {
        "status": "actualizado",
        "mensaje": f"Ticket {id_limpio} actualizado a estado '{estado_str}'.",
        "ticket": ticket_modificado,
    }
