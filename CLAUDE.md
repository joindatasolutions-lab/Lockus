# Agent Codex

Quiero dejar por escrito, en el CLAUDE.md de este proyecto, cómo repartes el
trabajo entre tú y Codex. Así no tengo que recordártelo en cada sesión nueva.

Antes de escribir una sola línea:

1. Busca si ya existe un archivo CLAUDE.md en la raíz del proyecto. Si existe,
   léelo completo.
2. Dime en una línea qué secciones tiene hoy, para que yo sepa qué había.
3. Si ya hay una sección sobre Codex o sobre repartir tareas, no la dupliques:
   muéstrame qué dice y propón cómo la reemplazas. Espera mi respuesta.

Si no hay nada de eso, agrega al final del archivo una sección nueva titulada
"Reparto con Codex". No toques, no reordenes ni resumas nada de lo que ya está
escrito arriba. La sección tiene que dejar claras estas cuatro cosas:

- Que tú te quedas con entender el problema, planear, decidir la arquitectura y
  revisar lo que vuelve.
- Que la construcción repetitiva, los refactors grandes y los errores atorados
  se le pasan a Codex, y que ese pase lo haces tú con el subagente codex-rescue,
  por tu cuenta, sin esperar a que yo te lo pida.
- Que nada de lo que vuelve de Codex se da por bueno sin que tú lo revises, y que
  me cuentas qué le pediste y qué volvió.
- Que si Codex falla dos veces en la misma tarea, esa tarea regresa a ti y no se
  insiste una tercera vez.

Escríbela en español, en frases cortas y en presente. Sin ejemplos de código,
sin listas de veinte puntos y sin explicar qué es Codex: el archivo es para ti,
no para un lector nuevo.

Cuando termines, enséñame el bloque exacto que quedó escrito y dime en qué parte
del archivo lo pusiste. Si el proyecto no tenía CLAUDE.md, créalo con esa sola
sección y avísame que lo creaste tú.


# Lockus Platform

Plataforma multi-tenant de JOIN DATA SOLUTIONS para LOCKUS: eventos GPS de Wialon → reglas → WhatsApp (Meta Cloud API) → agente OpenAI de solo lectura, con panel web, consumo/costos por cliente y consola de super_admin.

## Commands

| Task | Command |
|---|---|
| Install | `uv sync` · `pnpm install` |
| BD unica (Cloud SQL via proxy) | `bash scripts/proxy_up.sh` (proxy en 127.0.0.1:54329) · `bash scripts/proxy_down.sh` · `bash scripts/db_stop.sh` / `bash scripts/db_start.sh` (**apagar la unica BD tumba TODO el sistema; solo antes del lanzamiento**) |
| Infra (Terraform) | `bash scripts/tf.sh init` · `validate` · `fmt` · `plan` · `apply` · `output` |
| Despliegue (entorno unico) | `bash scripts/deploy.sh` (Cloud Build + Cloud Run) · `bash scripts/smoke_cloud.sh` (`panel` para /clientes) |
| API dev | `uv run lockus serve --service platform-api --port 8000` (otros: `integration-ingress`, `event-worker`, `messaging-worker`) |
| Panel dev | `pnpm web:dev` — http://localhost:5173 (proxy `/api` → 8000) |
| Importar inventario Wialon | `uv run lockus wialon-import --integration <uuid> [--create-customers] [--dry-run]` |
| Smoke de un servicio | `uv run lockus smoke --service platform-api` |
| Typecheck | `uv run mypy src` · `pnpm web:typecheck` |
| Lint / format | `uv run ruff check .` · `uv run ruff format --check .` (arreglar: `uv run ruff format .`) · `pnpm web:lint` |
| Unit/integration | Windows: `powershell.exe -NoProfile -File scripts/test.ps1` (PostgreSQL temporal local + gate Python) · CI: `uv run pytest` con `TEST_DATABASE_URL` aislada · panel: `pnpm web:test` |
| E2E | `pnpm web:build` luego `pnpm web:e2e` (necesita `uv run lockus seed-dev --reset`) |
| Migrar | `uv run alembic upgrade head` · nueva: `uv run alembic revision --autogenerate -m "msg"` · deriva: `uv run alembic check` |
| Tipos del API | `uv run lockus export-openapi --out frontend/openapi.json` luego `pnpm web:types` |
| Presupuesto de conexiones | `uv run pytest tests/db/test_connection_budget.py` |

