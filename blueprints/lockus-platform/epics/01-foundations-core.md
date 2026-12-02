# Epic 01: Foundations, cloud infra and backend core

> Existe un esqueleto con CLI y cuatro servicios FastAPI, la infraestructura en GCP (Terraform, Cloud SQL via proxy; un solo entorno) con el primer despliegue a Cloud Run, base de datos con Alembic, autenticacion con RBAC, dominio de clientes, cola en Postgres y el adaptador Wialon de solo lectura.

| | |
|---|---|
| **Epic id** | `01-foundations-core` |
| **Tasks** | `E1-T1` … `E1-T9` |
| **Depends on** | nothing — start here |
| **Unlocks** | `02-delivery-panel-ops` |
| **Parallel with** | ninguna (la epica 02 depende de esta) |

No necesitas ningun otro archivo para completar esta epica. Todo lo de abajo se repite a proposito. Idioma del proyecto: espanol; codigo e identificadores en ingles.

---

## Stack

FastAPI · Python 3.14 (sincrono) · Tailwind 4 + tokens CSS (panel React 19 + Vite + TypeScript, mismo origen que la API) · PostgreSQL 18 (Cloud SQL) · SQLAlchemy 2 + psycopg3 + Alembic · sesiones propias (argon2id, cookie httpOnly, CSRF) · Cloud Run ×4 desde una imagen construida por Cloud Build (Pub/Sub, Scheduler, Secret Manager, Terraform).
Package managers: `uv` (Python) y `pnpm` (panel). Runtimes fijados en `.python-version` (3.14) y `.nvmrc` (Node 24). Las versiones de dependencias estan en `uv.lock` y `pnpm-lock.yaml` — leelos, nunca adivines una version. **No hay Docker local**: se construye en Windows/Git Bash y se prueba y despliega contra GCP (UN solo proyecto nuevo y aislado = el unico entorno).

| Task | Command |
|---|---|
| Dev API | `uv run lockus serve --service platform-api --port 8000` |
| Typecheck | `uv run mypy src` · `pnpm web:typecheck` |
| Lint | `uv run ruff check .` · `uv run ruff format --check .` · `pnpm web:lint` |
| Test (one file) | `uv run pytest tests/path/test_x.py` · `pnpm --filter lockus-web test` |
| Migrate | `uv run alembic upgrade head` · `uv run alembic check` |
| BD unica (Cloud SQL via proxy) | `bash scripts/proxy_up.sh` / `bash scripts/proxy_down.sh` · ahorro: `bash scripts/db_stop.sh` / `bash scripts/db_start.sh` |
| Infra (Terraform) | `bash scripts/tf.sh init|validate|fmt|plan|apply|output` |
| Desplegar y probar (entorno unico) | `bash scripts/deploy.sh` · `bash scripts/smoke_cloud.sh` (`panel` para `/clientes`) |

**Gate:** `uv run ruff check . && uv run ruff format --check . && uv run mypy src && uv run pytest && pnpm web:lint && pnpm web:typecheck && pnpm web:test` pasa antes de marcar cualquier tarea de esta epica como hecha (la mitad del panel aplica desde el paso 13; antes de ese paso corre solo la mitad Python).

Las pruebas de base de datos usan la base `lockus_test` de la instancia Cloud SQL unica, alcanzada por el proxy local (`bash scripts/proxy_up.sh`, puerto 127.0.0.1:54329); las pruebas se niegan a correr si el nombre no termina en `_test`. Los scripts y `tests/conftest.py` ya estan en la raiz del proyecto: no los escribes. Los Verify NUNCA necesitan secretos reales de Meta, Wialon u OpenAI (todo corre con fakes), pero SI el proyecto GCP, `gcloud` autenticado y el proxy (prerrequisitos HUMAN CHECK de §20.1). NUNCA leas ni imprimas `.env` ni `credential_whatsapp.env`.

## Directory subtree

Solo lo que esta epica toca:

