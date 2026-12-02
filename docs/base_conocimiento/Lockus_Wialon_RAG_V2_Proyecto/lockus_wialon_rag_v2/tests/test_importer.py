import pytest
from app.import_sources import validate_url,extract_html

def test_host_allowlist():
    with pytest.raises(ValueError):validate_url('http://help.wialon.com/path')
    with pytest.raises(ValueError):validate_url('https://evil.example.com/x')
    with pytest.raises(ValueError):validate_url('https://help.wialon.com.evil.com/x')

def test_extract():
    assert extract_html('<html><body><nav>MENU</nav><main><h1>Geocerca</h1><p>Entrada y salida</p></main></body></html>')=='Geocerca Entrada y salida'
