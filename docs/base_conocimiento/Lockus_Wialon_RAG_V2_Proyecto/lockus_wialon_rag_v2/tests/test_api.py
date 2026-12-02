import tempfile
from pathlib import Path
from fastapi.testclient import TestClient
import app.main as mod

def test_api(monkeypatch):
    with tempfile.TemporaryDirectory() as d:
        monkeypatch.setattr(mod,'DB',str(Path(d)/'test.sqlite3'))
        with TestClient(mod.app) as client:
            assert client.get('/health').json()['wialon_live'] is False
            assert client.get('/stats').json()['documents']==71
            assert client.post('/ask',json={'question':'¿Es compatible Teltonika FMB920?'}).json()['confidence']=='verified_record'
            assert client.post('/ask',json={'question':'a'}).status_code==422
