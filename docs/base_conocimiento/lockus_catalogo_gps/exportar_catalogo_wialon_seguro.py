#!/usr/bin/env python3
"""Exporta los tipos de hardware visibles en una sesión autorizada de Wialon Hosting.
No cambia datos de la cuenta; requiere WIALON_TOKEN en el entorno.
"""
import csv
import json
import os
from pathlib import Path
import sys
import urllib.parse
import urllib.request

API = os.environ.get('WIALON_API_URL', 'https://hst-api.wialon.com').rstrip('/')
TOKEN = os.environ.get('WIALON_TOKEN', '')
OUTPUT = Path(os.environ.get('WIALON_OUTPUT_DIR', '.'))
HOSTS_OFICIALES = {'hst-api.wialon.com', 'hst-api.wialon.eu', 'hst-api.wialon.us', 'hst-api.wialon.org'}
CAMPOS = ['id', 'nombre', 'categoria', 'funciones', 'puerto_tcp', 'puerto_udp', 'uid2', 'guid', 'fuente']


def llamar(servicio, parametros, sid=None):
    payload = {'svc': servicio, 'params': json.dumps(parametros, ensure_ascii=False, separators=(',', ':'))}
    if sid:
        payload['sid'] = sid
    data = urllib.parse.urlencode(payload).encode('utf-8')
    req = urllib.request.Request(f'{API}/wialon/ajax.html', data=data, headers={'User-Agent': 'Lockus-GPS-Catalog-Exporter/1.0'})
    with urllib.request.urlopen(req, timeout=45) as response:
        result = json.load(response)
    if isinstance(result, dict) and 'error' in result:
        raise RuntimeError(f'Wialon devolvió error {result["error"]} en {servicio}')
    return result


def convertir(reg):
    return {
        'id': reg.get('id', ''),
        'nombre': reg.get('name', ''),
        'categoria': reg.get('hw_category', ''),
        'funciones': reg.get('hw_features', ''),
        'puerto_tcp': reg.get('tp', ''),
        'puerto_udp': reg.get('up', ''),
        'uid2': reg.get('uid2', ''),
        'guid': reg.get('guid', ''),
        'fuente': 'Wialon Hosting API core/get_hw_types',
    }


def main():
    if not TOKEN:
        sys.exit('Falta WIALON_TOKEN. Configúralo como variable de entorno, no lo compartas por chat.')
    if not API.startswith('https://'):
        sys.exit('WIALON_API_URL debe utilizar HTTPS.')
    host = urllib.parse.urlsplit(API).hostname or ''
    if host not in HOSTS_OFICIALES or urllib.parse.urlsplit(API).path not in ('', '/'):
        sys.exit('El host de la API no esta en la lista exacta de hosts oficiales de Wialon.')
    sid = None
    try:
        sesion = llamar('token/login', {'token': TOKEN})
        if not isinstance(sesion, dict) or not sesion.get('eid'):
            raise RuntimeError('La autenticación no devolvió un identificador de sesión (eid).')
        sid = sesion['eid']
        datos = llamar('core/get_hw_types', {'includeType': 1, 'includeGuid': 1}, sid)
        if not isinstance(datos, list):
            raise RuntimeError('Respuesta inesperada: se esperaba un arreglo de dispositivos.')
        filas = [convertir(r) for r in datos if isinstance(r, dict) and r.get('name')]
        if not filas:
            raise RuntimeError('La API no devolvió modelos; no se crearon archivos vacíos.')
        filas.sort(key=lambda r: (str(r['nombre']).casefold(), str(r['id'])))
        OUTPUT.mkdir(parents=True, exist_ok=True)
        csvfile = OUTPUT / 'catalogo_wialon_hosting.csv'
        jsonfile = OUTPUT / 'catalogo_wialon_hosting.json'
        with csvfile.open('w', encoding='utf-8-sig', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=CAMPOS)
            writer.writeheader()
            writer.writerows(filas)
        with jsonfile.open('w', encoding='utf-8') as f:
            json.dump(filas, f, ensure_ascii=False, indent=2)
        print(f'Exportados {len(filas)} tipos de hardware de la sesión Wialon.')
        print('CSV:', csvfile.resolve())
        print('JSON:', jsonfile.resolve())
        print('NOTA: esta API no proporciona por sí sola fabricante verificado ni ficha técnica de cada modelo.')
    finally:
        if sid:
            try:
                llamar('core/logout', {}, sid)
            except Exception:
                pass


if __name__ == '__main__':
    main()
