"""
Módulo Principal: Punto de entrada para la ejecución del agente de Seguros Horizonte S.A.
Permite ejecutar consultas individuales o procesar los 12 casos de prueba de forma automatizada.
"""

import argparse
import json
from pathlib import Path
import sys

from agent import SegurosAgent, get_agent, procesar_consulta
from config.model_config import get_fecha_referencia, get_model_name


def ejecutar_evaluacion_12_casos(agente: SegurosAgent) -> None:
    """Ejecuta los 12 casos de prueba oficiales y guarda los resultados en un archivo."""
    ruta_casos = Path("casos_prueba") / "casos_prueba.json"
    if not ruta_casos.exists():
        print(f"Error: No se encontró el archivo de casos de prueba en {ruta_casos}")
        sys.exit(1)

    datos = json.loads(ruta_casos.read_text(encoding="utf-8"))
    casos = datos.get("casos", [])

    print("=" * 75)
    print("EJECUCIÓN DE LOS 12 CASOS DE PRUEBA OFICIALES - SEGUROS HORIZONTE S.A.")
    print(f"Modelo configurado : {agente.model_name}")
    print(f"Fecha de referencia: {agente.fecha_referencia}")
    print("=" * 75)

    resultados_evaluacion = []

    for c in casos:
        cid = c["id"]
        rol = c["rol"]
        uid = c["usuario_id"]
        msg = c["mensaje"]

        print(f"\n--- [{cid}] {uid} ({rol.upper()}) ---")
        print(f"Consulta: {msg}")

        res = agente.procesar_consulta(msg, {"user_id": uid, "rol": rol})

        print(f"Estado      : {res['status']}")
        print(f"Herramientas: {', '.join(res['herramientas_usadas'])}")
        print(f"Fuentes     : {', '.join(res['fuentes_citadas']) if res['fuentes_citadas'] else 'Ninguna'}")
        if res.get("ticket_escalamiento"):
            print(f"Escalamiento: Ticket {res['ticket_escalamiento']['id_ticket']} ({res['ticket_escalamiento']['area_derivada']})")
        print(f"Respuesta   :\n{res['respuesta']}")

        resultados_evaluacion.append({
            "id": cid,
            "usuario_id": uid,
            "rol": rol,
            "mensaje": msg,
            "status": res["status"],
            "herramientas_usadas": res["herramientas_usadas"],
            "fuentes_citadas": res["fuentes_citadas"],
            "ticket_escalamiento": res.get("ticket_escalamiento"),
            "respuesta": res["respuesta"],
        })

    # Guardar en resultados/respuestas_12_casos.json
    ruta_salida = Path("resultados") / "respuestas_12_casos.json"
    ruta_salida.parent.mkdir(parents=True, exist_ok=True)
    ruta_salida.write_text(
        json.dumps(resultados_evaluacion, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    print("\n" + "=" * 75)
    print(f"Resultados de los 12 casos guardados exitosamente en: {ruta_salida}")
    print("=" * 75)


def main():
    """Punto de entrada principal para la ejecución del agente."""
    parser = argparse.ArgumentParser(description="Agente de IA para Seguros Horizonte S.A.")
    parser.add_argument("--evaluar", action="store_true", help="Ejecuta los 12 casos de prueba automatizados.")
    parser.add_argument("--mensaje", type=str, help="Mensaje o consulta directa para el agente.")
    parser.add_argument("--usuario_id", type=str, default="C001", help="ID del usuario autenticado.")
    parser.add_argument("--rol", type=str, default="cliente", choices=["cliente", "asesor"], help="Rol del usuario.")

    args = parser.parse_args()
    agente = get_agent()

    if args.evaluar:
        from tests.run_cases import run_official_cases
        run_official_cases()
    elif args.mensaje:
        print(f"=== Consulta Individual: {args.usuario_id} ({args.rol}) ===")
        res = agente.procesar_consulta(args.mensaje, {"user_id": args.usuario_id, "rol": args.rol})
        print(f"Estado      : {res['status']}")
        print(f"Herramientas: {', '.join(res['herramientas_usadas'])}")
        print(f"Fuentes     : {', '.join(res['fuentes_citadas'])}")
        print(f"Respuesta   :\n{res['respuesta']}")
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