**Gate:** `uv run ruff check . && uv run ruff format --check . && uv run mypy src && uv run pytest && pnpm web:lint && pnpm web:typecheck && pnpm web:test` debe pasar antes de marcar una tarea como hecha (la mitad del panel aplica desde el paso 13; antes de ese paso solo corre la mitad Python).

Runtime: `.python-version` (3.14), `.nvmrc` (Node 24). Las versiones de dependencias estan en `uv.lock` y `pnpm-lock.yaml`: leelos, no adivines versiones.

## Stack

FastAPI + Python 3.14 (sincrono) · SQLAlchemy 2 + psycopg3 + Alembic · PostgreSQL 18 (Cloud SQL) · React 19 + Vite + TypeScript + Tailwind 4 (mismo origen que la API) · Cloud Run ×4 desde una imagen · Pub/Sub + Cloud Scheduler · Terraform · GitHub Actions.

## Architecture

**Request path (alerta).** Wialon → `POST /webhooks/wialon/{id}` (`services/ingress.py`: valida clave, guarda en `inbox_events`, 200) → Pub/Sub despierta `event_worker` → `rules/ingest.py` → `gps_events` → `rules/engine.py` (consentimiento, stale, dedupe) → `outbound_messages` + `outbox_events` → `messaging_worker` (`messaging/worker.py`: kill switch, consentimiento, ventana/plantilla, presupuesto, modo prueba, proveedor) → Meta → estados por `/webhooks/meta`.

**Request path (conversacion).** Meta → `/webhooks/meta` → `inbox_events` → `messaging/inbound.py` (identidad por sesion de WhatsApp autenticada con usuario y contrasena escritos en la conversacion, nunca por telefono; sin sesion solo responde los mensajes fijos de acceso; paso 20) → `ai/gateway.py` → herramientas de solo lectura tras `ai/authorize.py` (deny-by-default) → respuesta en ventana de 24 h. En sesiones iniciadas con Wialon, todo usuario válido de Wialon entra al agente; el alcance de unidades lo define Wialon (unidades que el usuario ve al iniciar sesión); el cliente se toma de la cuenta Wialon y se crea automáticamente si no existe (decisión del usuario, 2026-12-03).

**Capas (imports permitidos).**

| Capa | Puede importar | Nunca |
|---|---|---|
| `api/` (routers FastAPI) | `domain`, `rules`, `messaging`, `finops`, `ai`, `ops.health`, `ops.test_console`, `integrations.wialon.{discovery,sync,replay}`, `security`, `core`, `db.session` | SQL en el router, logica de negocio |
| `domain/`, `rules/`, `finops/`, `messaging/`, `ai/` | `db`, `core`, `integrations`, `queue`; `rules`, `messaging`, `finops` y `ai` tambien `domain`; ademas `messaging`→`finops`,`ai` y `ai`→`finops` | importar `fastapi` |
| `integrations/wialon/{client,fake,redact}.py` | solo `core` | importar `db` |
| `integrations/wialon/{discovery,sync,replay}.py` | `core`, `db`, `queue`, `domain.clients` | importar `fastapi` |
| `queue/` | `core`, `db`; solo `queue/internal_auth.py` usa `fastapi` (dependencia `require_internal_caller`) | importar `domain` o `api` |
| `db/` | `core`; `queue.sweeps` (solo el decorador `@sweep` en `db/sweeps.py`) | importar `domain` o `api` |
| `ops/` | `db`, `core`, `queue`, `finops` | importar `api` |
| `security/` | `db`, `core`, `fastapi` | importar `domain` o `api` |
| `commands/` (subcomandos del CLI) | todo | logica de negocio propia (solo orquestan) |
| `services/` | todo lo anterior | logica de negocio (solo composicion) |

