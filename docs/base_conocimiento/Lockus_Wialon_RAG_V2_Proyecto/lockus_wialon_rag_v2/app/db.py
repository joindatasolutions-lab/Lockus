"""SQLite FTS5 knowledge store. No user/unit/location data is stored here."""
import json
import sqlite3
from pathlib import Path

SCHEMA = '''
CREATE TABLE IF NOT EXISTS documents (
 id TEXT PRIMARY KEY, title TEXT NOT NULL, content TEXT NOT NULL,
 url TEXT NOT NULL, kind TEXT NOT NULL, status TEXT NOT NULL,
 locale TEXT NOT NULL DEFAULT 'es', checked_at TEXT NOT NULL DEFAULT '',
 product TEXT NOT NULL DEFAULT 'Wialon Hosting'
);
CREATE VIRTUAL TABLE IF NOT EXISTS document_index USING fts5(
 title,content,content='documents',content_rowid='rowid', tokenize='unicode61 remove_diacritics 2'
);
CREATE TRIGGER IF NOT EXISTS docs_ai AFTER INSERT ON documents BEGIN
 INSERT INTO document_index(rowid,title,content) VALUES(new.rowid,new.title,new.content);
END;
CREATE TRIGGER IF NOT EXISTS docs_ad AFTER DELETE ON documents BEGIN
 INSERT INTO document_index(document_index,rowid,title,content) VALUES('delete',old.rowid,old.title,old.content);
END;
CREATE TRIGGER IF NOT EXISTS docs_au AFTER UPDATE ON documents BEGIN
 INSERT INTO document_index(document_index,rowid,title,content) VALUES('delete',old.rowid,old.title,old.content);
 INSERT INTO document_index(rowid,title,content) VALUES(new.rowid,new.title,new.content);
END;
CREATE TABLE IF NOT EXISTS hardware (
 manufacturer TEXT NOT NULL, model TEXT NOT NULL, product TEXT NOT NULL,
 status TEXT NOT NULL, source_url TEXT NOT NULL, checked_at TEXT NOT NULL,
 notes TEXT NOT NULL DEFAULT '',
 PRIMARY KEY(manufacturer,model,product)
);
'''

def connect(db_path):
    p=Path(db_path);p.parent.mkdir(parents=True,exist_ok=True)
    c=sqlite3.connect(str(p)); c.row_factory=sqlite3.Row
    c.executescript(SCHEMA); return c

def put_document(c, **d):
    c.execute('''INSERT INTO documents(id,title,content,url,kind,status,locale,checked_at,product)
    VALUES (:id,:title,:content,:url,:kind,:status,:locale,:checked_at,:product)
    ON CONFLICT(id) DO UPDATE SET title=excluded.title,content=excluded.content,
    url=excluded.url,kind=excluded.kind,status=excluded.status,locale=excluded.locale,
    checked_at=excluded.checked_at,product=excluded.product''',d);c.commit()

def query_docs(c, question, limit=5):
    import re
    tokens=re.findall(r'[^\W_]+',question.lower(),flags=re.UNICODE)
    ignore={'que','como','cual','puedo','con','para','una','las','los','del','por','donde','esta','este','el','la','en','un','de','es','mi','me','se','y','a','su','al','gps','wialon'}
    tokens=[x for x in tokens if len(x)>2 and x not in ignore][:12]
    if not tokens:return []
    # OR increases recall; scoring will be validated by support policy.
    match=' OR '.join('"'+t.replace('"','')+'"' for t in tokens)
    rows=c.execute('''SELECT d.*,bm25(document_index,4.0,1.0) AS rank
      FROM document_index JOIN documents d ON d.rowid=document_index.rowid
      WHERE document_index MATCH ? AND d.status IN ('reviewed','imported_unreviewed')
      ORDER BY rank LIMIT ?''',(match,limit)).fetchall()
    return [dict(r) for r in rows]

def match_hardware(c, brand, model):
    import re,unicodedata
    def norm(s):
        s=unicodedata.normalize('NFKD',s or '')
        s=''.join(ch for ch in s if not unicodedata.combining(ch))
        return re.sub(r'[^a-z0-9]','',s.casefold())
    rows=c.execute('SELECT * FROM hardware WHERE product=?',('Wialon Hosting',)).fetchall()
    return [dict(r) for r in rows if norm(r['model'])==norm(model) and (not brand or norm(r['manufacturer'])==norm(brand))]
