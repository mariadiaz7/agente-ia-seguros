"""
Sistema de Registro de Auditoría y Trazabilidad (audit_logger.py).
Seguros Horizonte S.A.

Registra cada interacción del agente en un archivo local JSONL (logs/interacciones.jsonl).
Cumple con las directrices de seguridad y regulación del sector asegurador:
1. Registra fecha y hora, consulta del usuario, identificador y rol, herramientas utilizadas,
   respuesta generada y resultado de la operación.
2. Registra siempre las interacciones, incluso ante fallos, denegaciones o consultas no resueltas.
3. Sanitización de seguridad: no almacena credenciales (API keys, tokens, contraseñas) ni datos sensibles innecesarios.
"""

from datetime import datetime
import json
import os
from pathlib import Path
import re
import time
from typing import Any, Dict, List, Optional, Union

# Ruta predeterminada del archivo de auditoría JSONL
DEFAULT_AUDIT_LOG = Path("logs") / "interacciones.jsonl"
FECHA_REFERENCIA_DEFAULT = "2026-11-25"

# Patrones para detectar y enmascarar credenciales o secretos
PATRONES_SECRETOS = [
    (re.compile(r"AIza[0-9A-Za-z-_]{20,50}"), "[API_KEY_ENMASCARADA]"),
    (re.compile(r"AQ\.[A-Za-z0-9-_]{20,}"), "[API_KEY_ENMASCARADA]"),
    (re.compile(r"Bearer\s+[A-Za-z0-9\-_\.]+"), "Bearer [TOKEN_ENMASCARADO]"),
    (re.compile(r"(api[_-]?key|password|secret|token)\s*[:=]\s*['\"][^'\"]+['\"]", re.IGNORECASE), r"\1: '[REDACTED]'"),
]


def sanitizar_texto(texto: Optional[str]) -> str:
    """Enmascara credenciales, API keys o tokens sensibles en cadenas de texto."""
    if not texto:
        return ""
    cadena = str(texto)
    for patron, reemplazo in PATRONES_SECRETOS:
        cadena = patron.sub(reemplazo, cadena)
    return cadena


def sanitizar_estructura(dato: Any) -> Any:
    """Sanitiza recursivamente diccionarios, listas y valores primitivos."""
    if isinstance(dato, str):
        return sanitizar_texto(dato)
    elif isinstance(dato, dict):
        limpio = {}
        for k, v in dato.items():
            k_lower = str(k).lower()
            if any(s in k_lower for s in ["api_key", "password", "secret", "token", "credentials"]):
                limpio[k] = "[REDACTED]"
            else:
                limpio[k] = sanitizar_estructura(v)
        return limpio
    elif isinstance(dato, list):
        return [sanitizar_estructura(elem) for elem in dato]
    return dato


