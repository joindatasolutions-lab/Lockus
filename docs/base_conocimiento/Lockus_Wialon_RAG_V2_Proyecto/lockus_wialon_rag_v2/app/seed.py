import csv,json
from datetime import date
from pathlib import Path
from .db import connect,put_document

ROOT=Path(__file__).resolve().parents[1]

def seed(db_path):
    with connect(db_path) as c:
        with (ROOT/'data/faq_inicial.csv').open(encoding='utf-8-sig',newline='') as f:
            for r in csv.DictReader(f):
                put_document(c,id=r['id'],title=r['question'],content=r['answer'],url=r['source_url'],
                  kind='faq_original',status='imported_unreviewed',locale=r['locale'],checked_at='',product=r['product'])
        with (ROOT/'data/official_summaries.json').open(encoding='utf-8') as f:
            for d in json.load(f):put_document(c,**d)
        with (ROOT/'data/hardware_verified.csv').open(encoding='utf-8',newline='') as f:
            for r in csv.DictReader(f):
                c.execute('''INSERT INTO hardware(manufacturer,model,product,status,source_url,checked_at,notes)
                  VALUES(:manufacturer,:model,:product,:status,:source_url,:checked_at,:notes)
                  ON CONFLICT(manufacturer,model,product) DO UPDATE SET status=excluded.status,
                  source_url=excluded.source_url,checked_at=excluded.checked_at,notes=excluded.notes''',r)
        c.commit()

if __name__=='__main__':
    import os
    p=os.getenv('KNOWLEDGE_DB',str(ROOT/'data/knowledge.sqlite3'))
    seed(p);print('Datos iniciales importados en',p)
