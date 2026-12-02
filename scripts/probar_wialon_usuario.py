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

from lockus.integrations.wialon.client import HttpWialonClient

PAGE = 100


def listar(client: HttpWialonClient, item_type: str) -> list[dict[str, object]]:
    items: list[dict[str, object]] = []
    start = 0
    while True:
        response = client.request(
            "core/search_items",
            {
                "spec": {
                    "itemsType": item_type,
                    "propName": "sys_name",
                    "propValueMask": "*",
                    "sortType": "sys_name",
                },
                "force": 1,
                "flags": 1,
                "from": start,
                "to": start + PAGE - 1,
            },
        )
        page = response.get("items", [])
        if not isinstance(page, list):
            raise ValueError("Respuesta de Wialon sin lista de items")
        items.extend(item for item in page if isinstance(item, dict))
        start += len(page)
        total = response.get("totalItemsCount")
        if not page or (isinstance(total, int) and start >= total) or len(page) < PAGE:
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
    cuentas = {str(r["account_id"]) for r in recursos if r.get("account_id") is not None}
    print(f"Recursos visibles: {len(recursos)}")
    print(f"Cuentas distintas (account_id): {len(cuentas)}")
    print(f"Unidades visibles: {len(unidades)}")
    if recursos and "account_id" not in recursos[0]:
        print("AVISO: los recursos no traen account_id con flags=1; la deteccion de cuentas")
        print("       de Lockus no funcionaria con este usuario. Claves:", sorted(recursos[0]))
    for recurso in recursos[:20]:
        print(f"  recurso: {recurso.get('nm')} (cuenta {recurso.get('account_id')})")
    if len(recursos) > 20:
        print(f"  ... y {len(recursos) - 20} mas")
    if unidades:
        print("Claves de una unidad:", sorted(unidades[0]))
    client.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