class AuditLogger:
    """Gestor de auditoría que persiste eventos de interacción en formato JSONL."""

    def __init__(self, log_path: Optional[Union[str, Path]] = None, fecha_referencia: Optional[str] = None):
        self.log_path = Path(log_path) if log_path else DEFAULT_AUDIT_LOG
        self.fecha_referencia = fecha_referencia or FECHA_REFERENCIA_DEFAULT

    def registrar_interaccion(
        self,
        consulta: str,
        usuario_id: str,
        rol: str,
        herramientas_utilizadas: List[str],
        respuesta_generada: str,
        resultado_operacion: str,
        fuentes_citadas: Optional[List[str]] = None,
        ticket_escalamiento: Optional[Union[str, Dict[str, Any]]] = None,
        tiempo_ejecucion_ms: Optional[float] = None,
        error: Optional[str] = None,
        fecha_hora: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Registra una interacción completa en el archivo JSONL.

        Campos obligatorios del enunciado:
        • Fecha y hora
        • Consulta del usuario
        • Identificador y rol del usuario
        • Herramientas utilizadas
        • Respuesta generada
        • Resultado de la operación

        Returns:
            Dict del registro almacenado.
        """
        # Timestamp respetando la fecha de negocio
        if not fecha_hora:
            ahora = datetime.now().strftime("%H:%M:%S")
            timestamp = f"{self.fecha_referencia}T{ahora}"
        else:
            timestamp = fecha_hora

        # Extraer ID del ticket si se pasó un diccionario completo
        ticket_id = None
        if isinstance(ticket_escalamiento, dict):
            ticket_id = ticket_escalamiento.get("id_ticket")
        elif isinstance(ticket_escalamiento, str):
            ticket_id = ticket_escalamiento

        registro: Dict[str, Any] = {
            "fecha_hora": timestamp,
            "consulta": sanitizar_texto(consulta),
            "usuario_id": sanitizar_texto(usuario_id or "ANONIMO"),
            "rol": sanitizar_texto(rol or "desconocido"),
            "herramientas_utilizadas": [sanitizar_texto(h) for h in (herramientas_utilizadas or [])],
            "respuesta_generada": sanitizar_texto(respuesta_generada),
            "resultado_operacion": sanitizar_texto(resultado_operacion),
            "fuentes_citadas": [sanitizar_texto(f) for f in (fuentes_citadas or [])],
            "ticket_escalamiento": ticket_id,
        }

        if tiempo_ejecucion_ms is not None:
            registro["tiempo_ejecucion_ms"] = round(tiempo_ejecucion_ms, 2)

        if error:
            registro["error"] = sanitizar_texto(error)

        # Sanitización de seguridad global previa a persistencia
        registro_limpio = sanitizar_estructura(registro)

        # Escritura atómica append-only en archivo JSONL
        try:
            self.log_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.log_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(registro_limpio, ensure_ascii=False) + "\n")
        except OSError as e:
            # En caso de fallo de E/S, no colapsar la atención al usuario, reportar stderr
            print(f"[ALERTA AUDITORÍA] No se pudo escribir en log {self.log_path}: {e}")

        return registro_limpio

    def obtener_historial(
        self,
        usuario_id: Optional[str] = None,
        resultado: Optional[str] = None,
        limite: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        """Lee y filtra los registros del archivo JSONL."""
        if not self.log_path.exists():
            return []

        registros = []
        uid_filtro = usuario_id.strip().upper() if usuario_id else None
        res_filtro = resultado.strip().lower() if resultado else None

        try:
            with open(self.log_path, "r", encoding="utf-8") as f:
                for linea in f:
                    linea = linea.strip()
                    if not linea:
                        continue
                    try:
                        r = json.loads(linea)
                        if uid_filtro and str(r.get("usuario_id", "")).upper() != uid_filtro:
                            continue
                        if res_filtro and str(r.get("resultado_operacion", "")).lower() != res_filtro:
                            continue
                        registros.append(r)
                    except json.JSONDecodeError:
                        continue
        except OSError:
            return []

        if limite:
            return registros[-limite:]
        return registros

    def contar_registros(self) -> int:
        """Retorna la cantidad total de líneas/interacciones en el log."""
        if not self.log_path.exists():
            return 0
        cant = 0
        with open(self.log_path, "r", encoding="utf-8") as f:
            for linea in f:
                if linea.strip():
                    cant += 1
        return cant

    def limpiar_logs(self) -> None:
        """Elimina o vacía el archivo de log (útil para pruebas)."""
        if self.log_path.exists():
            self.log_path.unlink()


# Instancia singleton predeterminada
_default_logger: Optional[AuditLogger] = None


def get_audit_logger(
    log_path: Optional[Union[str, Path]] = None,
    fecha_referencia: Optional[str] = None,
) -> AuditLogger:
    """Retorna una instancia inicializada del registrador de auditoría."""
    global _default_logger
    if log_path or fecha_referencia:
        return AuditLogger(log_path=log_path, fecha_referencia=fecha_referencia)
    if _default_logger is None:
        _default_logger = AuditLogger()
    return _default_logger


def registrar_interaccion(
    consulta: str,
    usuario_id: str,
    rol: str,
    herramientas_utilizadas: List[str],
    respuesta_generada: str,
    resultado_operacion: str,
    fuentes_citadas: Optional[List[str]] = None,
    ticket_escalamiento: Optional[Union[str, Dict[str, Any]]] = None,
    tiempo_ejecucion_ms: Optional[float] = None,
    error: Optional[str] = None,
    log_path: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    """Función de conveniencia para registrar una interacción en el log predeterminado."""
    logger = get_audit_logger(log_path)
    return logger.registrar_interaccion(
        consulta=consulta,
        usuario_id=usuario_id,
        rol=rol,
        herramientas_utilizadas=herramientas_utilizadas,
        respuesta_generada=respuesta_generada,
        resultado_operacion=resultado_operacion,
        fuentes_citadas=fuentes_citadas,
        ticket_escalamiento=ticket_escalamiento,
        tiempo_ejecucion_ms=tiempo_ejecucion_ms,
        error=error,
    )