**Donde vive cada cosa.**

| Tema | Fuente unica |
|---|---|
| Esquema BD | modelos en `src/lockus/db/models/` + migraciones Alembic (nunca `create_all`) |
| Variables de entorno | `src/lockus/core/config.py` (`Settings`); nunca `os.environ` fuera de ahi |
| Presupuesto de conexiones | `infra/connection_budget.json` (lo leen Terraform y `db/connection_budget.py`) |
| Colores/tokens | `frontend/src/styles/tokens.css` (sin hex en componentes) |
| Tipos del API en el panel | `frontend/src/lib/api/schema.d.ts` (generado; no editar a mano) |
| Modelo de IA | variable `OPENAI_MODEL`; ningun ID de modelo en `.py` |
| Tarifas | tabla `rate_cards` (datos), sembrada desde `finops/rate_cards.json` |

## Code rules

1. Imports absolutos `from lockus.x import y`; sin relativos. Panel: alias `@/` → `frontend/src/`.
2. Maximo ~300 lineas por modulo Python y 200 por componente React; una cosa por archivo.
3. Todo `tenant_id` sale de la sesion (o del grant break-glass), jamas de un parametro del cliente. Toda consulta de negocio filtra por tenant; FK compuestas `(tenant_id, id)`.
4. Validar en el borde (Pydantic en rutas, `zod` en formularios). Errores siempre `application/problem+json` con `code` estable.
5. Los servicios son sincronos de punta a punta (nada de `async def` con SQL bloqueante).
6. Telefonos: E.164 en BD; en logs y para `viewer` siempre `mask_phone`.
7. Tipado estricto (`mypy --strict`, `noUncheckedIndexedAccess`); prohibido `any` en TS.
8. Sin dependencias nuevas sin motivo en el mensaje del commit; versiones solo desde el lockfile.

## Design system

Una sola paleta de marca (sin temas por cliente). Tokens CSS en `tokens.css`; claro / oscuro (`[data-theme="dark"]` y `prefers-color-scheme`).

| Rol | Claro | Oscuro |
|---|---|---|
| `--primary` / `--primary-hover` | `#00709F` / `#005E8E` | `#3AA7E0` / `#6BBFEA` |
| `--bg` / `--surface` / `--surface-2` | `#F5F8FB` / `#FFFFFF` / `#EAF0F6` | `#08141F` / `#0F2234` / `#16304A` |
| `--text` / `--text-muted` | `#0F1F2E` / `#4A5D70` | `#E6EEF5` / `#9DB2C6` |
| `--navy` (encabezado) | `#00355C` | `#0B2A45` |
| `--success` / `--warning` / `--danger` | `#17703F` / `#8A5A00` / `#B42318` | `#4CC38A` / `#F2B84B` / `#FF7A6B` |

- Tipografia: `"Manrope Variable"` (autoalojada con `@fontsource-variable/manrope`, importada en `main.tsx`) y, como respaldo, `system-ui, -apple-system, "Segoe UI", Roboto, sans-serif`; mono `ui-monospace, "SFMono-Regular", Consolas, monospace` para IDs y telefonos. Escala 12/14/16/20/24/32; 14 px en tablas, 16 px en formularios.
- Espaciado base 4 px (4, 8, 12, 16, 24, 32); radios 4 y 8 px; sombras minimas; movimiento ≤ 150 ms y respeta `prefers-reduced-motion`.
- Accesibilidad WCAG 2.2 AA: foco visible 2 px con offset 2, teclado completo, objetivos ≥ 24 px, estados de carga/vacio/error en cada lista.
- Idioma de la UI: es-MX.

## Environment

