import os,tempfile
from pathlib import Path
from fastapi.testclient import TestClient
from app.db import connect
from app.seed import seed
from app.engine import ask,match_hardware


def test_hardware_exact():
    with tempfile.TemporaryDirectory() as t:
        p=Path(t)/'kb.db';seed(p)
        with connect(p) as c:
            a=ask(c,'¿Es compatible Teltonika FMB920?')
            assert a['intent']=='hardware' and a['confidence']=='verified_record'
            b=ask(c,'¿Es compatible Teltonika FMB999?')
            assert b['needs_human'] and b['confidence']=='insufficient'
            assert not match_hardware(c,'Teltonika','FMB999')

def test_live_no_invention():
    with tempfile.TemporaryDirectory() as t:
        p=Path(t)/'kb.db';seed(p)
        with connect(p) as c:
            a=ask(c,'¿Dónde está mi vehículo ABC123?')
            assert a['intent']=='live' and a['needs_human'] and 'no está conectada' in a['answer']

def test_sensitive_command_blocked():
    with tempfile.TemporaryDirectory() as t:
        p=Path(t)/'kb.db';seed(p)
        with connect(p) as c:
            a=ask(c,'¿Puedes apagar motor del vehículo?')
            assert a['intent']=='sensitive_command' and a['needs_human']

def test_source_grounding():
    with tempfile.TemporaryDirectory() as t:
        p=Path(t)/'kb.db';seed(p)
        with connect(p) as c:
            a=ask(c,'¿Cómo configuro notificaciones y geocercas?')
            assert a['intent']=='knowledge'
            if a['sources']:assert a['sources'][0]['url'].startswith('https://')

def test_seed_repeat_idempotent():
    with tempfile.TemporaryDirectory() as t:
        p=Path(t)/'kb.db';seed(p);seed(p)
        with connect(p) as c:
            assert c.execute('SELECT count(*) FROM hardware').fetchone()[0]==1
            assert c.execute('SELECT count(*) FROM documents').fetchone()[0]==71
