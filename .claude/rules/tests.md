---
description: Convenciones de pruebas
paths:
  - "tests/**"
  - "frontend/tests/**"
---

# Pruebas

- Backend: pytest. Windows usa `powershell.exe -NoProfile -File scripts/test.ps1`: inicia PostgreSQL temporal en loopback, inyecta `TEST_DATABASE_URL`, corre el gate Python y detiene/elimina el cluster al terminar. CI usa su servicio PostgreSQL. No se crea `lockus_test` en Cloud SQL ni se prueba contra `lockus`. Las pruebas se niegan a correr si el nombre no termina en `_test` mediante `clean_db` (`tests/conftest.py`, no se edita; fixtures nuevas van en `tests/<area>/conftest.py` o `tests/support/`).
- Los helpers compartidos se importan como `from tests.support.factories import ...` (`pytest` tiene `pythonpath = ["."]`; `tests/` es paquete de espacio de nombres y `tests/support/__init__.py` existe). Los nombres de archivo de prueba son unicos en todo `tests/`.
- El entorno de pruebas fuerza fakes (`WHATSAPP_PROVIDER=fake`, `AI_PROVIDER=fake`, `WIALON_MODE=fake`, `PUBSUB_MODE=fake`). Ninguna prueba necesita un secreto real ni red.
- Clientes HTTP de prueba: `httpx2.AsyncClient` con `ASGITransport` y `base_url="https://test"` (cookies `Secure`). Servicios externos: transporte falso inyectado (clase `FakeTransport`), nunca `respx`.
- Particiones: si una prueba usa fechas fijas, llamar antes a `ensure_partitions` para ese mes; preferir fechas relativas a `now()`.
- Sin `pytest.mark.skip`/`xfail`, `.only` ni pruebas que dependan del orden. Cada prueba prepara y limpia su estado.
- Fixtures de Wialon son SINTETICAS (`"_synthetic": true`); no se hacen pasar por capturas reales.
- Panel: Vitest + Testing Library con `fetch` simulado (`vi.stubGlobal`); E2E con Playwright contra `lockus serve` (puerto 8765) y `seed-dev`; accesibilidad con `@axe-core/playwright` (0 violaciones).
- Los numeros que una prueba afirma se derivan del codigo o de los datos del propio test, nunca de un conteo supuesto.