Todas las variables estan en `.env.example` (se copia a `.env`, ignorado por git). **No hay Docker**: todo se construye en Windows/Git Bash sin admin y se despliega contra un proyecto GCP NUEVO y aislado, que es el UNICO entorno: una instancia Cloud SQL `lockus-db` con una sola base de aplicacion `lockus`, via Auth Proxy en 127.0.0.1:54329. Las pruebas usan PostgreSQL temporal local con `scripts/test.ps1`, o el servicio PostgreSQL de CI; nunca crean una base de pruebas en GCP. `tools/` y `.env` estan ignorados; la contrasena de la BD se genera con Terraform y se guarda en Secret Manager y en tu `.env`. Argumentos de programas nativos SIN `/` inicial (Git Bash los reescribe). Local y pruebas usan SIEMPRE fakes (`WHATSAPP_PROVIDER=fake`, `AI_PROVIDER=fake`, `WIALON_MODE=fake`, `PUBSUB_MODE=fake`). Los secretos reales (Meta, Wialon, OpenAI) solo existen en Secret Manager.

**`credential_whatsapp.env`** esta en la raiz y puede contener credenciales de Meta: **no lo leas, no lo imprimas, no lo copies** (esta ignorado por git y denegado en `.claude/settings.json`). Una persona debe pasar esos valores a Secret Manager o a un `.env` local no versionado, y rotarlos si alguna vez se compartieron.

**Paso 11 (WhatsApp):** el usuario decidio usar datos PRODUCTIVOS de Meta en la nube (`WHATSAPP_PROVIDER=meta` en Cloud Run; pruebas/CI siguen en `fake`). Las credenciales de `credential_whatsapp.env` se cargan a Secret Manager con `scripts/cargar_secretos_meta.sh`, que ejecuta el usuario, no tu. Detalle y preguntas pendientes en `blueprints/lockus-platform/epics/02-delivery-panel-ops.md`, paso 11.

## Rules

Convenciones diferidas — lee el archivo antes de editar esa area:

| Archivo | Aplica a |
|---|---|
| `.claude/rules/database.md` | `src/lockus/db/**`, `migrations/**` |
| `.claude/rules/security-privacy.md` | `src/lockus/security/**`, `src/lockus/api/**`, `src/lockus/domain/**`, `src/lockus/ai/**` |
| `.claude/rules/integrations.md` | `src/lockus/integrations/**`, `src/lockus/messaging/**`, `src/lockus/queue/**`, `src/lockus/rules/**` |
| `.claude/rules/frontend.md` | `frontend/**` |
| `.claude/rules/tests.md` | `tests/**`, `frontend/tests/**` |

Skills del proyecto: `add-migration`, `add-alembic-partition`, `run-checks` (en `.claude/skills/`).

## Non-negotiable

1. Nunca commitear secretos, `.env`, `credential_whatsapp.env` ni salidas de build; nunca leer ni imprimir esos archivos.
2. Nunca encolar un mensaje sin consentimiento `opt_in` vigente, y nunca enviar a un numero real en modo prueba si no esta en `test_numbers`. Unica excepcion (decision del usuario, 2026-11-06): los mensajes fijos de autenticacion del paso 20 (pedir usuario, pedir contrasena, error generico, confirmacion y cierre) como respuesta a un mensaje que la propia persona envio, dentro de su ventana de 24 h; `test_numbers` sigue aplicando. Suma (decision del usuario, 2026-12-01, paso 22): el saludo con menu fijo y su repeticion ante una opcion invalida. Suma (decision del usuario, 2026-12-02, paso 23): el inicio de sesion con Wialon por enlace, iniciado por un mensaje de la propia persona, registra consentimiento `opt_in` con origen `wialon_login` solo para respuestas del chat en ese numero; BAJA registra `opt_out`. Suma (decisión del usuario, 2026-12-03): se elimina el tope diario de mensajes de acceso; se conserva el bloqueo por intentos fallidos de contraseña.
3. `authorize_unit_access` es deny-by-default y toda herramienta de IA es de solo lectura; ninguna herramienta escribe en Wialon ni en BD de negocio.
4. Nunca editar una migracion ya aplicada ni crear tablas fuera de Alembic; `audit_log` es append-only.
5. Nunca poner un ID de modelo de IA ni una tarifa en codigo: vienen de configuracion y `rate_cards`.
6. Nunca marcar una tarea como hecha con un comando de verificacion fallando; no editar comandos `verify`.
7. Las pruebas solo corren contra bases `*_test` y nunca se ejecuta nada destructivo contra `lockus`; apagar la BD (`bash scripts/db_stop.sh`) tumba todo el sistema: solo antes del lanzamiento; nunca ejecutes scripts destructivos contra la base `lockus`.
8. Lo que esta en Non-Goals (CFDI, 2FA/SSO, temas por cliente, escrituras a Wialon, app movil) no se construye. La base de conocimiento (busqueda full-text, sin embeddings) se reabrio por decision del usuario y se construye en el paso 19.

