"""Conservative ingestion of user-approved Wialon public URLs or local text files.

Run manually; robots.txt is respected. New content is marked unreviewed.
Network access is required in deployment environment, not guaranteed here.
"""
import argparse
import hashlib
import ipaddress
import json
import socket
import time
from datetime import datetime,timezone
from pathlib import Path
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser
import httpx
from bs4 import BeautifulSoup
from .db import connect,put_document

ALLOW_HOSTS={'help.wialon.com','wialon.com','www.wialon.com'}
UA='LockusKnowledgeImporter/0.2 (+manual knowledge ingestion; contact your administrator)'

def validate_url(url):
    p=urlparse(url)
    if p.scheme!='https' or p.hostname not in ALLOW_HOSTS or p.username or p.password or p.port not in (None,443):
        raise ValueError('Solo URLs HTTPS oficiales permitidas')
    # Prevent local/intermediary network access if DNS is tampered.
    for ai in socket.getaddrinfo(p.hostname,443,type=socket.SOCK_STREAM):
        addr=ipaddress.ip_address(ai[4][0]);
        if not addr.is_global:raise ValueError('La dirección no es pública')
    return url

def robots_ok(url,client):
    p=urlparse(url)
    robots=f'{p.scheme}://{p.hostname}/robots.txt'
    r=client.get(robots,follow_redirects=False)
    if r.status_code!=200:return False
    parser=RobotFileParser();parser.parse(r.text.splitlines())
    return parser.can_fetch(UA,url)

def extract_html(html):
    soup=BeautifulSoup(html,'html.parser')
    for s in soup.select('script,style,nav,footer,header,aside,form,iframe'):
        s.decompose()
    target=soup.select_one('main') or soup.select_one('article') or soup.body
    if target is None:return ''
    return ' '.join(target.stripped_strings)[:50000]

def import_url(c,url,client):
    validate_url(url)
    if not robots_ok(url,client):raise ValueError('robots.txt no accesible o no autoriza la extracción')
    with client.stream('GET',url,follow_redirects=False) as response:
        response.raise_for_status()
        if response.is_redirect:raise ValueError('Redirección no permitida: revisar URL final manualmente')
        if 'text/html' not in response.headers.get('content-type',''):
            raise ValueError('Solo se aceptan páginas HTML')
        if int(response.headers.get('content-length','0'))>2_000_000:
            raise ValueError('Página demasiado grande')
        chunks=[];size=0
        for chunk in response.iter_bytes():
            size+=len(chunk)
            if size>2_000_000:raise ValueError('Límite de tamaño excedido')
            chunks.append(chunk)
        html=b''.join(chunks).decode('utf-8',errors='replace')
    data=extract_html(html)
    if len(data)<150:raise ValueError('Contenido insuficiente: revisar manualmente')
    title=BeautifulSoup(html,'html.parser').title
    title=title.get_text(' ',strip=True) if title else url
    now=datetime.now(timezone.utc).date().isoformat()
    doc_id='WEB-'+hashlib.sha256(url.encode()).hexdigest()[:20]
    put_document(c,id=doc_id,title=title[:500],content=data,url=url,kind='external_html',
       status='imported_unreviewed',locale='es',checked_at=now,product='Wialon Hosting')
    return doc_id

def import_text(c,path,url,title,reviewed=False):
    # Human approval is handled outside this importer: never mark reviewed automatically.
    data=Path(path).read_text(encoding='utf-8')
    if len(data)<20:raise ValueError('Documento vacío')
    doc_id='FILE-'+hashlib.sha256((url+str(path)).encode()).hexdigest()[:20]
    put_document(c,id=doc_id,title=title,content=data[:50000],url=url,kind='local_text',
       status='imported_unreviewed',locale='es',checked_at='',product='Wialon Hosting')
    return doc_id

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--db',default='data/knowledge.sqlite3')
    p.add_argument('--urls-file',help='Archivo de URLs, una por línea. Requiere autorización de uso.')
    p.add_argument('--text-file',help='Texto local permitido para ingestión')
    p.add_argument('--source-url',help='URL original para atribución del texto local')
    p.add_argument('--title',default='Documento aportado por soporte')
    p.add_argument('--max-pages',type=int,default=10)
    args=p.parse_args()
    if not args.urls_file and not args.text_file:p.error('Proporciona --urls-file o --text-file')
    with connect(args.db) as c:
        if args.text_file:
            if not args.source_url:p.error('El texto requiere --source-url')
            print(import_text(c,args.text_file,args.source_url,args.title))
        if args.urls_file:
            urls=[line.strip() for line in Path(args.urls_file).read_text().splitlines() if line.strip() and not line.startswith('#')]
            if args.max_pages<1 or args.max_pages>50:p.error('--max-pages debe estar entre 1 y 50')
            with httpx.Client(timeout=15,headers={'User-Agent':UA}) as client:
                for url in urls[:args.max_pages]:
                    try:print('OK',url,import_url(c,url,client))
                    except Exception as e:print('OMITIDA',url,str(e))
                    time.sleep(2)

if __name__=='__main__':main()
