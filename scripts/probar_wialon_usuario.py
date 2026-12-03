"""Prueba de solo lectura: que ve en Wialon el usuario dueno de un token.

Uso (el token se pasa por una variable de entorno, nunca como argumento):

    PRUEBA_TOKEN=<token> uv run python scripts/probar_wialon_usuario.py --var PRUEBA_TOKEN

Sin `--var` usa WIALON_TOKEN_MAIN (el token de LOCKUS). `WIALON_BASE_URL` tambien
sale del entorno. No imprime el token ni valores de campos: solo conteos, nombres
de cuentas y recursos, y los nombres de las claves que Wialon devuelve.
Usa el mismo cliente de solo lectura que la plataforma (lista blanca de servicios).
"""

import argparse
import os
import sys

from lockus.integrations.wialon.client import HttpWialonClient, search_pages


def listar(client: HttpWialonClient, item_type: str) -> list[dict[str, object]]:
    items: list[dict[str, object]] = []
    for response in search_pages(client, item_type, 0x5 if item_type == "avl_resource" else 1):
        page = response.get("items")
        if isinstance(page, list):
            items.extend(item for item in page if isinstance(item, dict))
    return items


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--var", default="WIALON_TOKEN_MAIN", help="variable con el token")
    args = parser.parse_args()
    base_url = os.environ.get("WIALON_BASE_URL", "")
    if not base_url or not os.environ.get(args.var):
        print(f"Falta WIALON_BASE_URL o la variable {args.var} en el entorno.")
        return 2
    client = HttpWialonClient(base_url, args.var)
    try:
        client.login()
    except Exception as error:  # noqa: BLE001 - se informa el tipo, nunca el contenido
        print(f"Login rechazado ({type(error).__name__}). Revisa el token y la URL.")
        return 1
    print("Login: OK")
    recursos = listar(client, "avl_resource")
    unidades = listar(client, "avl_unit")
    cuentas = {str(r["bact"]) for r in recursos if r.get("bact") is not None}
    print(f"Recursos visibles: {len(recursos)}")
    print(f"Cuentas distintas (bact): {len(cuentas)}")
    print(f"Unidades visibles: {len(unidades)}")
    if recursos and "bact" not in recursos[0]:
        print("AVISO: los recursos no traen bact con flags=0x5; la deteccion de cuentas")
        print("       de Lockus no funcionaria con este usuario. Claves:", sorted(recursos[0]))
    for recurso in recursos[:20]:
        print(f"  recurso: {recurso.get('nm')} (cuenta {recurso.get('bact')})")
    if len(recursos) > 20:
        print(f"  ... y {len(recursos) - 20} mas")
    if unidades:
        print("Claves de una unidad:", sorted(unidades[0]))
    client.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