```
pyproject.toml  .env.example  alembic.ini        # ya existen (esqueleto de la raiz); no se editan (`tzdata` ya esta declarado sin version en pyproject.toml)
README.md  uv.lock                               # paso 1 (README) · uv.lock lo genera `uv sync`
scripts/*.sh                                     # ya existen (esqueleto de la raiz): tools_install, proxy_up, proxy_down, db_start, db_stop, tf, deploy, smoke_cloud
tools/                                           # ignorado por git: tools/bin (terraform, cloud-sql-proxy) y tools/run (pid, log del proxy)
infra/connection_budget.json                     # existe (esqueleto de la raiz)
infra/terraform/                                 # paso 3: versions, variables, apis, artifact, sql, secrets, pubsub, run, outputs (.tf)
Dockerfile                                       # paso 4 (lo construye Cloud Build)
src/lockus/
  __init__.py                 # existe (version)
  cli.py  commands/           # paso 1: CLI y subcomandos (serve, smoke --get/--expect, bootstrap_super_admin, wialon_spike)
  core/                       # paso 2: config (Settings, child_env), logging, errors, context
  services/                   # paso 2: app_factory + platform_api, ingress, event_worker, messaging_worker (edit en pasos 5 y 8)
  db/                         # paso 5: base, engine, session, connection_budget, models/* (core, customers, wialon, queue, capture)
  security/  domain/__init__.py  domain/accounts/   # paso 6
  api/                        # pasos 6-9: deps.py, router.py (descubre `api/v1/*`), v1/*
  domain/clients/  domain/wialon_integrations.py   # pasos 7 y 9
  queue/                      # paso 8: claim, inbox, outbox, backoff, sweeps, internal_auth, pubsub/
  integrations/__init__.py  integrations/wialon/   # paso 9 (incluye fake_data.json)
migrations/                   # env.py (paso 5) + versions/ (las nombra `alembic revision`)
tests/
  conftest.py                 # existe (esqueleto de la raiz); NO se edita
  support/                    # __init__.py existe (esqueleto de la raiz); factories.py, client.py (paso 6)
  test_toolchain.py  test_app_factory.py  infra/  db/  auth/  clients/  queue/  wialon/
.github/workflows/ci.yml      # paso 1
```
Todo lo que no esta en este subarbol esta fuera de alcance. Si una tarea parece requerir editar otro archivo, detente y reporta: el limite de la epica esta mal.

## Data model touched here

| Entity | Fields this epic adds or reads | Notes |
|---|---|---|
| `tenants`, `users`, `sessions`, `login_attempts`, `audit_log`, `system_settings`, `break_glass_grants` | creadas en el paso 5 | `users.tenant_id` NULL solo para `super_admin` (CHECK); `audit_log` append-only (trigger, SQLSTATE 23001) |
| `customers`, `contacts`, `customer_contacts`, `consent_records`, `unit_access_grants` | paso 7 | FK compuestas `(tenant_id, id)`; `consent_records` append-only |
| `wialon_integrations`, `wialon_accounts`, `wialon_resources`, `units`, `unit_customer_assignments` | paso 7 | `secret_ref` es el NOMBRE de una variable de entorno; EXCLUDE gist impide solapes |
| `inbox_events`, `outbox_events` | paso 8 | `UNIQUE (tenant_id, dedupe_key)`, lease `locked_until`, `FOR UPDATE SKIP LOCKED` |
| `wialon_raw_payloads`, `test_numbers`, `test_runs` | paso 9 | payloads redactados |

## Contracts

**Consumed** — ya existe, no lo reconstruyas:

| From | Interface | Guarantee |
|---|---|---|
| esqueleto de la raiz | `pyproject.toml`, `tests/conftest.py` (`migrated_database`, `clean_db`), `scripts/*.sh`, `infra/connection_budget.json` | ya presentes en la raiz del proyecto |
| GCP (HUMAN CHECK, §20.1) | proyecto GCP nuevo con facturacion, `gcloud` autenticado, ADC, APIs `serviceusage` y `cloudresourcemanager` | sin esto los pasos 3+ no pueden verificarse |

**Produced** — las epicas posteriores dependen exactamente de estas firmas; cambiarlas las rompe:

| Export | Signature | Used by |
|---|---|---|
| `lockus.core.config` → `get_settings`, `child_env` | `() -> Settings` (cacheado; unica lectura de entorno) · `child_env(overrides) -> dict` | todo; epica 02 |
| `lockus.services.app_factory` → `create_app`, `SERVICES` | `create_app(service: str) -> FastAPI` | pasos 4–18 |
| `scripts/deploy.sh`, `scripts/smoke_cloud.sh`, `scripts/proxy_up.sh` | despliegue a Cloud Run, humo de los 4 servicios, proxy a la BD | pasos 5–18 |
| `lockus.db.session` → `session_scope`, `TenantContext` | `session_scope() -> ContextManager[Session]` | epica 02 |
| `lockus.api.deps` → `tenant_context`, `require_role` | dependencias FastAPI | epica 02 (todas las rutas) |
| `lockus.queue.claim` → `claim_batch`; `lockus.queue.inbox/outbox` → `enqueue`, `fail`; `queue.sweeps` → `sweep`, `load_all` | ver paso 8 | pasos 10–18 |
| `lockus.integrations.wialon.client` → `WialonClient`, `HttpWialonClient`, `ReadOnlyViolation`; `.replay` | protocolo + implementacion | paso 9; `integrations.wialon.replay` lo usa la consola del paso 15; paso 18 |
| `tests/support/factories.py`, `tests/support/client.py` | helpers de pruebas | todas las pruebas de API |

## Conventions that bite in this area

- Imports absolutos `from lockus.x import y`; nada de `os.environ` fuera de `core/config.py` (`child_env` es la unica excepcion); `domain/` y `rules/` NO importan `fastapi` (la dependencia `require_internal_caller` vive en `queue/internal_auth.py` y es la unica pieza de `queue/` que lo usa). `integrations/wialon/{client,fake,redact}.py` solo importan `core`; `discovery`, `sync` y `replay` pueden importar `db`, `queue` y `domain.clients`.
- Migraciones: `uv run alembic revision --autogenerate -m "..."` (o `revision -m` para las escritas a mano); jamas inventes el nombre del archivo ni edites una revision ya aplicada.
- Todo `tenant_id` sale de la sesion o del grant break-glass; un id de otro tenant responde 404.
- Todo servicio externo va detras de un protocolo con fake; `httpx2` con `transport` inyectable en pruebas.
- Los datos sinteticos de Wialon viven en `integrations/wialon/fake_data.json` (no hay codigo de produccion que lea `tests/`) y llevan `"_synthetic": true`.
- Argumentos de programas nativos SIN `/` inicial (Git Bash lo convierte en ruta de Windows): usa rutas relativas o URLs completas.

Reglas completas del proyecto: `CLAUDE.md`. Reglas por area: `.claude/rules/*.md`. Ambos estan en la raiz del proyecto (ya estan en la raiz del proyecto).

---

## Tasks

En el mismo orden que `tasks.json`. Ese orden es el orden de construccion: trabaja de arriba abajo y no reordenes por prioridad.

### `E1-T1` — Crear esqueleto, CLI y gates de herramientas

**Depends on:** nothing · **Priority:** p0 — metadata para recortes de alcance, no un orden de ejecucion

**Paso 1 — Esqueleto del repositorio y herramientas.** El proyecto ya trae sus manifiestos y configs en la raiz del proyecto; aqui solo se escribe el CLI minimo (que es el primer ejecutable y por tanto se ejecuta en este mismo paso), su prueba de herramientas y el CI base. No toques `pyproject.toml` ni los configs. El descubrimiento de subcomandos por `lockus.commands` evita editar `cli.py` en pasos posteriores.

Detalle de implementacion (lo que el paso exige construir):

El esqueleto del proyecto ya esta en la raiz (no hay copia desde `workspace/`): `pyproject.toml`, `package.json`, `pnpm-workspace.yaml`, `scripts/*.sh` (herramientas, proxy, Terraform, despliegue), `.env.example`, `.gitignore`, las configs de ruff/mypy/pytest, `frontend/*` y `src/lockus/__init__.py` **existen antes de este paso** y NO se crean aqui. Este paso añade lo minimo que los ejecuta y lo prueba de punta a punta.

`tests/test_toolchain.py` contiene exactamente estas comprobaciones: (a) `sys.version_info[:2] == (3, 14)`; (b) `lockus.__version__ == "0.1.0"` y que `lockus.cli.main(["--version"])` imprime `lockus 0.1.0` (usar `capsys`); (c) `.python-version` vale `3.14` y `.nvmrc` empieza con `24.`; (d) `pyproject.toml` declara el script `lockus = "lockus.cli:main"` y `tool.ruff.extend-exclude` contiene `blueprints`; (e) via `subprocess.run(["git", "check-ignore", "-q", "credential_whatsapp.env"])` el codigo de retorno es 0 (ignorado) y para `.env.example` es 1 (no ignorado); cualquier otro codigo falla la prueba; (f) `git check-ignore -q tools/bin/terraform.exe` devuelve 0 (las herramientas descargadas no se commitean).

`ci.yml`: disparadores `push` y `pull_request`; job `backend` con `actions/checkout`, `astral-sh/setup-uv` (version de uv `0.13.6`), servicio `postgres:18.6` del runner de GitHub Actions (contenedor de servicio del runner, NO Docker local; usuario `lockus`, contrasena de CI `ci_only_password`, base `lockus_test`, `health-cmd pg_isready`), `uv sync --frozen`, `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src`, `uv run pytest --cov` con `TEST_DATABASE_URL` apuntando al servicio; job `frontend` con `pnpm/action-setup`, `actions/setup-node` (`node-version-file: .nvmrc`), `pnpm install --frozen-lockfile`, `pnpm web:lint`, `pnpm web:typecheck`, `pnpm web:test`, cuyos pasos de lint/typecheck/test llevan `if: hashFiles('frontend/src/main.tsx') != ''` A NIVEL DE PASO, no del job (el panel aparece en el paso 13). Las versiones de las actions son las de §11.

**Files**
- `src/lockus/cli.py` — nuevo: `main(argv=None) -> int` con argparse; `--version` configura stdout con LF (`sys.stdout.reconfigure` con salto de linea LF) y escribe exactamente `lockus 0.1.0` seguido de un LF (valor de `lockus.__version__`; sin CR en Windows); descubre subcomandos importando cada modulo de `lockus.commands` y llamando `register(subparsers)`
- `src/lockus/commands/__init__.py` — nuevo: paquete de subcomandos (docstring, sin logica)
- `tests/test_toolchain.py` — nuevo: prueba del esqueleto (ver abajo)
- `.github/workflows/ci.yml` — nuevo: CI base con los pines de §11
- `README.md` — nuevo: arranque rapido (comandos de §19.1) y el aviso sobre `credential_whatsapp.env`

**Acceptance**

Copiado de `acceptance` en `tasks.json` (identico salvo el enfasis). Cada criterio lo decide un comando de abajo, en esta maquina, durante la construccion.

1. **WHEN** `uv run lockus --version` runs **THE SYSTEM SHALL** print exactly `lockus 0.1.0` and exit 0.
2. **WHEN** `uv run pytest tests/test_toolchain.py` runs **THE SYSTEM SHALL** pass, asserting Python 3.14, `lockus.__version__ == "0.1.0"`, that git ignores `credential_whatsapp.env` and does not ignore `.env.example`.
3. **WHEN** `uv run ruff check .`, `uv run ruff format --check .` and `uv run mypy src` run from the project root with the bundle present at `blueprints/lockus-platform/` **THE SYSTEM SHALL** exit 0 on each because `blueprints` is excluded.
4. **WHEN** `pnpm --filter lockus-web exec tsc --version` runs **THE SYSTEM SHALL** report `Version 5.9.3`.
5. **WHEN** `./tools/bin/terraform.exe version` and `./tools/bin/cloud-sql-proxy.exe --version` run **THE SYSTEM SHALL** exit 0 on each, and the first SHALL report `Terraform v1.17.0`.

**Verify** — cada comando, en orden, desde la raiz del proyecto. Cada uno sale 0 cuando la tarea es correcta; que el ultimo salga 0 la completa.

```bash
test "$(uv run lockus --version)" = "lockus 0.1.0"
uv run pytest tests/test_toolchain.py
uv run ruff check .
uv run ruff format --check .
uv run mypy src
pnpm --filter lockus-web exec tsc --version | grep -q "Version 5.9.3"
./tools/bin/terraform.exe version | grep -q "Terraform v1.17.0"
./tools/bin/cloud-sql-proxy.exe --version
```

Estas lineas son el arreglo `verify` de `tasks.json`, copiadas con su envoltura de codigos de salida intacta (`status=0; cmd || status=$?; test "$status" -eq N`): no las desenvuelvas.

**Checkpoint**

```bash
git add -A && git commit -m "E1-T1: Crear esqueleto, CLI y gates de herramientas"
git tag step-01-toolchain
git ls-files --error-unmatch src/lockus/cli.py
```

Ejecuta ambos tras el ultimo `Verify` en verde y antes de la tarea siguiente. El tag es el destino de rollback (`git reset --hard` a este tag si la siguiente tarea falla). Copia el `checkpoint` de `tasks.json`; si falta, detente y reporta.

### `E1-T2` — Crear config, fabrica de apps, salud y logging

**Depends on:** `E1-T1` · **Priority:** p0 — metadata para recortes de alcance, no un orden de ejecucion

**Paso 2 — Configuracion, fabrica de apps, salud y logging estructurado.** Una sola fabrica sirve a los cuatro servicios; cada modulo de `services/` solo hace `app = create_app("<service>")`. La validacion de `Settings` es por proveedor real activo (no por numero de paso), asi los gates previos nunca exigen secretos. Todo error sale como problem+json y nunca incluye trazas ni telefonos completos.

Detalle de implementacion (lo que el paso exige construir):

Variables: todas las de §10, con `Settings(BaseSettings)` (`env_file=".env"`, `extra="ignore"`) y `get_settings()` cacheado. **La validacion es por funcionalidad, no por paso**: en `local`/`test` todo tiene default o es opcional (fakes); `ENVIRONMENT` ∈ {`local`,`test`,`cloud`}; `cloud` es el UNICO entorno de GCP (fakes por defecto; los proveedores reales se activan por bandera de configuracion). El validador exige en `cloud`: `COOKIE_SECURE=true`, `INTERNAL_AUTH_MODE=oidc`, y por cada proveedor real activo sus secretos no vacios (`WIALON_MODE=live` → `WIALON_BASE_URL`; `WHATSAPP_PROVIDER=meta` → `META_PHONE_NUMBER_ID`, `META_ACCESS_TOKEN`, `META_APP_SECRET`, `META_WEBHOOK_VERIFY_TOKEN`; `AI_PROVIDER=openai` → `OPENAI_API_KEY`, `OPENAI_MODEL`); no hay entorno de pruebas aparte: `fake` sigue siendo valido en `cloud` hasta que cada proveedor real se habilita (HUMAN CHECK). El error nombra TODAS las variables ausentes. Asi ningun paso posterior rompe el `build`/`test` de otro.

`Settings` incluye `DB_USER`, `DB_NAME` y `DB_PASSWORD` (Cloud Run arma la URL de BD con ellos y el socket de Cloud SQL).

Servicios: `create_app(service)` devuelve un FastAPI con middleware de `X-Request-ID` (acepta uno valido o genera uuid), manejadores que convierten todo error a `application/problem+json` con `{type, title, status, code, detail, request_id}` (`not_found`, `method_not_allowed`, `validation_error` con lista `errors`, `internal_error` SIN traza), `GET /healthz` → `{"status":"ok","service":"<service>"}` y `GET /readyz` → 503 con `code: "database_not_configured"` si `DATABASE_URL` esta vacia, o `select 1` por `psycopg` con timeout de 2 s (503 `database_unavailable` si falla). Registro `SERVICES = {"platform-api": "lockus.services.platform_api:app", "integration-ingress": "lockus.services.ingress:app", "event-worker": "lockus.services.event_worker:app", "messaging-worker": "lockus.services.messaging_worker:app"}`.

Cabeceras de seguridad (middleware en `create_app`): `X-Content-Type-Options: nosniff`, `Referrer-Policy: same-origin`, `Content-Security-Policy: default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'` y, solo si `ENVIRONMENT` es `cloud`, `Strict-Transport-Security: max-age=31536000; includeSubDomains`.

Logging: structlog a stdout en JSON (`timestamp` ISO-8601 UTC, `level`, `event`, `request_id`, `service`); procesador `mask_phones` que aplica `mask_phone` a todo valor que contenga un telefono E.164 y `redact_secrets` que sustituye por `[REDACTED]` los valores de claves `token`, `secret`, `password`, `authorization`, `api_key`. Regla literal de `mask_phone`: conserva los 3 primeros caracteres y los 4 ultimos y reemplaza el resto por `x`; ejemplo: `mask_phone("+5215512345678") == "+52xxxxxxx5678"`.

Regla de paquetes: todo directorio bajo `src/lockus/` que contenga modulos `.py` es un paquete regular con su propio `__init__.py`, y lo crea el paso que crea el directorio (`ai/prompts/` contiene solo datos y NO lleva `__init__.py`) (necesario para que `queue.sweeps.load_all()`, que usa `pkgutil.walk_packages`, descubra los modulos; `tests/` sigue siendo un paquete de espacio de nombres). Los `__init__.py` de `core/` y `services/` se crean en este paso (el de `commands/` ya lo creo el paso 1).

Sentry: `create_app` llama a `sentry_sdk.init(dsn=..., environment=SENTRY_ENVIRONMENT)` solo si `SENTRY_DSN` no esta vacio (sin DSN es un no-op); una prueba en `tests/test_app_factory.py` monkeypatchea `sentry_sdk.init` y comprueba que se llama con DSN y que no se llama sin DSN.

`core/config.py` tambien expone `child_env(overrides: dict[str, str]) -> dict[str, str]` (copia de `os.environ` mas los overrides): es el UNICO lector permitido de `os.environ` ademas de `Settings`, para armar el entorno de subprocesos (`lockus smoke`, `ops/load_test.py`); la regla «nada de `os.environ` fuera de `core/config.py`» sigue siendo cierta.

Comandos: `lockus serve --service S --port P [--host H]` (defaults: S de `LOCKUS_SERVICE`, P de `PORT`, H `127.0.0.1`) ejecuta `uvicorn.run(SERVICES[S], ...)`. `lockus smoke --service S [--get RELPATH --expect TEXT]` (RELPATH va SIN barra inicial —`--get clientes`— porque Git Bash en Windows reescribe un argumento que empieza con `/` como ruta de Windows; el comando arma la URL como `/` + RELPATH y quita una barra inicial por si acaso; las dos opciones son opcionales y sin ellas el comportamiento es el descrito aqui; el paso 13 las usa) busca un puerto libre, lanza `[shutil.which("lockus"), "serve", "--service", S, "--port", p]` (asi `serve` se ejecuta desde este paso), sondea `/healthz` con `httpx2` hasta 30 s, exige el JSON exacto, imprime `smoke ok: S`, termina el proceso y sale 0 (1 si falla). Es el primer servicio ejecutable: se ejecuta aqui, no despues.

Pruebas en `tests/test_app_factory.py` (cliente `httpx2.AsyncClient(transport=httpx2.ASGITransport(app=app), base_url="https://test")`; si `ASGITransport` no existe en httpx2, ver nota en §11 sobre el respaldo): healthz de los 4 servicios, readyz sin BD, 404 (peticion a `/api/v1/ruta-inexistente`) y 500 en problem+json (ruta de prueba que lanza), `X-Request-ID` presente, `mask_phone`, redaccion de secretos en un log capturado, validador de `cloud` (lista las variables faltantes) y que `local` carga solo con defaults.

**Files**
- `src/lockus/core/**` — nuevo: `config.py` (Settings), `logging.py` (structlog JSON + enmascarado), `errors.py` (problem+json), `context.py` (request id)
- `src/lockus/services/**` — nuevo: `app_factory.py` (`create_app`, registro `SERVICES`), `platform_api.py`, `ingress.py`, `event_worker.py`, `messaging_worker.py`
- `src/lockus/commands/**` — nuevo: `serve.py` (`lockus serve`) y `smoke.py` (`lockus smoke`)
- `tests/test_app_factory.py` — nuevo: pruebas de configuracion, salud, errores, enmascarado

**Acceptance**

Copiado de `acceptance` en `tasks.json` (identico salvo el enfasis). Cada criterio lo decide un comando de abajo, en esta maquina, durante la construccion.

1. **WHEN** `uv run lockus smoke --service <s>` runs for each of `platform-api`, `integration-ingress`, `event-worker` and `messaging-worker` **THE SYSTEM SHALL** start that service on a free port, receive 200 with JSON `{"status":"ok","service":"<s>"}` from `/healthz` and exit 0.
2. **WHEN** `GET /readyz` is called with `DATABASE_URL` empty **THE SYSTEM SHALL** return 503 `application/problem+json` whose `code` is `database_not_configured`.
3. **WHEN** a handler raises an unhandled exception **THE SYSTEM SHALL** return 500 `application/problem+json` with `code` `internal_error`, no stack trace in the body, and a `request_id` equal to the `X-Request-ID` response header.
4. **WHEN** a log event contains `+5215512345678` **THE SYSTEM SHALL** emit it masked as `+52xxxxxxx5678`, and values under keys `token`, `secret`, `password`, `authorization` and `api_key` SHALL be emitted as `[REDACTED]`.
5. **WHEN** `Settings` loads with `ENVIRONMENT=cloud` and `META_ACCESS_TOKEN` empty while `WHATSAPP_PROVIDER=meta` **THE SYSTEM SHALL** raise a validation error naming `META_ACCESS_TOKEN`, and with `ENVIRONMENT=local` it SHALL load using defaults only.
6. **WHEN** any response is served **THE SYSTEM SHALL** include the headers `X-Content-Type-Options: nosniff`, `Referrer-Policy: same-origin` and a `Content-Security-Policy` containing `frame-ancestors 'none'`.

**Verify** — cada comando, en orden, desde la raiz del proyecto. Cada uno sale 0 cuando la tarea es correcta; que el ultimo salga 0 la completa.

```bash
uv run lockus smoke --service platform-api
uv run lockus smoke --service integration-ingress
uv run lockus smoke --service event-worker
uv run lockus smoke --service messaging-worker
uv run pytest tests/test_app_factory.py
uv run ruff check .
uv run ruff format --check .
uv run mypy src
```

Estas lineas son el arreglo `verify` de `tasks.json`, copiadas con su envoltura de codigos de salida intacta (`status=0; cmd || status=$?; test "$status" -eq N`): no las desenvuelvas.

**Checkpoint**

```bash
git add -A && git commit -m "E1-T2: Crear config, fabrica de apps, salud y logging"
git tag step-02-app-factory
git ls-files --error-unmatch src/lockus/services/app_factory.py
```

Ejecuta ambos tras el ultimo `Verify` en verde y antes de la tarea siguiente. El tag es el destino de rollback (`git reset --hard` a este tag si la siguiente tarea falla). Copia el `checkpoint` de `tasks.json`; si falta, detente y reporta.

### `E1-T3` — Crear infra en GCP con Terraform y proxy

**Depends on:** `E1-T2` · **Priority:** p0 — metadata para recortes de alcance, no un orden de ejecucion

**Paso 3 — Infra en un proyecto GCP nuevo: Terraform, proxy y base de datos.** Toda la infraestructura es codigo Terraform aplicado desde el equipo del desarrollador con el binario descargado en `./tools/bin` (sin admin ni Docker). La BD es la Cloud SQL unica con IP publica pero SIN redes autorizadas: solo se entra con Cloud SQL Auth Proxy e IAM. Los servicios de Cloud Run nacen con una imagen de ejemplo y `max_instance_count` explicito; `deploy.sh` (paso 4) les pone la imagen real.

Detalle de implementacion (lo que el paso exige construir):

**Camino B: no hay Docker local. Hay UN SOLO entorno: un proyecto GCP NUEVO y AISLADO (nunca `flora-471805`). La base de datos (aplicacion y pruebas) es una unica instancia Cloud SQL `lockus-db` con las bases `lockus` y `lockus_test`, alcanzada por Cloud SQL Auth Proxy.** Ya existen (emitidos en §19.6 y ya presentes en la raiz del proyecto): `scripts/tools_install.sh` (descarga `terraform` y `cloud-sql-proxy` a `./tools/bin`), `scripts/tf.sh`, `scripts/proxy_up.sh`, `scripts/proxy_down.sh`, `scripts/db_start.sh`, `scripts/db_stop.sh`, `scripts/deploy.sh` y `scripts/smoke_cloud.sh`. Este paso escribe la infraestructura como codigo y la aplica.

**Prerrequisitos HUMAN CHECK (§10 y §20.1; el constructor NO los inventa):** proyecto GCP nuevo con facturacion; `gcloud auth login` y `gcloud auth application-default login`; `gcloud config get-value project` imprime el id del proyecto nuevo y `GCP_PROJECT_ID`/`GCP_REGION` estan en `.env`; las APIs `serviceusage.googleapis.com` y `cloudresourcemanager.googleapis.com` habilitadas a mano (Terraform necesita esas dos para habilitar el resto); la organizacion no bloquea IP publica en Cloud SQL (politica `constraints/sql.restrictPublicIp`, nombre UNVERIFIED); `./tools/bin/cloud-sql-proxy.exe --version` sale 0 en el equipo corporativo (AppLocker).

Terraform (`./tools/bin/terraform.exe` via `bash scripts/tf.sh <init|validate|fmt|plan|apply|output>`; estado LOCAL en `infra/terraform/terraform.tfstate`, ignorado por git; `hashicorp/google` 8.9.0, `hashicorp/random` sin version verificada → "verify before install"): `versions.tf` (`required_version`, proveedores), `variables.tf` (`project_id`, `region` default `us-central1`, `db_tier` default `db-g1-small`, `db_high_availability` default `false`), `apis.tf` (`google_project_service` para run, sqladmin, cloudbuild, artifactregistry, secretmanager, pubsub, cloudscheduler, iam, serviceusage y cloudresourcemanager, todos con sufijo `.googleapis.com`), `artifact.tf` (repositorio Docker `lockus`), `sql.tf` (instancia PostgreSQL 18 `lockus-db`, edicion Enterprise, `db_tier` con respaldo documentado: si el tier compartido no admite PG18, usar el custom mas pequeno soportado; **IP publica habilitada con `authorized_networks` VACIO** —el acceso es solo via Auth Proxy con IAM—, HA solo si `db_high_availability` (default `false`), `deletion_protection = true`, backups automaticos y recuperacion a un punto en el tiempo (PITR) activos; bases `lockus` y `lockus_test`; usuario `lockus_app` con `random_password` alfanumerica), `secrets.tf` (secreto `lockus-db-password` con la contrasena generada; permisos `roles/secretmanager.secretAccessor`, `roles/cloudsql.client` y `roles/run.builder` para la cuenta de servicio de Compute por defecto —el primer despliegue falla si falta `run.builder` y tarda minutos en propagar—), `pubsub.tf` (topics `lockus-inbound-events`, `lockus-outbound-events`, `lockus-inbound-raw`, `lockus-dlq`), `run.tf` (4 `google_cloud_run_v2_service` llamados `lockus-<servicio>` con `scaling.max_instance_count` y `max_instance_request_concurrency` leidos de `infra/connection_budget.json` via `jsondecode(file(...))`, imagen inicial publica de ejemplo, acceso privado (sin `allUsers`) y `lifecycle { ignore_changes }` sobre imagen y variables que fija `deploy.sh`) y `outputs.tf` (`cloudsql_instance_connection_name`, `artifact_repo`, URLs). `bash scripts/tf.sh apply` termina escribiendo `CLOUDSQL_INSTANCE_CONNECTION_NAME` en `.env` con `sed` (nadie lee `.env`). El Scheduler, las alertas y el presupuesto GCP llegan en el paso 17.

Pruebas (`tests/infra/`): `test_terraform_static.py` revisa con texto y regex (sin parser HCL) cada propiedad de los criterios; `test_scripts_static.py` lee `scripts/*.sh` y exige que no contengan `docker`, que `db_stop.sh` use `--activation-policy=NEVER` y `db_start.sh` `--activation-policy=ALWAYS`; `test_db_reachable.py` se conecta con `TEST_DATABASE_URL` (marcado `db`) y comprueba `server_version_num >= 180000` y que `current_database()` termine en `_test`.

**Files**
- `infra/terraform/**` — nuevo: `versions.tf`, `variables.tf`, `apis.tf`, `artifact.tf`, `sql.tf`, `secrets.tf`, `pubsub.tf`, `run.tf`, `outputs.tf`
- `tests/infra/**` — nuevo: `test_terraform_static.py`, `test_scripts_static.py`, `test_db_reachable.py`

**Acceptance**

Copiado de `acceptance` en `tasks.json` (identico salvo el enfasis). Cada criterio lo decide un comando de abajo, en esta maquina, durante la construccion.

1. **WHEN** `bash scripts/tf.sh init`, `bash scripts/tf.sh fmt` and `bash scripts/tf.sh validate` run **THE SYSTEM SHALL** exit 0 on each.
2. **WHEN** `tests/infra/test_terraform_static.py` scans `infra/terraform` with text and regex checks **THE SYSTEM SHALL** find four Cloud Run services with an explicit `max_instance_count` taken from `infra/connection_budget.json`, the Artifact Registry repository `lockus`, a Cloud SQL instance with the databases `lockus` and `lockus_test`, an empty authorized-networks list, `deletion_protection` enabled with automated backups and point-in-time recovery, the secret `lockus-db-password`, the four Pub/Sub topics including the DLQ, and no secret literal.
3. **WHEN** `tests/infra/test_scripts_static.py` scans `scripts` **THE SYSTEM SHALL** find no `docker` command, `--activation-policy=NEVER` in `db_stop.sh` and `--activation-policy=ALWAYS` in `db_start.sh`.
4. **WHEN** `bash scripts/tf.sh apply` completes with the HUMAN CHECK prerequisites met **THE SYSTEM SHALL** exit 0 and `bash scripts/tf.sh output` SHALL print `cloudsql_instance_connection_name`.
5. **WHEN** `bash scripts/proxy_up.sh` runs **THE SYSTEM SHALL** exit 0 with the proxy listening on 127.0.0.1 port 54329, and `tests/infra/test_db_reachable.py` SHALL pass against the `_test` database of PostgreSQL 18.

**Verify** — cada comando, en orden, desde la raiz del proyecto. Cada uno sale 0 cuando la tarea es correcta; que el ultimo salga 0 la completa.

```bash
bash scripts/tf.sh init
bash scripts/tf.sh fmt
bash scripts/tf.sh validate
uv run pytest tests/infra/test_terraform_static.py
uv run pytest tests/infra/test_scripts_static.py
bash scripts/tf.sh apply
bash scripts/tf.sh output | grep -q cloudsql_instance_connection_name
bash scripts/proxy_up.sh
uv run pytest tests/infra/test_db_reachable.py
uv run ruff check .
uv run ruff format --check .
uv run mypy src
```

Estas lineas son el arreglo `verify` de `tasks.json`, copiadas con su envoltura de codigos de salida intacta (`status=0; cmd || status=$?; test "$status" -eq N`): no las desenvuelvas.

**Checkpoint**

```bash
git add -A && git commit -m "E1-T3: Crear infra en GCP con Terraform y proxy"
git tag step-03-infra
git ls-files --error-unmatch infra/terraform/versions.tf
```

Ejecuta ambos tras el ultimo `Verify` en verde y antes de la tarea siguiente. El tag es el destino de rollback (`git reset --hard` a este tag si la siguiente tarea falla). Copia el `checkpoint` de `tasks.json`; si falta, detente y reporta.

### `E1-T4` — Crear Dockerfile y primer despliegue a Cloud Run

**Depends on:** `E1-T3` · **Priority:** p0 — metadata para recortes de alcance, no un orden de ejecucion

**Paso 4 — Dockerfile unico y primer despliegue a Cloud Run.** Primer despliegue real del esqueleto, justo despues de tener servicios que arrancan: el Dockerfile y los scripts de despliegue se prueban contra Cloud Build y Cloud Run desde el primer dia, no al final. Los servicios son privados; el humo usa tokens de identidad de gcloud.

Detalle de implementacion (lo que el paso exige construir):

`Dockerfile` (imagen unica para los 4 servicios, construida por **Cloud Build** con `gcloud builds submit`; no hay Docker local): etapa `web` `FROM node:24-slim` con `RUN corepack enable` (usa el campo `packageManager` `pnpm@12.15.0` de `package.json`) y luego `pnpm install --frozen-lockfile` y, solo si existe `frontend/src/main.tsx` (el panel aparece en el paso 13), `pnpm --filter lockus-web build` (si no, crea un `frontend/dist` vacio para que el `COPY` de la etapa final funcione); etapa `build` `FROM python:3.14-slim-trixie` con `uv` copiado de `ghcr.io/astral-sh/uv:0.13.6`: `COPY pyproject.toml uv.lock` → `uv sync --frozen --no-dev --no-install-project` → `COPY src/` → `uv sync --frozen --no-dev --no-editable` (venv en `/app/.venv`); etapa final `FROM python:3.14-slim-trixie` que copia `.venv` a `/app/.venv`, `alembic.ini`, `migrations/` y `frontend/dist` a `/app/static`, y fija `STATIC_DIR=/app/static`, `PYTHONUNBUFFERED=1`, `ENV PATH=/app/.venv/bin:$PATH`, `USER` no root, `EXPOSE 8080`, `ENV PORT=8080` y `ENTRYPOINT ["lockus","serve","--host","0.0.0.0"]`. El servicio se elige con `LOCKUS_SERVICE`. Un solo contenedor por instancia, sin gunicorn. Cloud Build sube el arbol respetando `.gitignore` (por eso `.env`, `credential_whatsapp.env`, `tools/`, `blueprints/` y `node_modules/` no viajan).

`bash scripts/deploy.sh` (emitido en §19.6) ejecuta `gcloud builds submit --tag <region>-docker.pkg.dev/<proyecto>/lockus/lockus:latest .` y, por cada servicio, `gcloud run deploy lockus-<servicio> --image ... --max-instances/--concurrency` (valores de `infra/connection_budget.json`) `--no-allow-unauthenticated --add-cloudsql-instances ... --set-env-vars ENVIRONMENT=cloud,... --set-secrets DB_PASSWORD=lockus-db-password:latest`. `bash scripts/smoke_cloud.sh` obtiene la URL de cada servicio con `gcloud run services describe`, llama a `/healthz` con `gcloud auth print-identity-token` (solo para esta verificacion) y exige el JSON del servicio. Sintaxis exacta de flags de `gcloud builds submit` / `gcloud run deploy`: UNVERIFIED — verify before install contra `gcloud ... --help`. Si el primer despliegue falla por permisos, falta `roles/run.builder` de la cuenta de servicio de Compute (HUMAN CHECK, §20.1); tarda minutos en propagar.

`tests/infra/test_dockerfile_static.py` lee `Dockerfile` con texto y regex (sin parser) y exige cada propiedad del criterio 1.

**Files**
- `Dockerfile` — nuevo: imagen unica multi-etapa para los 4 servicios; la construye Cloud Build, nunca Docker local
- `tests/infra/**` — nuevo: `test_dockerfile_static.py`

**Acceptance**

Copiado de `acceptance` en `tasks.json` (identico salvo el enfasis). Cada criterio lo decide un comando de abajo, en esta maquina, durante la construccion.

1. **WHEN** `tests/infra/test_dockerfile_static.py` scans `Dockerfile` **THE SYSTEM SHALL** find the three stages (node:24-slim with `corepack enable` that builds the panel only when `frontend/src/main.tsx` exists, a python:3.14-slim-trixie build stage with the two `uv sync` calls, and a python:3.14-slim-trixie final stage with `/app/.venv`, `ENV PATH`, a non-root `USER` and `ENTRYPOINT ["lockus","serve","--host","0.0.0.0"]`) and no credential literal.
2. **WHEN** `bash scripts/deploy.sh` runs **THE SYSTEM SHALL** build the image with Cloud Build, deploy `lockus-platform-api`, `lockus-integration-ingress`, `lockus-event-worker` and `lockus-messaging-worker` to Cloud Run with the `max_instances` of `infra/connection_budget.json`, and exit 0.
3. **WHEN** `bash scripts/smoke_cloud.sh` runs **THE SYSTEM SHALL** call each deployed private service with an identity token, receive 200 from `/healthz` with its own service name, and exit 0.

**Verify** — cada comando, en orden, desde la raiz del proyecto. Cada uno sale 0 cuando la tarea es correcta; que el ultimo salga 0 la completa.

```bash
uv run pytest tests/infra/test_dockerfile_static.py
bash scripts/deploy.sh
bash scripts/smoke_cloud.sh
uv run ruff check .
uv run ruff format --check .
uv run mypy src
```

Estas lineas son el arreglo `verify` de `tasks.json`, copiadas con su envoltura de codigos de salida intacta (`status=0; cmd || status=$?; test "$status" -eq N`): no las desenvuelvas.

**Checkpoint**

```bash
git add -A && git commit -m "E1-T4: Crear Dockerfile y primer despliegue a Cloud Run"
git tag step-04-first-deploy
git ls-files --error-unmatch Dockerfile
```

Ejecuta ambos tras el ultimo `Verify` en verde y antes de la tarea siguiente. El tag es el destino de rollback (`git reset --hard` a este tag si la siguiente tarea falla). Copia el `checkpoint` de `tasks.json`; si falta, detente y reporta.

### `E1-T5` — Crear base Alembic, tablas del nucleo y presupuesto

**Depends on:** `E1-T4` · **Priority:** p0 — metadata para recortes de alcance, no un orden de ejecucion

**Paso 5 — Base de datos base: Alembic, presupuesto de conexiones y tablas del nucleo.** Alembic es la unica fuente del esquema: modelos → `alembic revision --autogenerate` → ajustes manuales solo en la revision recien creada (triggers, extensiones). El presupuesto de conexiones es codigo y prueba: `infra/connection_budget.json` es la fuente unica de Terraform y de `evaluate()`. `env.py` carga `.env` via `Settings`, por eso `alembic` funciona desde cualquier shell.

Detalle de implementacion (lo que el paso exige construir):

Esquema: las 7 tablas del nucleo de §4 (`tenants`, `users`, `sessions`, `login_attempts`, `audit_log`, `system_settings`, `break_glass_grants`) como modelos SQLAlchemy 2 (`Mapped[...]`) en `db/models/core.py`; la unica fuente del esquema es Alembic (jamas `create_all`). `migrations/env.py` obtiene la URL de `get_settings().DATABASE_URL` (cargador del `.env` dentro de la propia config de la herramienta, §19.6) y, si `config.attributes["url"]` existe (pruebas), usa esa; `include_object` ignora particiones hijas (`relispartition`) y `alembic_version`; `compare_type=True`. `src/lockus/db/models/__init__.py` importa TODOS los modulos del paquete con `pkgutil.iter_modules` (asi el autogenerate ve cualquier modelo nuevo que los pasos 7-16 agreguen dentro de `db/models/`); `tests/db/test_migrations.py` incluye una prueba de descubrimiento: un modulo ficticio colocado en un paquete temporal es importado por la misma funcion `import_submodules`.

La revision se crea con `uv run alembic revision --autogenerate -m "core tables"` (el nombre de archivo lo pone la herramienta; no lo inventes) y en ESA revision recien generada se anaden a mano: `CREATE EXTENSION IF NOT EXISTS btree_gist`; las funciones `forbid_update_delete()` (siempre lanza `restrict_violation`, SQLSTATE 23001, mensaje `<tabla> es append-only`) y `forbid_update_delete_unless_purge()` (igual, salvo que `current_setting('lockus.allow_purge', true) = 'on'`); el trigger `BEFORE UPDATE OR DELETE` de `audit_log` con la primera; los CHECK y los indices parciales/funcionales de §4 si el autogenerate no los emitio. Las revisiones posteriores se crean igual y solo se editan mientras son la mas reciente.

`connection_budget.py` lee `infra/connection_budget.json` (emitido en §19.6) y expone `evaluate(config) -> BudgetReport(total, allowed, per_service)` con `allowed = floor(ratio * max_connections) - reserve`, `total = Σ max_instances × pool_size_max`, y lanza `ConnectionBudgetExceeded` si `total > allowed` o si algun servicio declara `concurrency > 4 × pool_size_max`. `engine.py` construye el engine sincrono (`create_engine` con psycopg3, `pool_size=DB_POOL_SIZE_MAX`, `max_overflow=0`, `pool_timeout=DB_POOL_TIMEOUT_SECONDS`, `pool_pre_ping=True`); si `CLOUDSQL_INSTANCE_CONNECTION_NAME` existe (Cloud Run) la URL se arma con el socket `host=/cloudsql/<nombre>` y `DB_USER`, `DB_PASSWORD`, `DB_NAME`; si no, se usa `DATABASE_URL` (proxy local `127.0.0.1:54329` o servicio de CI). El presupuesto de conexiones (`infra/connection_budget.json`) es el de la instancia unica: tier `db-g1-small` con 50 conexiones, permitido `floor(0.7 × 50) − 10 = 25` y total `Σ max_instances × pool_size_max = 18` (2×3 + 2×3 + 1×3 + 1×3); `deploy.sh` fija `DB_POOL_SIZE_MAX` de cada servicio con su `pool_size_max` del JSON. `/readyz` pasa a usar ese engine y devuelve 503 `migrations_pending` si `alembic_version` no es el head. `migrations/env.py` llama a `logging.config.fileConfig(config.config_file_name, disable_existing_loggers=False)` (secciones de logging en `alembic.ini`).

**Files**
- `src/lockus/db/**` — nuevo: `__init__.py`, `base.py`, `engine.py`, `session.py`, `connection_budget.py`, `models/__init__.py` (descubre los modulos de modelos), `models/core.py`
- `migrations/env.py` — nuevo: entorno Alembic (carga `Settings`, `include_object`) + la revision que emite `uv run alembic revision --autogenerate -m "core tables"` en `migrations/versions/`
- `src/lockus/services/app_factory.py` — editar: `/readyz` usa el pool y comprueba que `alembic_version` coincide con el head
- `tests/db/**` — nuevo: `test_core_schema.py`, `test_append_only.py`, `test_connection_budget.py`, `test_migrations.py`

**Acceptance**

Copiado de `acceptance` en `tasks.json` (identico salvo el enfasis). Cada criterio lo decide un comando de abajo, en esta maquina, durante la construccion.

1. **WHEN** `uv run alembic upgrade head` runs on an empty database **THE SYSTEM SHALL** exit 0 and create `tenants`, `users`, `sessions`, `login_attempts`, `audit_log`, `system_settings` and `break_glass_grants`.
2. **WHEN** `uv run alembic upgrade head` runs a second time **THE SYSTEM SHALL** exit 0 and `uv run alembic check` SHALL report no schema drift.
3. **WHEN** an `UPDATE` or `DELETE` is issued on `audit_log` **THE SYSTEM SHALL** fail with SQLSTATE `23001` and leave the row unchanged.
4. **WHEN** a `users` row has `role='admin'` with `tenant_id` NULL, or `role='super_admin'` with a `tenant_id`, **THE SYSTEM SHALL** reject the insert with SQLSTATE `23514`.
5. **WHEN** a new module is placed inside a package scanned by `import_submodules` **THE SYSTEM SHALL** import it without editing `db/models/__init__.py`.
6. **WHEN** `evaluate()` reads the committed `infra/connection_budget.json` **THE SYSTEM SHALL** report a total not greater than the allowed budget, and WHEN a copy raises a service's `max_instances` until the total exceeds it THE SYSTEM SHALL raise `ConnectionBudgetExceeded`.

**Verify** — cada comando, en orden, desde la raiz del proyecto. Cada uno sale 0 cuando la tarea es correcta; que el ultimo salga 0 la completa.

```bash
bash scripts/proxy_up.sh
uv run alembic upgrade head
uv run alembic upgrade head
uv run alembic check
uv run pytest tests/db
uv run pytest tests/test_app_factory.py
uv run ruff check .
uv run ruff format --check .
uv run mypy src
```

Estas lineas son el arreglo `verify` de `tasks.json`, copiadas con su envoltura de codigos de salida intacta (`status=0; cmd || status=$?; test "$status" -eq N`): no las desenvuelvas.

**Checkpoint**

```bash
git add -A && git commit -m "E1-T5: Crear base Alembic, tablas del nucleo y presupuesto"
git tag step-05-db-core
git ls-files --error-unmatch migrations/env.py
```

Ejecuta ambos tras el ultimo `Verify` en verde y antes de la tarea siguiente. El tag es el destino de rollback (`git reset --hard` a este tag si la siguiente tarea falla). Copia el `checkpoint` de `tasks.json`; si falta, detente y reporta.

### `E1-T6` — Crear autenticacion, RBAC y break-glass

**Depends on:** `E1-T5` · **Priority:** p0 — metadata para recortes de alcance, no un orden de ejecucion

**Paso 6 — Autenticacion, RBAC y break-glass.** Las reglas de acceso viven en dependencias de FastAPI y en servicios sin imports de FastAPI. Nunca confies en el cliente: el tenant sale de la sesion (o del grant break-glass), no de un parametro. El super_admin no tiene tenant_id y no lee contenido sin grant. Usa los helpers de `tests/support/` en todas las pruebas posteriores.

Detalle de implementacion (lo que el paso exige construir):

Contrato completo en §5 (rutas `auth`, `users`, `tenants`, `break-glass`) y §8 (flujos, matriz de roles, sesiones). Reglas que el codigo debe cumplir literalmente:

- Contrasenas con `argon2.PasswordHasher()` (argon2id, parametros por defecto de la libreria), minimo 12 caracteres; `check_needs_rehash` en cada login correcto. Login desconocido: se verifica un hash ficticio para igualar tiempos y se responde el mismo 401 `invalid_credentials`.
- Sesion: token `secrets.token_urlsafe(32)`; en BD solo `sha256` (columna `token_hash`). Cookie `lockus_session` (`HttpOnly`, `Secure` segun `COOKIE_SECURE`, `SameSite=Lax`, `Path=/`) y cookie legible `lockus_csrf` (doble envio: toda mutacion exige header `X-CSRF-Token` igual a la cookie, si no 403 `csrf_failed`). Expira por inactividad (`SESSION_IDLE_MINUTES`) y por tope absoluto (`SESSION_ABSOLUTE_HOURS`); logout y revocacion administrativa ponen `revoked_at`.
- Throttling con `login_attempts`: tras `LOGIN_MAX_FAILURES` fallos del mismo email en `LOGIN_WINDOW_SECONDS` (o 20 fallos de la misma IP en la misma ventana) el siguiente intento responde 429 `too_many_attempts` con `Retry-After`, aun con contrasena correcta.
- Descubrimiento de rutas: `src/lockus/api/router.py` incluye el `router` de cada modulo `lockus.api.v1.*` con `pkgutil.iter_modules`; los pasos 7-15 solo agregan modulos en `api/v1/` (una prueba en `tests/auth/` coloca un modulo ficticio en un paquete temporal y comprueba que `include_discovered` lo monta).
- RBAC server-side por dependencia: `require_role(...)`; un rol insuficiente responde 403 `forbidden` y escribe `audit_log` con `action='authz.denied'`. Contexto de tenant: usuarios de tenant usan el suyo (se ignora `X-Tenant-Id`); un `super_admin` sin `break_glass_grants` activo para el tenant del header `X-Tenant-Id` recibe 403 `break_glass_required`; con grant vigente (motivo de al menos 10 caracteres, caducidad maxima 60 minutos) pasa y cada peticion queda en `audit_log`. Los admins del tenant ven los grants (`GET /api/v1/break-glass`).
- Prueba `tests/auth/test_bootstrap_super_admin.py`: ejecuta `bootstrap-super-admin` DOS veces con las variables `BOOTSTRAP_SUPER_ADMIN_*` de prueba, exige que ambas salgan 0, que exista un solo super_admin y que la contrasena no aparezca en stdout ni stderr.
- `lockus bootstrap-super-admin` lee `BOOTSTRAP_SUPER_ADMIN_EMAIL`/`BOOTSTRAP_SUPER_ADMIN_PASSWORD`, crea el super_admin si no existe (segunda ejecucion sale 0 sin cambios) y nunca imprime la contrasena.

Pruebas: `tests/auth/conftest.py` monta la app de `platform_api` sobre `lockus_test` (`clean_db`) con un router de sonda de prueba que usa `tenant_context`; `tests/support/factories.py` crea tenants/usuarios; `tests/support/client.py` crea el cliente `httpx2` con base `https://test` y maneja cookies + CSRF.

**Files**
- `src/lockus/security/**` — nuevo: `passwords.py` (argon2id), `sessions.py`, `csrf.py`, `throttle.py`, `rbac.py`
- `src/lockus/domain/{__init__.py,accounts/**}` — nuevo: paquete `domain` y servicios de usuarios, tenants y break-glass (sin imports de FastAPI)
- `src/lockus/api/**` — nuevo: `deps.py`, `router.py`, `v1/auth.py`, `v1/users.py`, `v1/tenants.py` (incluye `GET /tenants/current` y `PATCH /tenants/current/test-mode`), `v1/break_glass.py`; montaje en `platform_api`
- `src/lockus/commands/bootstrap_super_admin.py` — nuevo: `lockus bootstrap-super-admin` (idempotente)
- `tests/{auth,support}/**` — nuevo: `tests/auth/` (`test_login_sessions.py`, `test_csrf_throttle.py`, `test_rbac_breakglass.py`, `test_router_discovery.py`, `conftest.py`) y helpers `tests/support/factories.py` y `tests/support/client.py` (`tests/support/__init__.py` ya existe: lo emite §19.6, no este paso), `tests/auth/test_bootstrap_super_admin.py` (importados como `from tests.support.factories import ...`)

**Acceptance**

Copiado de `acceptance` en `tasks.json` (identico salvo el enfasis). Cada criterio lo decide un comando de abajo, en esta maquina, durante la construccion.

1. **WHEN** `POST /api/v1/auth/login` receives valid credentials **THE SYSTEM SHALL** return 200, set `lockus_session` with `HttpOnly`, `Secure` and `SameSite=Lax` plus a readable `lockus_csrf` cookie, and persist only the sha256 hash of the session token.
2. **WHEN** an authenticated mutation omits or mismatches the `X-CSRF-Token` header **THE SYSTEM SHALL** return 403 with `code` `csrf_failed` and change nothing.
3. **WHEN** `LOGIN_MAX_FAILURES` failed logins for one email occur within `LOGIN_WINDOW_SECONDS` **THE SYSTEM SHALL** answer the next attempt with 429, a `Retry-After` header and `code` `too_many_attempts` even if the password is correct.
4. **WHEN** a `viewer` calls `POST /api/v1/users` **THE SYSTEM SHALL** return 403 `forbidden` and write an `audit_log` row with `action='authz.denied'`.
5. **WHEN** a `super_admin` requests a tenant resource without an active break-glass grant **THE SYSTEM SHALL** return 403 `break_glass_required`, and WHEN a grant exists (reason of at least 10 characters, at most 60 minutes) THE SYSTEM SHALL allow it and write an `audit_log` row per request until `expires_at`.
6. **WHEN** a session is logged out or revoked **THE SYSTEM SHALL** answer `GET /api/v1/auth/me` with that token as 401.

**Verify** — cada comando, en orden, desde la raiz del proyecto. Cada uno sale 0 cuando la tarea es correcta; que el ultimo salga 0 la completa.

```bash
bash scripts/proxy_up.sh
uv run alembic upgrade head
uv run pytest tests/auth
uv run lockus --help | grep -q bootstrap-super-admin
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run mypy src
```

Estas lineas son el arreglo `verify` de `tasks.json`, copiadas con su envoltura de codigos de salida intacta (`status=0; cmd || status=$?; test "$status" -eq N`): no las desenvuelvas.

**Checkpoint**

```bash
git add -A && git commit -m "E1-T6: Crear autenticacion, RBAC y break-glass"
git tag step-06-auth-rbac
git ls-files --error-unmatch src/lockus/security/passwords.py
```

Ejecuta ambos tras el ultimo `Verify` en verde y antes de la tarea siguiente. El tag es el destino de rollback (`git reset --hard` a este tag si la siguiente tarea falla). Copia el `checkpoint` de `tasks.json`; si falta, detente y reporta.

### `E1-T7` — Crear dominio de clientes, consentimiento y unidades

**Depends on:** `E1-T6` · **Priority:** p0 — metadata para recortes de alcance, no un orden de ejecucion

**Paso 7 — Dominio de clientes, contactos, consentimiento, unidades y accesos.** Dominio sin FastAPI en `domain/clients`, routers delgados en `api/v1`. El aislamiento por tenant se prueba por ruta (404) y por BD (FK compuestas). El consentimiento es un historico inmutable; el estado vigente es el ultimo registro. Las tablas de Wialon se crean ahora porque `units` es parte de este dominio.

Detalle de implementacion (lo que el paso exige construir):

Tablas (definidas en §4): `customers`, `contacts`, `customer_contacts`, `consent_records`, `unit_access_grants`, `wialon_integrations`, `wialon_accounts`, `wialon_resources`, `units`, `unit_customer_assignments`. Las 4 de Wialon se crean aqui (el adaptador llega en el paso 9) porque `units` y sus asignaciones son parte del dominio de clientes. En la revision recien generada: `EXCLUDE USING gist (tenant_id WITH =, unit_id WITH =, tstzrange(valid_from, valid_to, '[)') WITH &&)` en `unit_customer_assignments`, y el trigger `forbid_update_delete()` en `consent_records` (historico).

Reglas de negocio (el codigo y las pruebas las hacen cumplir):
- Telefono: `^\+[1-9][0-9]{7,14}$` (E.164) o 422 `validation_error`; unico por tenant (409 `conflict` si se repite).
- Consentimiento: `consent_records` solo se inserta (opt_in/opt_out con `source` ∈ {`web_form`,`whatsapp_reply`,`admin_import`,`customer_contract`}, `evidence`, `occurred_at`); el estado vigente es el ultimo registro por contacto; se expone `GET /api/v1/contacts/{id}/consents` con el historico.
- Asignacion de unidad: una unidad solo pertenece a un customer a la vez; solapes → 409 `conflict` (SQLSTATE 23P01 mapeado). Cerrar una asignacion fija `valid_to`.
- Grants (`unit_access_grants`): solo si el contacto esta vinculado (`customer_contacts`) al customer que tiene asignada la unidad en ese momento; si no, 422 `unit_not_owned_by_customer`. Revocar fija `revoked_at`; vigencia opcional `valid_until`.
- Aislamiento: todas las consultas pasan por `TenantContext`; un id de otro tenant responde 404 (no 403). Las FK compuestas `(tenant_id, id)` impiden cruces a nivel BD.
- Enmascarado: `viewer` recibe telefonos con `mask_phone`; `admin` y `operator` los ven completos (§8).
- Listados con paginacion por cursor (§5).

Las pruebas incluyen una prueba parametrizada que recorre TODAS las rutas del paso con ids del otro tenant y exige 404, y una prueba de BD que intenta insertar un `customer_contacts` con customer y contact de tenants distintos (SQLSTATE 23503).

**Files**
- `src/lockus/db/**` — editar: `models/customers.py`, `models/wialon.py` (tablas del paso) + la revision que emite `uv run alembic revision --autogenerate -m "clients and units"` en `migrations/versions/` (con EXCLUDE gist y trigger append-only de consentimientos)
- `src/lockus/domain/clients/**` — nuevo: servicios de customers, contacts, consents, units, assignments, access grants (sin FastAPI)
- `src/lockus/api/v1/**` — nuevo: `customers.py`, `contacts.py`, `consents.py`, `units.py`, `access_grants.py`
- `tests/clients/**` — nuevo: `test_customers_api.py`, `test_contacts_consent.py`, `test_units_assignments.py`, `test_tenant_isolation.py`, `test_schema_clients.py`

**Acceptance**

Copiado de `acceptance` en `tasks.json` (identico salvo el enfasis). Cada criterio lo decide un comando de abajo, en esta maquina, durante la construccion.

1. **WHEN** an admin of tenant B requests any customer, contact, unit, assignment or grant id that belongs to tenant A **THE SYSTEM SHALL** return 404 on every route of this step.
2. **WHEN** a contact is created with a phone that does not match `^\+[1-9][0-9]{7,14}$` **THE SYSTEM SHALL** return 422 `validation_error`, and WHEN the same phone is created twice in one tenant THE SYSTEM SHALL return 409 `conflict`.
3. **WHEN** an `opt_in` and later an `opt_out` consent are recorded for a contact **THE SYSTEM SHALL** report the `opt_out` as current while keeping both rows, and an `UPDATE` or `DELETE` on `consent_records` SHALL fail with SQLSTATE `23001`.
4. **WHEN** a second assignment overlaps in time with an existing assignment of the same unit **THE SYSTEM SHALL** return 409 `conflict` (EXCLUDE violation 23P01) and keep one open assignment.
5. **WHEN** a `customer_contacts` row joins a customer and a contact of different tenants **THE SYSTEM SHALL** reject it at the database with SQLSTATE `23503`.
6. **WHEN** an access grant is requested for a contact not linked to the customer that currently owns the unit **THE SYSTEM SHALL** return 422 `unit_not_owned_by_customer` and create no row.

**Verify** — cada comando, en orden, desde la raiz del proyecto. Cada uno sale 0 cuando la tarea es correcta; que el ultimo salga 0 la completa.

```bash
bash scripts/proxy_up.sh
uv run alembic upgrade head
uv run alembic check
uv run pytest tests/clients
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run mypy src
```

Estas lineas son el arreglo `verify` de `tasks.json`, copiadas con su envoltura de codigos de salida intacta (`status=0; cmd || status=$?; test "$status" -eq N`): no las desenvuelvas.

**Checkpoint**

```bash
git add -A && git commit -m "E1-T7: Crear dominio de clientes, consentimiento y unidades"
git tag step-07-clients-domain
git ls-files --error-unmatch src/lockus/domain/clients
```

Ejecuta ambos tras el ultimo `Verify` en verde y antes de la tarea siguiente. El tag es el destino de rollback (`git reset --hard` a este tag si la siguiente tarea falla). Copia el `checkpoint` de `tasks.json`; si falta, detente y reporta.

### `E1-T8` — Crear cola inbox/outbox, Pub/Sub y barridos

**Depends on:** `E1-T5` · **Priority:** p0 — metadata para recortes de alcance, no un orden de ejecucion

**Paso 8 — Inbox/outbox en Postgres, entrypoints, adaptador Pub/Sub y barridos.** Cola en Postgres con `FOR UPDATE SKIP LOCKED` y `locked_until`; nada de colas en memoria ni workers de larga vida: Cloud Run despierta por Pub/Sub push y Scheduler. `FakePublisher` es el sustituto en local y tests. La autenticacion interna tiene modo compartido para local/test y OIDC para `cloud`.

Detalle de implementacion (lo que el paso exige construir):

Tablas `inbox_events` y `outbox_events` (§4). La cola ES Postgres; Pub/Sub solo despierta a los workers.

- `claim_batch(session, table, limit, lease_seconds)` hace un `UPDATE ... WHERE id IN (SELECT id ... WHERE (status='pending' AND available_at <= now()) OR (status='processing' AND locked_until < now()) ORDER BY available_at FOR UPDATE SKIP LOCKED LIMIT :n) RETURNING *` que pone `status='processing'`, `locked_until = now() + lease`, `attempts = attempts + 1`.
- `enqueue(...)` inserta con `ON CONFLICT (tenant_id, dedupe_key) DO NOTHING` y devuelve el id existente si ya estaba (idempotente).
- `next_delay(attempt)` = `random.uniform(0, min(OUTBOX_BACKOFF_CAP_SECONDS, OUTBOX_BACKOFF_BASE_SECONDS * 2**attempt))` (full jitter), con `random.Random` inyectable para pruebas. `fail(row, error)` reprograma `available_at = now() + next_delay`, o marca `dead` y publica a `PUBSUB_TOPIC_DLQ` al llegar a `OUTBOX_MAX_ATTEMPTS`.
- `Publisher` protocolo con `publish(topic, data: bytes, attributes: dict[str, str]) -> str`; `FakePublisher` guarda mensajes en memoria (tests/local); `GcpPublisher` usa `google-cloud-pubsub` y solo se instancia con `PUBSUB_MODE=gcp`.
- `require_internal_caller`: `INTERNAL_AUTH_MODE=shared_secret` compara `X-Internal-Token` con `INTERNAL_DEV_TOKEN` en tiempo constante; `oidc` descarga (con `httpx2`, en cache) los certificados publicos de Google (`https://www.googleapis.com/oauth2/v1/certs`, URL "verify before install") y verifica el ID token con `google.auth.jwt.decode` (RS256, requiere `cryptography`) contra `INTERNAL_OIDC_AUDIENCE` y `INTERNAL_OIDC_SERVICE_ACCOUNT`. Sin credencial valida: 401 `unauthorized`.
- Registro de barridos: `queue/sweeps.py` expone `SWEEPS: dict[str, Callable]` y el decorador `@sweep("nombre")`; `load_all()` importa con `pkgutil.walk_packages` todo modulo `lockus.*.sweeps` (`queue/sweeps.py`, `db/sweeps.py`, `finops/sweeps.py`, `messaging/sweeps.py`, `ops/sweeps.py`), asi que los pasos posteriores registran sus barridos solo agregando un modulo `sweeps.py` dentro de su propio paquete.
- Rutas internas de event-worker y messaging-worker: `POST /internal/pubsub/push` (cuerpo de push de Pub/Sub; responde 204 y drena un lote) y `POST /internal/sweeps/{name}` con `name` ∈ {`requeue-stale-inbox` (event-worker), `requeue-stale-outbox` (messaging-worker)} registrados en `queue/sweeps.py` (los demas barridos se registran en pasos posteriores) que responde `{"requeued": n}`.
- Los pasos 10 y 11 registran los handlers reales; aqui el registro `HANDLERS` queda vacio y un mensaje sin handler se marca `ignored`.

**Files**
- `src/lockus/queue/**` — nuevo: `claim.py` (SKIP LOCKED), `inbox.py`, `outbox.py`, `backoff.py`, `sweeps.py`, `pubsub/` (protocolo `Publisher`, `FakePublisher`, `GcpPublisher`), `internal_auth.py`
- `src/lockus/services/**` — editar: rutas internas de los workers (`/internal/pubsub/push`, `/internal/sweeps/{name}`) con `require_internal_caller`
- `src/lockus/db/**` — editar: `models/queue.py` (`inbox_events`, `outbox_events`) + la revision que emite `uv run alembic revision --autogenerate -m "inbox outbox"` en `migrations/versions/`
- `tests/queue/**` — nuevo: `test_claim_skip_locked.py`, `test_dedupe_backoff.py`, `test_internal_endpoints.py`, `test_schema_queue.py`

**Acceptance**

Copiado de `acceptance` en `tasks.json` (identico salvo el enfasis). Cada criterio lo decide un comando de abajo, en esta maquina, durante la construccion.

1. **WHEN** two concurrent claimers on separate connections claim from 20 pending `inbox_events` rows **THE SYSTEM SHALL** give them disjoint sets whose union is all 20 rows.
2. **WHEN** the same `(tenant_id, dedupe_key)` is enqueued twice **THE SYSTEM SHALL** keep exactly one row and return the same id both times.
3. **WHEN** a row's `locked_until` is in the past **THE SYSTEM SHALL** let another claimer take it with `attempts` incremented, and WHEN `attempts` reaches `OUTBOX_MAX_ATTEMPTS` THE SYSTEM SHALL mark it `dead` and publish one message to the DLQ topic of the `FakePublisher`.
4. **WHEN** `next_delay` runs with a seeded `random.Random` for attempts 0 to 12 **THE SYSTEM SHALL** return values between 0 and `OUTBOX_BACKOFF_CAP_SECONDS` or `OUTBOX_BACKOFF_BASE_SECONDS` times two to the power of `attempt`, whichever is smaller, inclusive.
5. **WHEN** a `sweeps.py` module with a `@sweep` function is added to a scanned package **THE SYSTEM SHALL** list it in `SWEEPS` after `load_all()` with no edit to `queue/sweeps.py`.
6. **WHEN** `POST /internal/sweeps/requeue-stale-inbox` is called without credentials **THE SYSTEM SHALL** return 401, and with a valid `X-Internal-Token` THE SYSTEM SHALL return 200 with JSON containing the integer `requeued`.

**Verify** — cada comando, en orden, desde la raiz del proyecto. Cada uno sale 0 cuando la tarea es correcta; que el ultimo salga 0 la completa.

```bash
bash scripts/proxy_up.sh
uv run alembic upgrade head
uv run alembic check
uv run pytest tests/queue
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run mypy src
```

Estas lineas son el arreglo `verify` de `tasks.json`, copiadas con su envoltura de codigos de salida intacta (`status=0; cmd || status=$?; test "$status" -eq N`): no las desenvuelvas.

**Checkpoint**

```bash
git add -A && git commit -m "E1-T8: Crear cola inbox/outbox, Pub/Sub y barridos"
git tag step-08-queue-pubsub
git ls-files --error-unmatch src/lockus/queue/claim.py
```

Ejecuta ambos tras el ultimo `Verify` en verde y antes de la tarea siguiente. El tag es el destino de rollback (`git reset --hard` a este tag si la siguiente tarea falla). Copia el `checkpoint` de `tasks.json`; si falta, detente y reporta.

### `E1-T9` — Crear adaptador Wialon de solo lectura y replay

**Depends on:** `E1-T7`, `E1-T8` · **Priority:** p0 — metadata para recortes de alcance, no un orden de ejecucion

**Paso 9 — Adaptador Wialon de solo lectura, descubrimiento, captura y replay.** El cliente es una lista blanca de servicios de lectura detras de un protocolo; el transporte HTTP se inyecta, asi las pruebas jamas tocan la red. El token nunca se guarda: `secret_ref` es el nombre de una variable de entorno. Todo lo no confirmado de Wialon (host, `avl_evts`, formato del push) queda como configuracion y fixtures sinteticas marcadas, a sustituir tras el spike real.

Detalle de implementacion (lo que el paso exige construir):

**Solo lectura (Non-Goal: escribir en Wialon).** `HttpWialonClient` usa `httpx2.Client` con un `transport` inyectable y solo permite estos servicios, definidos en la constante `ALLOWED_SERVICES = {"token/login", "core/search_items", "core/search_item", "core/logout"}`; cualquier otro `svc` lanza `ReadOnlyViolation` antes de hacer la peticion. Peticion: `POST {WIALON_BASE_URL}/wialon/ajax.html` con campos de formulario `svc`, `params` (JSON) y `sid` (ruta habitual de la API, NO verificada). Formato (documentacion de Wialon, leida en la investigacion): `svc=token/login&params={"token":"<token>"}` devuelve `eid`, `host`, `au`; la sesion muere a los 5 minutos sin peticiones (re-login si pasaron mas de 270 s); limites: 10 peticiones simultaneas por sesion (semaforo de 10). **No verificado**: el path/host exacto de la API y los parametros de `avl_evts`; `WIALON_BASE_URL` es configuracion y el spike (HUMAN CHECK, §20.1) los confirma con una cuenta real. Las lecturas idempotentes (login, busquedas) usan reintentos cortos con `tenacity` (3 intentos, `wait_random_exponential`). El token se resuelve con `resolve_secret(integration.secret_ref)` (la referencia es el NOMBRE de una variable de entorno, p. ej. `WIALON_TOKEN_MAIN`; jamas se guarda el token en BD) y nunca aparece en logs ni en `wialon_raw_payloads` (`redact.py` sustituye `token`, `eid`, `sid`, `at` por `[REDACTED]` de forma recursiva).

`discovery.py`: con `core/search_items` para `avl_resource` y `avl_unit` (paginado hasta agotar) hace upsert idempotente por `(integration_id, external_id)` en `wialon_resources`, `units` y `wialon_accounts` (estado `observed`; un admin puede pasarlas a `confirmed`/`ignored`; la jerarquia real de cuentas NO esta confirmada). `sync.py` expone `sync_units(integration_id)` y marca `last_synced_at`. `replay.py`: `replay_raw_payloads(session, integration_id, payload_ids, test_run)` reinyecta cada payload crudo guardado en `inbox_events` (`source='replay'`, `dedupe_key = "replay:" + test_run.id + ":" + payload_id`) para que el pipeline del paso 10 lo procese; registra un `test_runs` con `status`, `started_at`, `finished_at`, `summary` jsonb.

API (§5): `api/v1/wialon_integrations.py` (sin SQL; consultas en `domain/wialon_integrations.py`) expone `GET/POST/PATCH /wialon-integrations` (valida `secret_ref` y `webhook_secret_ref` con `^[A-Z][A-Z0-9_]{2,63}$`, `base_url` https), `POST /wialon-integrations/{id}/discovery` (ejecuta `discovery` + `sync_units`) y `PATCH /wialon-accounts/{id}` (`observed`→`confirmed`/`ignored`, vincular customer); solo rol `A`; el token nunca aparece en una respuesta.

`lockus wialon-spike --integration <id> [--fake]` ejecuta login + discovery y guarda cada respuesta en `wialon_raw_payloads` (sha256, tamaño, `payload` jsonb ya redactado, `kind` ∈ {`discovery`,`push`,`event`}). Con `--fake` usa `FakeWialonClient`, que sirve los datos sinteticos de `src/lockus/integrations/wialon/fake_data.json` (los usa tambien `seed-dev`; el codigo de produccion nunca lee `tests/`). `fake_data.json` y las fixtures de `tests/wialon/fixtures/` son SINTETICAS (llevan `"_synthetic": true`): su estructura es una suposicion razonable, no una captura; reemplazarlas por capturas reales es parte del HUMAN CHECK de Wialon (R1).

**Files**
- `src/lockus/integrations/{__init__.py,wialon/**}` — nuevo: paquete `integrations` y `wialon/` con `client.py` (protocolo `WialonClient`, `HttpWialonClient`, `ReadOnlyViolation`), `fake.py`, `discovery.py`, `sync.py`, `redact.py`, `replay.py`
- `src/lockus/commands/wialon_spike.py` — nuevo: `lockus wialon-spike`
- `src/lockus/db/**` — editar: `models/capture.py` (`wialon_raw_payloads`, `test_numbers`, `test_runs`) + la revision que emite `uv run alembic revision --autogenerate -m "raw payloads and test mode"`
- `src/lockus/{api/v1/wialon_integrations.py,domain/wialon_integrations.py}` — nuevo: rutas `wialon-integrations` y `wialon-accounts` de §5 (CRUD, `POST .../discovery`) y las consultas CRUD en `domain/wialon_integrations.py` (el router no contiene SQL)
- `tests/wialon/**` — nuevo: `test_discovery_sync.py`, `test_http_client.py`, `test_replay_spike.py` y fixtures sinteticas en `tests/wialon/fixtures/`

**Acceptance**

Copiado de `acceptance` en `tasks.json` (identico salvo el enfasis). Cada criterio lo decide un comando de abajo, en esta maquina, durante la construccion.

1. **WHEN** discovery runs against `FakeWialonClient` serving the fixture **THE SYSTEM SHALL** upsert `wialon_resources`, `units` and `wialon_accounts` with `status='observed'`, and a second run SHALL leave the row counts unchanged.
2. **WHEN** `HttpWialonClient` runs against an injected fake transport returning the login fixture **THE SYSTEM SHALL** send `svc=token/login` with a `params` JSON field, read `eid` and `host`, and the captured log output SHALL NOT contain the token value.
3. **WHEN** a search returns more items than one page **THE SYSTEM SHALL** request further pages until exhausted, and WHEN more than 270 seconds pass without a request THE SYSTEM SHALL log in again before the next call.
4. **WHEN** any service outside `ALLOWED_SERVICES` is requested **THE SYSTEM SHALL** raise `ReadOnlyViolation` and perform no HTTP request.
5. **WHEN** `lockus wialon-spike --fake` stores a response **THE SYSTEM SHALL** write a `wialon_raw_payloads` row with its sha256 and size and with every `token`, `eid`, `sid` and `at` value replaced by `[REDACTED]`.
6. **WHEN** `replay_raw_payloads` runs for two stored payloads **THE SYSTEM SHALL** create two `inbox_events` rows with `source='replay'` and one `test_runs` row, and running it again with the same test run SHALL create no further inbox rows.

**Verify** — cada comando, en orden, desde la raiz del proyecto. Cada uno sale 0 cuando la tarea es correcta; que el ultimo salga 0 la completa.

```bash
bash scripts/proxy_up.sh
uv run alembic upgrade head
uv run alembic check
uv run pytest tests/wialon
uv run lockus wialon-spike --help | grep -q -- --fake
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run mypy src
```

Estas lineas son el arreglo `verify` de `tasks.json`, copiadas con su envoltura de codigos de salida intacta (`status=0; cmd || status=$?; test "$status" -eq N`): no las desenvuelvas.

**Checkpoint**

```bash
git add -A && git commit -m "E1-T9: Crear adaptador Wialon de solo lectura y replay"
git tag step-09-wialon-adapter
git ls-files --error-unmatch src/lockus/integrations/wialon/client.py
```

Ejecuta ambos tras el ultimo `Verify` en verde y antes de la tarea siguiente. El tag es el destino de rollback (`git reset --hard` a este tag si la siguiente tarea falla). Copia el `checkpoint` de `tasks.json`; si falta, detente y reporta.

---

## Epic acceptance

La epica esta terminada cuando cada tarea esta `done` **y**:

1. **WHEN** `bash scripts/deploy.sh` y `bash scripts/smoke_cloud.sh` corren contra el proyecto GCP **THE SYSTEM SHALL** desplegar los cuatro servicios en Cloud Run privado y que cada uno conteste `/healthz` con su nombre.
2. **WHEN** un admin del tenant B pide un recurso del tenant A en cualquier ruta del paso 7 **THE SYSTEM SHALL** responder 404, y **WHEN** un `viewer` intenta una mutacion **THE SYSTEM SHALL** responder 403 y escribir `audit_log` `authz.denied`.

```bash
bash scripts/proxy_up.sh
uv run alembic upgrade head
uv run alembic check
uv run ruff check . && uv run ruff format --check . && uv run mypy src
uv run pytest
bash scripts/deploy.sh && bash scripts/smoke_cloud.sh
```

Ejecutalo desde la raiz del proyecto. Ambos criterios los deciden estos comandos y las pruebas de las tareas; ninguno espera a una persona ni a un servicio externo.

## Pitfalls

- **Prerrequisitos de GCP** — proyecto NUEVO y aislado (nunca `flora-471805`), `gcloud auth login` y `gcloud auth application-default login`, APIs `serviceusage` y `cloudresourcemanager` habilitadas a mano, y sin politica de organizacion que bloquee IP publica en Cloud SQL (HUMAN CHECK, §20.1). Si falta uno, detente y reporta; no inventes credenciales.
- **Primer despliegue** — puede fallar por `roles/run.builder` de la cuenta de servicio de Compute (Terraform lo concede; la propagacion tarda minutos): reintenta antes de depurar.
- **Costo y disponibilidad** — la Cloud SQL cobra mientras esta encendida, pero es la UNICA base de datos: `bash scripts/db_stop.sh` tumba TODO el sistema (solo antes del lanzamiento).
- **Pruebas en la nube** — `lockus_test` y `lockus` (datos de la aplicacion) son bases distintas en la misma instancia; las pruebas se niegan a correr si el nombre no termina en `_test`; nunca ejecutes scripts destructivos contra `lockus`.
- **Argumentos con `/` inicial** — Git Bash los reescribe: `lockus smoke --get clientes`, no `--get /clientes`.
- **Particiones** — `gps_events` y `outbound_messages` no aceptan filas fuera de las particiones existentes (paso 10); en pruebas usa fechas relativas a `now()` o llama a `ensure_partitions`. No crees una particion DEFAULT.
- **`alembic check` y objetos que Alembic no modela** (EXCLUDE, triggers, particiones hijas) — `include_object` en `env.py` debe ignorar particiones y no reportar deriva falsa.
- **Secretos** — `WIALON_TOKEN_MAIN` y similares son nombres de variables de entorno; nunca los guardes en tablas ni logs. La contrasena de la BD solo vive en Secret Manager y en tu `.env` local.
- **Bundle dentro del proyecto** — `blueprints/` y `tools/` estan excluidos de ruff, mypy, pytest y git; no los recorras con scripts.

## Before moving on

- [ ] Cada tarea de esta epica esta `done` en `tasks.json` (ninguna `in_progress`).
- [ ] Todos los comandos `verify` de todas las tareas pasaron, no solo el primero.
- [ ] Ningun `verify` se edito ni se omitio porque un archivo no existia.
- [ ] Cada tarea tiene su tag `step-NN-*` (`git tag -l 'step-*'`).
- [ ] El comando Gate pasa limpio desde la raiz del proyecto.
- [ ] Cada contrato «Produced» existe con la firma indicada.
- [ ] Ningun archivo fuera del subarbol fue modificado.
- [ ] `.env.example` actualizado si la epica agrego una variable (esta epica no agrega variables nuevas: todas ya estan en `.env.example`).
- [ ] Un commit por tarea, con el id de la tarea como prefijo, seguido de su tag.