## Reparto con Codex

Codex construye todo: codigo, pruebas, migraciones, documentacion y cambios de archivos. Claude no edita archivos del proyecto. Claude entiende el problema, planea, decide la arquitectura, escribe instrucciones precisas para Codex y revisa lo que vuelve (diff y verificacion). Codex tambien corre las pruebas y el gate (`scripts/test.ps1` y los comandos `pnpm web:*`) y entrega el resultado; Claude revisa el diff y ese resultado, sin correr el trabajo por su cuenta (decision del usuario, 2026-12-02: Claude es el arquitecto y Codex el constructor). Nada de lo que vuelve de Codex se da por bueno sin esa revision. Claude le cuenta al usuario, en espanol, que le pidio a Codex y que volvio. Si Codex falla dos veces en la misma tarea, esa tarea regresa a Claude. No se insiste una tercera vez.

Como se invoca Codex en esta maquina (Windows, solo PowerShell): `codex exec -C <ruta del repo> --skip-git-repo-check -` con la instruccion por la entrada estandar (un texto largo como argumento se rompe en PowerShell 5.1). El subagente `codex-rescue` del plugin no sirve aqui porque necesita Bash. La configuracion de Codex esta en `~/.codex/config.toml`: perfil `dev-escritura` (escribe en el repositorio, lee todo el disco, tiene internet) y `[windows] sandbox = "elevated"`. Git usa `http.sslBackend=openssl` global para poder conectarse dentro del sandbox. Para que el sandbox pueda correr las pruebas: `uv` y `pnpm` instalan copiando archivos (variable de usuario `UV_LINK_MODE=copy` y `pnpm config set package-import-method copy --location=global`), porque los hardlinks conservan permisos que el usuario del sandbox no puede leer; el perfil da lectura a `AppData\Roaming\uv`, `AppData\Local\uv` y `AppData\Local\pnpm`; `scripts/test.ps1` arranca `postgres.exe` directamente porque `pg_ctl start` falla dentro del sandbox; pytest se corre con `$env:PYTEST_ADDOPTS = '--basetemp=tools/run/pytest-tmp'` porque la carpeta temporal del usuario de Windows no es accesible; y en PowerShell se usa `pnpm.cmd` si la politica de ejecucion bloquea `pnpm.ps1`.

Commits: el sandbox de Codex en Windows protege la carpeta `.git` como solo lectura y no se puede abrir con la configuracion, asi que Codex no puede hacer commits. Decision del usuario (2026-12-02): Codex edita y Claude hace `git add` y `git commit` solo despues de revisar el diff y con la verificacion en verde. Los mensajes de commit se pasan con `git commit -F <archivo>`, porque PowerShell 5.1 rompe los mensajes con comillas. Push, tags remotos y despliegues solo con autorizacion del usuario en ese momento.

El usuario no entiende ingles: toda comunicacion con el usuario va en espanol.
