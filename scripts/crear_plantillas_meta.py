"""Crea o consulta en Meta las plantillas de notificaciones del lote 1.

Lo ejecuta UNA PERSONA mediante scripts/crear_plantillas_meta.sh. El token llega por la
variable META_ACCESS_TOKEN del proceso y nunca se imprime. Por defecto solo muestra lo que
enviaria (--dry-run); --enviar crea las plantillas; --estado consulta su aprobacion.
Los textos deben coincidir con blueprints/lockus-platform/notificaciones-wialon.md.
"""

import argparse
import os
import sys
from typing import Any

import httpx2

GRAPH_VERSION = os.environ.get("META_GRAPH_VERSION", "v26.0")
LANGUAGE = "es"

TEMPLATES: list[dict[str, Any]] = [
    {
        "name": "alerta_exceso_velocidad",
        "text": (
            "Alerta de velocidad: la unidad {{1}} circulaba a {{2}} km/h el {{3}}. "
            "Si necesitas apoyo, responde a este mensaje."
        ),
        "examples": ["Camioneta 12", "95", "25/11/2026 13:40"],
    },
    {
        "name": "aviso_entrada_geocerca",
        "text": (
            "Aviso de geocerca: la unidad {{1}} entró a una zona vigilada el {{2}}. "
            "Responde a este mensaje si necesitas más información."
        ),
        "examples": ["Camioneta 12", "25/11/2026 13:40"],
    },
    {
        "name": "aviso_salida_geocerca",
        "text": (
            "Aviso de geocerca: la unidad {{1}} salió de una zona vigilada el {{2}}. "
            "Responde a este mensaje si necesitas más información."
        ),
        "examples": ["Camioneta 12", "25/11/2026 13:40"],
    },
    {
        "name": "alerta_alarma_unidad",
        "text": (
            "Alarma registrada en la unidad {{1}} el {{2}}. "
            "Te recomendamos contactar al conductor o a nuestro equipo de monitoreo."
        ),
        "examples": ["Camioneta 12", "25/11/2026 13:40"],
    },
    # v2 con geocerca (D16, piloto Trasline).
    {
        "name": "aviso_entrada_geocerca_v2",
        "text": (
            "Aviso de geocerca: la unidad {{1}} llegó a la zona {{2}} el {{3}}. "
            "Responde a este mensaje si necesitas más información."
        ),
        "examples": ["Camioneta 12", "LIBERTY", "25/11/2026 13:40"],
    },
    {
        "name": "aviso_salida_geocerca_v2",
        "text": (
            "Aviso de geocerca: la unidad {{1}} salió de la zona {{2}} el {{3}}. "
            "Responde a este mensaje si necesitas más información."
        ),
        "examples": ["Camioneta 12", "LIBERTY", "25/11/2026 13:40"],
    },
]


def payload(template: dict[str, Any]) -> dict[str, Any]:
    return {
        "name": template["name"],
        "language": LANGUAGE,
        "category": "UTILITY",
        "components": [
            {
                "type": "BODY",
                "text": template["text"],
                "example": {"body_text": [template["examples"]]},
            }
        ],
    }


def describe_error(response: httpx2.Response) -> str:
    try:
        error = response.json().get("error", {})
    except ValueError:
        return f"HTTP {response.status_code}"
    return f"HTTP {response.status_code} codigo {error.get('code')}: {error.get('message')}"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--enviar", action="store_true", help="crear las plantillas en Meta")
    mode.add_argument("--estado", action="store_true", help="consultar el estado de aprobacion")
    parser.add_argument(
        "--solo",
        action="append",
        choices=[template["name"] for template in TEMPLATES],
        help="limitar a esta plantilla (se puede repetir)",
    )
    args = parser.parse_args()
    selected = [t for t in TEMPLATES if not args.solo or t["name"] in args.solo]

    if not args.enviar and not args.estado:
        for template in selected:
            print(f"[prueba] {template['name']} ({LANGUAGE}, UTILITY): {template['text']}")
        print("Nada se envio. Use --enviar para crearlas o --estado para consultarlas.")
        return 0

    token = os.environ.get("META_ACCESS_TOKEN", "")
    waba_id = os.environ.get("META_WABA_ID", "").strip()
    if not token or not waba_id.isdigit():
        print("Falta META_ACCESS_TOKEN o META_WABA_ID (solo digitos).", file=sys.stderr)
        return 2
    url = f"https://graph.facebook.com/{GRAPH_VERSION}/{waba_id}/message_templates"
    headers = {"Authorization": f"Bearer {token}"}
    failed = False
    with httpx2.Client(trust_env=False, timeout=20) as client:
        for template in selected:
            name = template["name"]
            if args.enviar:
                response = client.post(url, headers=headers, json=payload(template))
                if response.is_error:
                    failed = True
                    print(f"{name}: ERROR {describe_error(response)}")
                    continue
                data = response.json()
                print(f"{name}: creada, id {data.get('id')}, estado {data.get('status')}")
            else:
                response = client.get(
                    url, headers=headers, params={"name": name, "fields": "name,status,category"}
                )
                if response.is_error:
                    failed = True
                    print(f"{name}: ERROR {describe_error(response)}")
                    continue
                rows = response.json().get("data", [])
                if not rows:
                    print(f"{name}: no existe en Meta")
                for row in rows:
                    print(f"{name}: estado {row.get('status')}, categoria {row.get('category')}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
