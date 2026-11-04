"""Convierte docs/base_conocimiento/faq_wialon.jsonl en content/ayuda/*.md.

- Solo preguntas informativas (intent == "faq"); las entradas `live_*` describen herramientas
  en vivo
  y las atiende el agente con sus herramientas, no un articulo estatico.
- Las entradas que prometen acciones que el agente aun no puede cumplir se guardan SIN publicar
  (activo: false) hasta que se definan esos procesos.
Uso: uv run python scripts/convertir_faq_ayuda.py
"""

import json
import re
import unicodedata
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ORIGEN = RAIZ / "docs" / "base_conocimiento" / "faq_wialon.jsonl"
DESTINO = RAIZ / "content" / "ayuda"
# Prometen registrar solicitudes o escalar casos: no existe todavia ese flujo en Lockus.
SIN_PUBLICAR = {
    "WIA-058": "activar WhatsApp para otra subcuenta (flujo de aprobacion pendiente)",
    "WIA-059": "desactivar alertas (sin herramienta para cambiarlas)",
    "WIA-061": "suspension de servicio (sin flujo de solicitudes)",
    "WIA-065": "robo de vehiculo (canal de emergencia pendiente)",
    "WIA-066": "accidente (canal de emergencia pendiente)",
}


def _slug(texto: str) -> str:
    base = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", base.lower()).strip("-")[:60]


def main() -> None:
    lineas = ORIGEN.read_text(encoding="utf-8").splitlines()
    filas = [json.loads(linea) for linea in lineas if linea.strip()]
    escritos = sin_publicar = omitidos = 0
    for fila in filas:
        if fila["intent"] != "faq" and fila["id"] not in SIN_PUBLICAR:
            omitidos += 1
            continue
        activo = fila["id"] not in SIN_PUBLICAR
        cuerpo = fila["answer"].strip()
        if fila["aliases"]:
            cuerpo += "\n\nTambien se pregunta: " + "; ".join(fila["aliases"]) + "."
        contenido = (
            "---\n"
            f"titulo: {json.dumps(fila['question'].strip(), ensure_ascii=False)}\n"
            f"fuente: {json.dumps(fila['source_url'], ensure_ascii=False)}\n"
            "audiencia: ambos\n"
            f"activo: {'true' if activo else 'false'}\n"
            "---\n\n"
            f"{cuerpo}\n"
        )
        ruta = DESTINO / f"{fila['id'].lower()}-{_slug(fila['question'])}.md"
        ruta.write_text(contenido, encoding="utf-8", newline="\n")
        escritos += 1
        sin_publicar += 0 if activo else 1
    print(
        f"Articulos escritos: {escritos} (publicables: {escritos - sin_publicar}, "
        f"sin publicar: {sin_publicar}); omitidos: {omitidos}"
    )


if __name__ == "__main__":
    main()
