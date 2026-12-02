# Epic 02: Events, delivery, panel and ops

> Existen el ingreso de eventos con motor de reglas, el envio de WhatsApp con ventana de 24 h y reintentos, el metering de consumo con presupuestos y kill switch, el panel React completo, el agente de IA de solo lectura con autorizacion deny-by-default, el endurecimiento del entorno unico (Scheduler, alertas, presupuesto, CI/CD) y los simulacros de resiliencia con runbooks y modelo de costos; ademas, por decision del usuario, la base de conocimiento, la autenticacion de contactos por WhatsApp y la memoria del agente (pasos 19 a 21).

| | |
|---|---|
| **Epic id** | `02-delivery-panel-ops` |
| **Tasks** | `E2-T1` … `E2-T13` |
| **Depends on** | `01-foundations-core` |
| **Unlocks** | nothing — fin de la construccion |
| **Parallel with** | ninguna |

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
src/lockus/
  rules/                      # paso 10: ingest, engine, stale, render
  db/{partitions.py,sweeps.py}  db/models/{events,messaging,finops,ai}.py   # paso 10 (events, partitions, sweeps), 11 (messaging + FK conversation_id en events.py), 12, 16 (+ revisiones en migrations/versions/, creadas por `alembic revision`)
  commands/ensure_partitions.py   # paso 10
  messaging/                  # paso 11: provider, fake, meta, signature, worker, inbound, statuses, window, testmode, crud.py, sweeps.py  (16 lo edita)
  finops/                     # paso 12: rates, usage, budgets, rollups, killswitch, rate_cards.json, csvout, seed.py, sweeps.py; reports.py (paso 12, se extiende en 15)
  ai/                         # paso 16: gateway, client, loop, tools, authorize, handoff, prompts/system_v1.md (solo datos, sin __init__ en prompts/)
  ops/                        # paso 15: __init__.py, health.py, test_console.py · paso 18: load_test, retention, silence, costmodel, sweeps.py, scenarios.json
  api/v1/                     # pasos 11, 12, 15: rules, templates, messages, conversations, test_numbers, usage, budgets, platform_costs, rate_cards, settings, dashboard, platform_health, test_console, audit
  commands/                   # pasos 13, 15, 18: export_openapi, smoke (edit: --get/--expect), seed, load_test, cost_model
  services/                   # edits de los pasos 10 (ingress, event_worker, app_factory), 11 y 13 (montaje estatico)
frontend/
  index.html  package.json  vite/vitest/playwright/eslint/tsconfig   # ya existen (esqueleto de la raiz)
  src/styles/tokens.css  contrast-pairs.json  test/setup.ts          # ya existen (esqueleto de la raiz)
  src/{main.tsx,app/,features/,components/,lib/,styles/app.css}       # pasos 13-15
  tests/*.test.ts[x]  tests/e2e/*.spec.ts                             # pasos 13-15
infra/terraform/  .github/workflows/deploy.yml                       # paso 17 (amplia el Terraform del entorno unico; ci.yml solo se lee)
migrations/versions/          # revisiones nuevas de los pasos 10, 11, 12 y 16 (las nombra `alembic revision`)
frontend/openapi.json  frontend/package.json  pnpm-lock.yaml   # openapi.json lo exporta `lockus export-openapi`; package.json y pnpm-lock.yaml cambian con los `pnpm add` de los pasos 13 y 15
docs/{COSTOS.md,RUNBOOKS.md,SALIDA_A_PRODUCCION.md}                    # paso 18
tests/{events,messaging,finops,ai,web_api,infra,resilience}/  tests/test_static_mount.py
```
Todo lo que no esta en este subarbol esta fuera de alcance. Si una tarea parece requerir editar otro archivo, detente y reporta.

## Data model touched here

| Entity | Fields this epic adds or reads | Notes |
|---|---|---|
| `gps_events` (particionada), `message_templates`, `notification_rules`, `rule_recipients`, `outbound_messages` (particionada) | paso 10 | las particiones se escriben a mano en la revision; referencias hacia particionadas = `uuid` sin FK |
| `conversations`, `inbound_messages` | paso 11; FK `outbound_messages.conversation_id` | `conversations.window_expires_at = last_inbound_at + 24 h`, `needs_human` |
| `rate_cards`, `usage_events`, `usage_daily_rollups`, `budgets`, `infra_cost_entries` | paso 12 | `usage_events` append-only salvo purga (`lockus.allow_purge`); `cost_status` ∈ estimated/pending_official_rate/not_billable |
| `ai_runs`, `ai_tool_executions` | paso 16 | `ai_tool_executions` append-only; `authorized` siempre registrado |
| `outbound_messages`, `outbox_events`, `gps_events`, `units`, `unit_access_grants`, `consent_records` | lectura/actualizacion de estados | estados: queued→sending→sent→delivered→read; failed/expired/blocked_by_budget terminales |

## Contracts

**Consumed** — ya existe, no lo reconstruyas:

| From | Interface | Guarantee |
|---|---|---|
| `01-foundations-core` | `get_settings`, `child_env`, `create_app`, `session_scope`, `tenant_context`, `require_role`, `claim_batch`, `enqueue/fail`, `sweep/load_all`, `WialonClient`, `scripts/deploy.sh`, `scripts/smoke_cloud.sh`, `tests/support/*` | contratos de los pasos 1–9; no se reconstruyen |
| esqueleto de la raiz | `frontend/*` configs, `tokens.css`, `contrast-pairs.json`, `index.html` | ya presentes |

**Produced** — las epicas posteriores dependen exactamente de estas firmas; cambiarlas las rompe:

| Export | Signature | Used by |
|---|---|---|
| `lockus.rules.engine` → `evaluate_event` | procesa un `gps_event` y crea outbound + outbox | paso 11 |
| `lockus.messaging.provider` → `WhatsAppProvider`; `lockus.messaging.fake` → `FakeWhatsAppProvider`; `lockus.messaging.meta` → `MetaCloudProvider` | `send_template(...)`, `send_text(...)` | pasos 12, 15, 16, 18 |
| `lockus.finops.usage` → `record_message_usage`, `record_ai_usage` | calculo de costo desde `rate_cards` | pasos 16, 18 |
| `lockus.finops.budgets` → `check_budget` ; `killswitch` → `is_paused` | evaluacion previa al envio / a la llamada de IA | pasos 16, 18 |
| `lockus.ai.gateway` → `answer_inbound` ; `lockus.ai.authorize` → `authorize_unit_access` | unico punto de entrada a OpenAI | paso 18 |
| `frontend/src/lib/api/client.ts` → `api` | cliente con CSRF y problem+json | panel |
| `lockus export-openapi`, `lockus seed-dev`, `lockus seed-reference`, `lockus load-test`, `lockus cost-model` | subcomandos del CLI | CI, E2E, cierre |

## Conventions that bite in this area

- Orden de decisiones del worker de envio: kill switch (antes de reclamar la fila) → consentimiento → ventana/plantilla → presupuesto → modo prueba → proveedor. Un estado de entrega nunca retrocede.
- Ningun ID de modelo ni tarifa en codigo Python: `OPENAI_MODEL` y `rate_cards`. Lockus (admin/operator/viewer) NUNCA recibe campos `cost_*`.
- Panel: colores solo de `tokens.css`; tipos del API solo de `schema.d.ts` generado; tres estados (carga/vacio/error) en cada lista; telefonos con `MaskedPhone`.
- La IA es de solo lectura y deny-by-default; cada llamada a herramienta queda en `ai_tool_executions`.
- Las verificaciones no necesitan secretos reales de Meta, Wialon ni OpenAI (fakes). Los pasos 10, 11, 13 y 16 terminan con `bash scripts/deploy.sh` y `bash scripts/smoke_cloud.sh` contra el entorno unico; habilitar cada proveedor real (Meta, Wialon, OpenAI) es HUMAN CHECK fuera de la construccion.
- Argumentos de programas nativos SIN `/` inicial (Git Bash los reescribe): `lockus smoke --get clientes`.

Reglas completas del proyecto: `CLAUDE.md`. Reglas por area: `.claude/rules/*.md`. Ambos estan en la raiz del proyecto (ya estan en la raiz del proyecto).

---

## Tasks

En el mismo orden que `tasks.json`. Ese orden es el orden de construccion: trabaja de arriba abajo y no reordenes por prioridad.

### `E2-T1` — Crear ingreso de eventos, reglas y outbox

**Depends on:** `E1-T7`, `E1-T8`, `E1-T9` · **Priority:** p0 — metadata para recortes de alcance, no un orden de ejecucion

**Paso 10 — Ingreso de eventos, gps_events, motor de reglas y outbox.** El ingress solo valida, persiste en el inbox y responde: cero logica de negocio. El motor de reglas corre en el event-worker dentro de una transaccion y deduplica con `dedupe_key`; consentimiento y politica stale se evaluan ANTES de encolar. Las tablas particionadas se crean a mano en la revision (Alembic no las autogenera) y `ensure-partitions` es idempotente. El formato real del push de Wialon NO esta confirmado: el mapeo es configurable y las fixtures son sinteticas.

Detalle de implementacion (lo que el paso exige construir):

`tzdata` (zoneinfo no trae base de zonas horarias en Windows) ya viene declarado SIN version en `pyproject.toml` (§19.6; version SIN verificar → "verify before install", queda fijada en `uv.lock` por Bootstrap): este paso no toca manifiestos. El barrido `ensure-partitions` se registra en `src/lockus/db/sweeps.py` (dentro de `db/**`). Tablas de §4: `gps_events` y `outbound_messages` particionadas por mes (RANGE sobre `occurred_at` / `created_at`), `notification_rules`, `rule_recipients`, `message_templates` (la API llega en el paso 11). La revision de este paso se crea con `uv run alembic revision -m "events and rules"` (vacia) y se escribe a mano porque Alembic no autogenera particiones: tablas padre `PARTITION BY RANGE` + `ensure_partitions(session, months_ahead, tables)` y la constante `PARTITIONED_TABLES = ("gps_events", "outbound_messages")` en `db/partitions.py` (crea `<tabla>_YYYY_MM` con `CREATE TABLE IF NOT EXISTS ... PARTITION OF ... FOR VALUES FROM (...) TO (...)`, idempotente) invocada por la propia migracion para el mes actual −1 y +3. Una insercion fuera de las particiones existentes FALLA a proposito (visible, a DLQ). `/readyz` (edicion de `services/app_factory.py`) devuelve ademas 503 `partition_missing` si falta la particion del mes siguiente de alguna tabla de `PARTITIONED_TABLES` que ya existe; se prueba en `tests/events/test_readyz_partitions.py`. `lockus ensure-partitions --months-ahead 3` la ejecuta (segunda ejecucion sale 0).

Ingreso: `POST /webhooks/wialon/{integration_id}?k=<clave>` compara `k` en tiempo constante con la clave resuelta de `integration.webhook_secret_ref` (Wialon no documenta firma; decision: clave compartida en la URL, el spike la confirma). Clave incorrecta → 401 sin escribir nada. Correcta → guarda el cuerpo crudo (≤ 1 MB) en `wialon_raw_payloads` e inserta UNA fila en `inbox_events` (`source='wialon'`, `dedupe_key = sha256(integration_id || cuerpo canonico)`), publica a `PUBSUB_TOPIC_INBOUND` y responde 200 `{"ok":true}`. Si la BD falla: intenta publicar el cuerpo crudo a `PUBSUB_TOPIC_INBOUND_RAW` y responde 200 si eso funciona; si tambien falla, 503 (para que el emisor reintente).

`ingest.py`: `parse_wialon_push(integration, method, query, body, content_type) -> CanonicalEvent` aplica `integration.field_mapping` (jsonb: clave canonica → clave de origen; por defecto identidad) sobre GET (query), POST JSON o POST `application/x-www-form-urlencoded`; este ultimo se parsea con `urllib.parse.parse_qs` sobre el cuerpo crudo (sin `python-multipart`). Claves canonicas: `unit_id` | `unit_name`, `event_type`, `occurred_at` (ISO-8601 o epoch en segundos), `lat`, `lon`, `speed_kmh`, `address`, `event_id` (opcional). Unidad desconocida → el inbox se marca `ignored` con `last_error='unknown_unit'`.

`engine.py` (por cada `gps_event` nuevo, en una sola transaccion): unidad → customer vigente en `occurred_at` (`unit_customer_assignments`) → reglas activas del customer con `event_type` igual y (`unit_ids` NULL o contiene la unidad) → por cada destinatario activo vinculado al customer: (1) **consentimiento vigente = opt_in**, si no, no se encola nada (se cuenta en el log `rule.skipped_no_consent`); (2) cooldown: si existe un outbound de la misma (regla, contacto, unidad) en los ultimos `cooldown_seconds`, se omite; (3) `dedupe_key = sha256(f"{rule_id}:{contact_id}:{gps_event_id}")`; se inserta `outbox_events` (kind `send_message`) con `ON CONFLICT DO NOTHING` y, solo si se inserto, la fila `outbound_messages`; (4) **politica stale**: si `now() - occurred_at > stale_after_seconds` (default `STALE_ALERT_SECONDS_DEFAULT` = 1800, configurable por regla) la fila `outbound_messages` queda `expired` con `failure_code='stale'` y el outbox se inserta ya en `done` (sin envio). Tras encolar filas de outbox, el event-worker publica un mensaje a `PUBSUB_TOPIC_OUTBOUND` (con `FakePublisher` en pruebas); en `cloud` esa suscripcion push despierta al `messaging_worker` (`/internal/pubsub/push`, paso 8).

`render.py` rellena los parametros de la plantilla con las fuentes fijas `unit.name`, `event.type`, `event.occurred_at` (formato `dd/MM/yyyy HH:mm` en `America/Mexico_City`), `event.address`, `event.speed_kmh`, `customer.name`.

**Files**
- `src/lockus/rules/**` — nuevo: `ingest.py` (parser Wialon → `CanonicalEvent`), `engine.py`, `stale.py`, `render.py`
- `src/lockus/services/**` — editar: `POST /webhooks/wialon/{integration_id}` en `ingress`; handler de `inbox_events` en `event_worker`; `services/app_factory.py` (`/readyz` devuelve `partition_missing`)
- `src/lockus/db/**` — editar: `sweeps.py` (barrido `ensure-partitions`), `models/events.py` (`gps_events`, `notification_rules`, `rule_recipients`, `message_templates`, `outbound_messages`), `partitions.py` + la revision vacia que emite `uv run alembic revision -m "events and rules"` en `migrations/versions/`, escrita a mano (particiones)
- `src/lockus/commands/ensure_partitions.py` — nuevo: `lockus ensure-partitions --months-ahead N`
- `tests/events/**` — nuevo: `test_ingress_wialon.py`, `test_event_worker.py`, `test_rules_engine.py`, `test_stale_dedupe.py`, `test_readyz_partitions.py`, fixtures en `tests/events/fixtures/`

**Acceptance**

Copiado de `acceptance` en `tasks.json` (identico salvo el enfasis). Cada criterio lo decide un comando de abajo, en esta maquina, durante la construccion.

1. **WHEN** `POST /webhooks/wialon/{integration_id}` receives a wrong `k` **THE SYSTEM SHALL** return 401 and write no `inbox_events` and no `wialon_raw_payloads` row, and WHEN `k` is correct THE SYSTEM SHALL return 200 and keep exactly one `inbox_events` row even if the same payload is posted three times.
2. **WHEN** the partition of the next month is missing for `gps_events` or `outbound_messages` **THE SYSTEM SHALL** answer `GET /readyz` with 503 and `code` `partition_missing`, and WHEN `ensure-partitions` has run it SHALL answer 200.
3. **WHEN** the event worker drains the inbox with the push fixture **THE SYSTEM SHALL** insert one `gps_events` row with canonical `unit_id`, `event_type`, `occurred_at`, `lat` and `lon`, and mark the inbox row `processed`.
4. **WHEN** a matching rule has a recipient whose current consent is `opt_in` **THE SYSTEM SHALL** create one `outbound_messages` row with status `queued` and one `outbox_events` row and publish one message to `PUBSUB_TOPIC_OUTBOUND` of the fake publisher, and WHEN the current consent is `opt_out` or absent THE SYSTEM SHALL create neither.
5. **WHEN** the gps event is older than the rule's `stale_after_seconds` **THE SYSTEM SHALL** create the `outbound_messages` row with status `expired` and `failure_code='stale'` and no pending `outbox_events` row.
6. **WHEN** the worker processes the same `gps_event` twice **THE SYSTEM SHALL** create exactly one `outbound_messages` row per `(rule, contact, gps_event)`, and WHEN `bash scripts/deploy.sh` and `bash scripts/smoke_cloud.sh` run THE SYSTEM SHALL exit 0 with the four deployed services answering `/healthz`.

**Verify** — cada comando, en orden, desde la raiz del proyecto. Cada uno sale 0 cuando la tarea es correcta; que el ultimo salga 0 la completa.

```bash
bash scripts/proxy_up.sh
uv run alembic upgrade head
uv run alembic check
uv run lockus ensure-partitions --months-ahead 3
uv run lockus ensure-partitions --months-ahead 3
uv run pytest tests/events
uv run pytest
bash scripts/deploy.sh
bash scripts/smoke_cloud.sh
uv run ruff check .
uv run ruff format --check .
uv run mypy src
```

Estas lineas son el arreglo `verify` de `tasks.json`, copiadas con su envoltura de codigos de salida intacta (`status=0; cmd || status=$?; test "$status" -eq N`): no las desenvuelvas.

**Checkpoint**

```bash
git add -A && git commit -m "E2-T1: Crear ingreso de eventos, reglas y outbox"
git tag step-10-events-rules
git ls-files --error-unmatch src/lockus/rules/engine.py
```

Ejecuta ambos tras el ultimo `Verify` en verde y antes de la tarea siguiente. El tag es el destino de rollback (`git reset --hard` a este tag si la siguiente tarea falla). Copia el `checkpoint` de `tasks.json`; si falta, detente y reporta.

### `E2-T2` — Crear worker de mensajeria y WhatsApp

**Depends on:** `E2-T1` · **Priority:** p0 — metadata para recortes de alcance, no un orden de ejecucion

**Paso 11 — Worker de mensajeria y WhatsApp (fake y Meta), plantillas, ventana 24 h, reintentos.** Todo envio pasa por `WhatsAppProvider`; `MetaCloudProvider` nunca se ejecuta en CI. Orden de decisiones del worker: kill switch (antes de reclamar la fila) → consentimiento → ventana/plantilla → presupuesto → modo prueba → proveedor; el kill switch y el presupuesto se enganchan en el paso 12. Los estados de entrega nunca retroceden. La firma de Meta se verifica sobre el cuerpo crudo ANTES de parsear.

> **DECISION DEL USUARIO (2026-10-29): WhatsApp con datos PRODUCTIVOS en la nube, no de prueba.** En Cloud Run este paso usa `WHATSAPP_PROVIDER=meta` con las credenciales reales de Meta Cloud API. Las pruebas y CI siguen con `fake`. Las credenciales estan en `credential_whatsapp.env` (raiz): **no lo leas, no lo imprimas, no lo copies.** Haz esto: (1) escribe `scripts/cargar_secretos_meta.sh`, que lee ese archivo sin imprimir valores y crea un secreto por variable `META_*` en Secret Manager del proyecto GCP; **lo ejecuta el usuario** con `!bash scripts/cargar_secretos_meta.sh`, tu no; (2) anade a `scripts/deploy.sh` los `--set-secrets` de esas variables y `WHATSAPP_PROVIDER=meta`; (3) `PASSWORD_ENCRYPTION_KEY` tambien debe existir en Secret Manager antes de redesplegar. **Preguntale al usuario antes de implementar:** si `integration-ingress` se hace publico (hoy los 4 servicios son privados, Meta no puede llamar `/webhooks/meta`; la proteccion seria la firma `X-Hub-Signature-256` y el verify token), y si los primeros envios van en modo prueba con `test_numbers` antes de clientes reales. Sigue aplicando la regla no negociable 2: nunca encolar sin `opt_in` vigente.

Detalle de implementacion (lo que el paso exige construir):

Proveedor detras de un protocolo: `WhatsAppProvider.send_template(to, template_name, language, params) -> SendResult(wamid)` y `send_text(to, body)`; errores tipados `TransientError` (reintentable), `PermanentError`, `WindowClosed`. `FakeWhatsAppProvider` registra los envios en memoria y devuelve `wamid.FAKE.<uuid>`; `MetaCloudProvider` usa `httpx2.Client` con transporte inyectable hacia `https://graph.facebook.com/{META_GRAPH_VERSION}/{META_PHONE_NUMBER_ID}/messages` con `Authorization: Bearer <META_ACCESS_TOKEN>` y el cuerpo estandar de la Cloud API (`messaging_product: "whatsapp"`, `to`, `type: "template"` | `"text"`); la forma exacta de la peticion esta escrita de la documentacion general de la Cloud API y se confirma en el HUMAN CHECK de Meta (§20.1). Las pruebas solo usan transporte falso.

Webhook de Meta (`ingress`): `GET /webhooks/meta` valida `hub.mode=subscribe` y `hub.verify_token` contra `META_WEBHOOK_VERIFY_TOKEN` y devuelve `hub.challenge` en texto plano (403 si no coincide). `POST /webhooks/meta` calcula HMAC-SHA256 hexadecimal del CUERPO CRUDO con `META_APP_SECRET` y lo compara en tiempo constante con `X-Hub-Signature-256` (`sha256=<hex>`); firma ausente o incorrecta → 401 sin escribir nada. Valida → inserta en `inbox_events` (`source='meta'`, una fila por `messages[].id`/`statuses[].id`+estado como `dedupe_key`; el tenant se resuelve por `entry[].changes[].value.metadata.phone_number_id` contra `tenants.meta_phone_number_id`) y responde 200 en cuanto persiste (Meta reintenta hasta 7 dias: la deduplicacion es obligatoria).

`messaging_worker`: reclama `outbox_events` (kind `send_message`) con `claim_batch`; orden fijo de decisiones: kill switch (antes de reclamar la fila) → consentimiento → ventana/plantilla → presupuesto → modo prueba → proveedor (el paso 12 agrega kill switch y presupuesto); por cada fila reclamada recarga el outbound y: (1) revalida el consentimiento vigente (opt_out → `failed`, `failure_code='consent_revoked'`, sin llamada al proveedor); (2) si el outbound es texto libre exige ventana abierta (`conversations.window_expires_at > now()`), si no → `failed` con `failure_code='window_closed'` sin reintento; las alertas usan SIEMPRE plantillas aprobadas (`message_templates.status='approved'`); (3) pone `status='sending'` y `sending_started_at`; (4) elige el proveedor con `resolve_provider(tenant, recipient)` (modo prueba, abajo) y envia; (5) `sent` + `wamid` + `sent_at`; `TransientError` → reprograma con `next_delay` (paso 8) y vuelve a `queued`; `PermanentError` → `failed` sin reintento; al agotar `OUTBOX_MAX_ATTEMPTS` → outbox `dead`, outbound `failed` y publicacion al DLQ. Barrido `requeue-stale-sending` (registrado en `src/lockus/messaging/sweeps.py`): outbound en `sending` mas de `SENDING_TIMEOUT_SECONDS` sin `wamid` vuelve a `queued` (riesgo documentado de duplicado si Meta recibio el envio; ver §20.2).

Estados (maquina en `statuses.py`, orden rango): `queued(0) < sending(1) < sent(2) < delivered(3) < read(4)`; `failed`, `expired` y `blocked_by_budget` son terminales alternativos. Un estado de entrega con rango menor al actual (p. ej. `delivered` despues de `read`) NO retrocede. Estados de Meta (`sent`/`delivered`/`read`/`failed` con `errors`) llegan por `statuses[]` y se aplican por `wamid`.

Modo prueba: `tenants.test_mode=true` → destinatarios que NO estan en `test_numbers` (activos) se envian con `FakeWhatsAppProvider` (wamid `wamid.FAKE.*`), los que si estan usan el proveedor configurado.

API (§5; los routers no contienen SQL: las consultas de reglas, plantillas, mensajes, conversaciones y numeros de prueba viven en `messaging/crud.py`): numeros de prueba (`/test-numbers`, permiso `can_use_test_mode` o super_admin), reglas (`/rules` CRUD; una regla solo puede apuntar a una plantilla `approved`, si no 422 `template_not_approved`; destinatarios de `rule_recipients` deben estar vinculados al customer de la regla), plantillas (`/templates` CRUD + `POST /templates/{id}/status` solo super_admin o admin del tenant para marcar `approved`/`rejected` tras la aprobacion de Meta), mensajes (`GET /messages`, cursor, enmascarado por rol) y conversaciones (`GET /conversations`, `GET /conversations/{id}/messages`). Para el rol `viewer` el log de mensajes omite `body_rendered` y enmascara el telefono (§8).

**Files**
- `src/lockus/messaging/**` — nuevo: `provider.py` (protocolo `WhatsAppProvider`), `fake.py`, `meta.py`, `signature.py`, `worker.py`, `inbound.py`, `statuses.py`, `window.py`, `testmode.py`, `crud.py` (consultas de reglas, plantillas, mensajes, conversaciones y numeros de prueba), `sweeps.py`
- `src/lockus/services/**` — editar: `GET/POST /webhooks/meta` en `ingress`; handlers de `outbox_events` en `messaging_worker`
- `src/lockus/api/v1/**` — nuevo: `rules.py`, `templates.py`, `messages.py`, `conversations.py`, `test_numbers.py`
- `{src/lockus/db/models/events.py,src/lockus/db/models/messaging.py,migrations/versions/**}` — editar: `models/messaging.py` (`conversations`, `inbound_messages`) y `models/events.py` (FK `outbound_messages.conversation_id`) + la revision que emite `uv run alembic revision --autogenerate -m "conversations and inbound"` en `migrations/versions/`
- `tests/messaging/**` — nuevo: `test_meta_webhook.py`, `test_worker_send.py`, `test_status_machine.py`, `test_test_mode.py`, `test_api_rules_templates.py`

**Acceptance**

Copiado de `acceptance` en `tasks.json` (identico salvo el enfasis). Cada criterio lo decide un comando de abajo, en esta maquina, durante la construccion.

1. **WHEN** `GET /webhooks/meta` carries `hub.mode=subscribe` and the configured `hub.verify_token` **THE SYSTEM SHALL** return 200 with the `hub.challenge` value as the body, and with a wrong token it SHALL return 403.
2. **WHEN** `POST /webhooks/meta` has a missing or wrong `X-Hub-Signature-256` **THE SYSTEM SHALL** return 401 and write nothing, and WHEN the HMAC-SHA256 of the raw body with `META_APP_SECRET` matches THE SYSTEM SHALL return 200 and keep one `inbox_events` row per message id even if the same payload is posted twice.
3. **WHEN** the messaging worker sends a queued outbound with the fake provider **THE SYSTEM SHALL** set `sent` with a `wamid` beginning `wamid.FAKE.`, and status updates SHALL move it to `delivered` and `read` without ever moving it backwards when `delivered` arrives after `read`.
4. **WHEN** a free-form text is due with the 24-hour window closed, or the recipient's consent is `opt_out` at send time, **THE SYSTEM SHALL** mark the outbound `failed` with `failure_code` `window_closed` or `consent_revoked` and make no provider call, WHEN the provider raises a transient error twice then succeeds THE SYSTEM SHALL finish `sent` with `attempts` 3, and WHEN attempts reach `OUTBOX_MAX_ATTEMPTS` THE SYSTEM SHALL mark the outbox `dead` and publish to the DLQ.
5. **WHEN** a tenant has `test_mode` true **THE SYSTEM SHALL** send to a recipient absent from `test_numbers` through the fake provider and to an active `test_numbers` recipient through the configured provider.
6. **WHEN** an admin creates a rule that references a template whose status is not `approved` **THE SYSTEM SHALL** return 422 `template_not_approved`, and WHEN a viewer calls `POST /api/v1/rules` THE SYSTEM SHALL return 403 `forbidden`, and WHEN `bash scripts/deploy.sh` and `bash scripts/smoke_cloud.sh` run THE SYSTEM SHALL exit 0 with the four deployed services answering `/healthz`.

**Verify** — cada comando, en orden, desde la raiz del proyecto. Cada uno sale 0 cuando la tarea es correcta; que el ultimo salga 0 la completa.

```bash
bash scripts/proxy_up.sh
uv run alembic upgrade head
uv run alembic check
uv run pytest tests/messaging
uv run pytest
bash scripts/deploy.sh
bash scripts/smoke_cloud.sh
uv run ruff check .
uv run ruff format --check .
uv run mypy src
```

Estas lineas son el arreglo `verify` de `tasks.json`, copiadas con su envoltura de codigos de salida intacta (`status=0; cmd || status=$?; test "$status" -eq N`): no las desenvuelvas.

**Checkpoint**

```bash
git add -A && git commit -m "E2-T2: Crear worker de mensajeria y WhatsApp"
git tag step-11-messaging-whatsapp
git ls-files --error-unmatch src/lockus/messaging/worker.py
```

Ejecuta ambos tras el ultimo `Verify` en verde y antes de la tarea siguiente. El tag es el destino de rollback (`git reset --hard` a este tag si la siguiente tarea falla). Copia el `checkpoint` de `tasks.json`; si falta, detente y reporta.

### `E2-T3` — Crear metering de consumo, presupuestos y kill switch

**Depends on:** `E2-T2` · **Priority:** p0 — metadata para recortes de alcance, no un orden de ejecucion

**Paso 12 — Consumo y FinOps: tarifas, usage_events, presupuestos, rollups y kill switch.** El costo es un calculo sobre `rate_cards` versionadas, nunca un numero en codigo. Lockus ve cantidades; JOIN ve costos reales. Las tarifas de WhatsApp Mexico quedan `pending_official_rate` hasta que el super_admin cargue el CSV oficial. Presupuesto y kill switch se evaluan DENTRO del worker antes de llamar al proveedor.

Detalle de implementacion (lo que el paso exige construir):

Tablas de §4: `rate_cards`, `usage_events` (append-only salvo purga: trigger `forbid_update_delete_unless_purge()`), `usage_daily_rollups`, `budgets`, `infra_cost_entries`. `finops/rate_cards.json` + `seed_rate_cards(session)` (idempotente por `(provider, key, country, component, effective_from)`) cargan, con `verified_at` `2026-10-27` y `source_url` `https://developers.openai.com/api/docs/pricing`, las tarifas OpenAI verificadas en USD por 1M de tokens (entrada / entrada en cache / salida): `gpt-6-luna` 0.10 / 0.01 / 0.50 (tool-calling NO confirmado), `gpt-6.1-terra` 1.00 / 0.05 / 5.00, `gpt-6.1-sol` 2.00 / 0.10 / 10.00, `gpt-5.4-mini` 0.75 / 0.075 / 4.50; y para `meta_whatsapp`, pais `MX`, las categorias `marketing`, `utility`, `authentication` y `service` con `price_usd` NULL y `status='pending_official_rate'` (las tarifas de Mexico NO estan verificadas: no se inventan; el super_admin las carga desde el CSV oficial de Meta, HUMAN CHECK). Los IDs de modelo viven en esos datos y en `OPENAI_MODEL`, nunca en codigo Python.

Costo: `record_message_usage(...)` tras cada `sent` inserta un `usage_events` (`kind='whatsapp_message'`, categoria de la plantilla o `service`, `direction='outbound'`, pais derivado del prefijo, `source_type='outbound_message'`, `source_id`; unico por `(source_type, source_id)` → idempotente). Si la tarifa vigente tiene precio: `cost_estimated_usd = quantity × price`, `cost_status='estimated'`; si esta pendiente: `cost_estimated_usd` NULL y `cost_status='pending_official_rate'`. `record_ai_usage(...)` calcula `(tokens_in × in + tokens_cached × cached + tokens_out × out) / 1_000_000` con la tarifa del modelo (`tokens_in` = tokens de entrada NO cacheados). Ejemplo fijo para prueba: gpt-6.1-terra con `tokens_in=1_000_000`, `tokens_cached=1_000_000`, `tokens_out=500_000` cuesta `3.55` USD (1.00 + 0.05 + 2.50).

Presupuestos (`budgets`): alcance (`platform`/`tenant`/`customer`), metrica (`messages`, `ai_calls`, `ai_cost_usd`, `estimated_cost_usd`), periodo (`day`/`month`), tope y accion (`alert`/`block`). Despues de consentimiento y ventana/plantilla y antes del modo prueba y del proveedor, el worker evalua el presupuesto del customer: `block` y consumo ≥ tope → outbound `blocked_by_budget`, sin llamada al proveedor, fila `audit_log` `budget.blocked` y marca `notified_period`; `alert` solo registra la alerta. `kill_switch` en `system_settings`: encendido → el worker NO reclama el outbox (las filas quedan `queued`): `drain_outbox()` devuelve `{"paused": True}` y la ruta `/internal/pubsub/push` sigue respondiendo 204. Rollups: el barrido `rollup-usage` (registrado en `src/lockus/finops/sweeps.py`, `POST /internal/sweeps/rollup-usage`) agrega por `(tenant, customer, fecha, kind, categoria, direction)` con upsert (idempotente). API (sin SQL en los routers; consultas en `finops/reports.py` para consumo por cliente y CSV, `finops/budgets.py`, `finops/rates.py` y `finops/killswitch.py`): `GET /api/v1/usage/customers` y `/usage/customers/{id}` (+ `export.csv`), `GET /api/v1/customers/{id}/summary` (en `api/v1/usage.py`: unidades y contactos via `domain.clients`, consumo del periodo via `finops/reports.py`), `budgets`, `platform-costs`, `rate-cards`, `settings/kill-switch` (`platform_costs.py` consulta `finops/reports.py`). **Lockus (admin/operator/viewer) nunca recibe campos `cost_*`**; solo cantidades. El CSV usa `csv.writer(lineterminator="\n")`, `Content-Type: text/csv; charset=utf-8`, sin BOM y exactamente esta primera linea: `date,kind,category,direction,quantity,cost_estimated_usd,cost_status` (la columna de costo se omite para roles de Lockus y el CSV de Lockus usa el encabezado `date,kind,category,direction,quantity`).

**Files**
- `src/lockus/finops/**` — nuevo: `rates.py`, `usage.py`, `budgets.py`, `rollups.py`, `killswitch.py`, `reports.py` (consultas de consumo y costos), `sweeps.py`, `seed.py`, `seed/rate_cards.json`, `csvout.py`
- `src/lockus/messaging/**` — editar: el worker aplica el kill switch (antes de reclamar) y el presupuesto (despues de consentimiento y ventana/plantilla, antes del modo prueba) y registra `usage_events` tras `sent`
- `src/lockus/api/v1/**` — nuevo: `usage.py`, `budgets.py`, `platform_costs.py`, `rate_cards.py`, `settings.py`
- `{src/lockus/db/models/finops.py,migrations/versions/**}` — editar: `models/finops.py` + revision emitida por `uv run alembic revision --autogenerate -m "finops"` (trigger de `usage_events`)
- `tests/finops/**` — nuevo: `test_usage_cost.py`, `test_budgets_killswitch.py`, `test_rate_cards_api.py`, `test_rollups_csv.py`

**Acceptance**

Copiado de `acceptance` en `tasks.json` (identico salvo el enfasis). Cada criterio lo decide un comando de abajo, en esta maquina, durante la construccion.

1. **WHEN** a message becomes `sent` **THE SYSTEM SHALL** insert exactly one `usage_events` row for it, a replay of the same send SHALL not add another, and while the WhatsApp rate is `pending_official_rate` that row SHALL have `cost_estimated_usd` NULL and `cost_status` `pending_official_rate`.
2. **WHEN** `record_ai_usage` runs for model `gpt-6.1-terra` with 1000000 uncached input tokens, 1000000 cached input tokens and 500000 output tokens **THE SYSTEM SHALL** store `cost_estimated_usd` equal to 3.55.
3. **WHEN** a customer's budget with action `block` has consumption at or above its limit **THE SYSTEM SHALL** mark the next outbound `blocked_by_budget`, make no provider call and write an `audit_log` row `budget.blocked`, and with action `alert` it SHALL still send.
4. **WHEN** the `kill_switch` setting is enabled **THE SYSTEM SHALL** leave queued outbound rows untouched and report `paused`, and WHEN it is disabled THE SYSTEM SHALL send them.
5. **WHEN** a Lockus `admin` calls any usage endpoint **THE SYSTEM SHALL** return quantities with no key starting `cost`, WHEN that admin calls `POST /api/v1/rate-cards` THE SYSTEM SHALL return 403, and WHEN a `super_admin` posts a new rate THE SYSTEM SHALL close the previous card's `effective_to` and keep earlier usage rows pointing at their original `rate_card_ids`.
6. **WHEN** `POST /internal/sweeps/rollup-usage` runs twice **THE SYSTEM SHALL** leave `usage_daily_rollups` equal to the sums of `usage_events` per tenant, customer, date, kind, category and direction, and the CSV export SHALL start with the line `date,kind,category,direction,quantity` for Lockus roles.

**Verify** — cada comando, en orden, desde la raiz del proyecto. Cada uno sale 0 cuando la tarea es correcta; que el ultimo salga 0 la completa.

```bash
bash scripts/proxy_up.sh
uv run alembic upgrade head
uv run alembic check
uv run pytest tests/finops
uv run pytest
status=0; grep -rnE 'gpt-[0-9]' src --include='*.py' || status=$?; test "$status" -eq 1
uv run ruff check .
uv run ruff format --check .
uv run mypy src
```

Estas lineas son el arreglo `verify` de `tasks.json`, copiadas con su envoltura de codigos de salida intacta (`status=0; cmd || status=$?; test "$status" -eq N`): no las desenvuelvas.

**Checkpoint**

```bash
git add -A && git commit -m "E2-T3: Crear metering de consumo, presupuestos y kill switch"
git tag step-12-finops
git ls-files --error-unmatch src/lockus/finops/rate_cards.json
```

Ejecuta ambos tras el ultimo `Verify` en verde y antes de la tarea siguiente. El tag es el destino de rollback (`git reset --hard` a este tag si la siguiente tarea falla). Copia el `checkpoint` de `tasks.json`; si falta, detente y reporta.

### `E2-T4` — Crear base del panel, tokens y prueba de contraste

**Depends on:** `E1-T6` · **Priority:** p0 — metadata para recortes de alcance, no un orden de ejecucion

**Paso 13 — Panel base: tokens de diseno, layout, login, guardia de rutas, tipos OpenAPI y prueba de contraste.** El panel se sirve desde la misma API (mismo origen, cookies httpOnly, sin CORS). Los tokens son la fuente unica de color: el test de contraste los parsea del CSS, no de una copia en TS. Los tipos del API se generan desde el OpenAPI exportado; no se escriben a mano. Sin logo → texto `LOCKUS`.

Detalle de implementacion (lo que el paso exige construir):

Instalar los paquetes que la investigacion no verifico (versiones: "verify before install"; quedan fijadas en `pnpm-lock.yaml` y se anotan en el mensaje del commit): `pnpm --filter lockus-web add -D jsdom @testing-library/dom @testing-library/jest-dom @types/react @types/react-dom @types/node` y `pnpm --filter lockus-web add @hookform/resolvers`.

Ya existen (emitidos en §19.6, ya presentes en la raiz del proyecto): `frontend/index.html`, `frontend/public/brand/README.md` (instrucciones del logo; el archivo `lockus-logo.png` lo pone el usuario), `frontend/src/styles/tokens.css` y `contrast-pairs.json` (valores finales en §7). `app.css` hace `@import "tailwindcss";` e `@import "./tokens.css";` y asigna `data-theme` desde `localStorage` (`light`|`dark`|ausente = sistema). `contrast.test.ts` lee `src/styles/tokens.css` con `node:fs` (`readFileSync`, sin `?raw`; `css: false` de vitest no lo afecta) y parsea (bloques `:root`, `:root[data-theme="dark"]` y el `@media (prefers-color-scheme: dark)`), calcula la razon de contraste WCAG 2.x (luminancia relativa con linealizacion sRGB) para cada par de `contrast-pairs.json` en los TRES bloques y exige ≥ `minimum.text` (4.5) para texto y ≥ `minimum.component` (3.0) para componentes; ademas exige que el bloque `@media` y el `[data-theme="dark"]` tengan exactamente los mismos valores (fuente unica).

`lockus smoke --service platform-api --get clientes --expect '<div id="root">'` (extension de `commands/smoke.py` del paso 2) arranca el servicio con `lockus serve`, espera `/healthz`, hace GET de `/` + RELPATH (el argumento va SIN barra inicial: Git Bash en Windows convierte un argumento que empieza con `/` en una ruta de Windows) y exige que el cuerpo contenga el texto; sale 0/1. No necesita BD (`/clientes` es estatico y `/healthz` no toca Postgres); usa el entorno de `.env` (`ENVIRONMENT=local`) y el `frontend/dist` real recien construido. Es lo que prueba que el panel construido SI se sirve desde este paso.

Cliente API: `lib/api/client.ts` envuelve `fetch` con `credentials: "same-origin"`, lee la cookie `lockus_csrf` y la envia en `X-CSRF-Token` en toda mutacion, y convierte errores problem+json en `ApiError`. Tipos: `uv run lockus export-openapi --out frontend/openapi.json` y `pnpm web:types` generan `frontend/src/lib/api/schema.d.ts` (se versiona). Router (`react-router`): rutas de §6; `RequireAuth` redirige a `/login?next=<ruta codificada>`; el login usa `react-hook-form` + `zod`; mensajes en es-MX. Logo: `Logo.tsx` intenta `/brand/lockus-logo.png`; si falla (`onError`) muestra el texto `LOCKUS` (fallback documentado). Plataforma: `platform_api` monta `STATIC_DIR` (default `frontend/dist`) SOLO si el directorio existe; `tests/test_static_mount.py` NO lee el `frontend/dist` real: crea su propio directorio en `tmp_path` (con `index.html` y `assets/app.js`) y lo asigna con `monkeypatch.setenv("STATIC_DIR", ...)` y `get_settings.cache_clear()`; sin directorio la app arranca sin montaje (si no existe arranca igual, sin montaje y sin excepcion) y lo sirve en `/` con fallback a `index.html` para rutas que no empiezan por `/api`, `/webhooks`, `/internal`, `/healthz`, `/readyz`; `GET /api/v1/ruta-inexistente` sigue siendo 404 problem+json.

**Files**
- `frontend/src/**` — nuevo: `main.tsx`, `app/` (providers, `routes.tsx`, `AppLayout.tsx`, `guard.tsx`), `features/auth/` (login y la pantalla `/cambiar-contrasena`), `lib/` (cliente API con CSRF, tipos generados `lib/api/schema.d.ts`), `components/brand/Logo.tsx`, `styles/app.css`
- `frontend/tests/**` — nuevo: `contrast.test.ts`, `route-guard.test.tsx`, `logo-fallback.test.tsx`
- `src/lockus/services/**` — editar: `platform_api` monta `STATIC_DIR` con fallback SPA; ruta `/api/*` desconocida → 404 problem+json
- `src/lockus/commands/{export_openapi,smoke}.py` — `export_openapi.py` nuevo (`lockus export-openapi --out <ruta>`); `smoke.py` se edita para aceptar `--get RELPATH --expect TEXT`
- `tests/test_static_mount.py` — nuevo: prueba del montaje estatico y del fallback SPA

**Acceptance**

Copiado de `acceptance` en `tasks.json` (identico salvo el enfasis). Cada criterio lo decide un comando de abajo, en esta maquina, durante la construccion.

1. **WHEN** `pnpm --filter lockus-web test` runs **THE SYSTEM SHALL** pass `tests/contrast.test.ts`, which asserts every pair in `contrast-pairs.json` reaches at least 4.5 for text and 3.0 for components in the light, dark and media-query token blocks.
2. **WHEN** the `[data-theme="dark"]` block and the `@media (prefers-color-scheme: dark)` block of `tokens.css` differ in any token value **THE SYSTEM SHALL** fail `tests/contrast.test.ts`.
3. **WHEN** an unauthenticated visitor opens `/clientes` **THE SYSTEM SHALL** navigate to `/login?next=%2Fclientes`, and WHEN `GET /api/v1/auth/me` answers 200 THE SYSTEM SHALL render the layout instead.
4. **WHEN** `/brand/lockus-logo.png` fails to load **THE SYSTEM SHALL** render the text `LOCKUS` in its place.
5. **WHEN** `STATIC_DIR` points to a directory containing `index.html` (the test builds its own temporary one) **THE SYSTEM SHALL** answer `GET /` and `GET /clientes` with 200 `text/html` and `GET /api/v1/ruta-inexistente` with 404 `application/problem+json`, and WHEN `uv run lockus smoke --service platform-api --get clientes --expect '<div id="root">'` runs against the built default `frontend/dist` THE SYSTEM SHALL exit 0.
6. **WHEN** `pnpm --filter lockus-web typecheck` and `pnpm --filter lockus-web lint` run **THE SYSTEM SHALL** exit 0 with `src/lib/api/schema.d.ts` generated from the exported OpenAPI document, and WHEN `bash scripts/deploy.sh` and `bash scripts/smoke_cloud.sh panel` run THE SYSTEM SHALL exit 0 with the four deployed services answering `/healthz`.

**Verify** — cada comando, en orden, desde la raiz del proyecto. Cada uno sale 0 cuando la tarea es correcta; que el ultimo salga 0 la completa.

```bash
pnpm install
bash scripts/proxy_up.sh
uv run lockus export-openapi --out frontend/openapi.json
pnpm --filter lockus-web gen:api
pnpm --filter lockus-web typecheck
pnpm --filter lockus-web lint
pnpm --filter lockus-web test
pnpm --filter lockus-web build
uv run lockus smoke --service platform-api --get clientes --expect '<div id="root">'
uv run pytest tests/test_static_mount.py
uv run pytest
bash scripts/deploy.sh
bash scripts/smoke_cloud.sh panel
uv run ruff check .
uv run ruff format --check .
uv run mypy src
```

Estas lineas son el arreglo `verify` de `tasks.json`, copiadas con su envoltura de codigos de salida intacta (`status=0; cmd || status=$?; test "$status" -eq N`): no las desenvuelvas.

**Checkpoint**

```bash
git add -A && git commit -m "E2-T4: Crear base del panel, tokens y prueba de contraste"
git tag step-13-panel-base
git ls-files --error-unmatch frontend/src/lib/api/schema.d.ts
```

Ejecuta ambos tras el ultimo `Verify` en verde y antes de la tarea siguiente. El tag es el destino de rollback (`git reset --hard` a este tag si la siguiente tarea falla). Copia el `checkpoint` de `tasks.json`; si falta, detente y reporta.

### `E2-T5` — Crear pantallas operativas del panel

**Depends on:** `E2-T2`, `E2-T3`, `E2-T4` · **Priority:** p0 — metadata para recortes de alcance, no un orden de ejecucion

**Paso 14 — Panel: pantallas operativas (clientes, unidades, contactos, reglas, plantillas, mensajes).** Mismas reglas en todas las pantallas: tres estados, enmascarado por rol, errores como texto, teclado completo. Solo se usan tipos generados del OpenAPI; si falta un campo, se corrige el backend y se regeneran los tipos, no se castea a `any`.

Detalle de implementacion (lo que el paso exige construir):

Implementar las pantallas de §6 para clientes (lista + detalle con pestañas Unidades, Contactos, Consentimientos, Consumo), unidades, contactos, reglas, plantillas y mensajes/conversaciones, consumiendo SOLO los tipos generados de `lib/api/schema.d.ts`. Reglas transversales:

- Estado de datos con `@tanstack/react-query`; tablas con `@tanstack/react-table`; filtros y cursor en la URL (`?cursor=`, `?q=`); boton "Siguiente" usa `next_cursor`.
- Cada lista y cada superficie asincrona tiene los TRES estados: carga (`role="status"` con esqueleto), vacio (texto propio de la pantalla + accion) y error (`role="alert"` con boton "Reintentar").
- Formularios con `react-hook-form` + `zod`: telefono E.164 con el mensaje exacto `Teléfono inválido (formato E.164, ej. +5215512345678)`; errores como texto asociado al campo (`aria-describedby`), nunca solo color.
- `MaskedPhone` muestra `+52xxxxxxx5678` para el rol `viewer` (misma regla que `mask_phone` del backend: 3 primeros y 4 ultimos caracteres) y el numero completo para `admin`/`operator`.
- Teclado completo: tabla navegable, dialogos con foco atrapado y retorno de foco, enlace "Saltar al contenido"; objetivos tactiles ≥ 24×24 px; respeta `prefers-reduced-motion`.
- Pruebas con Testing Library y `fetch` simulado (`vi.stubGlobal`); sin red real.

**Files**
- `frontend/src/features/**` — nuevo: `customers/`, `units/`, `contacts/`, `rules/`, `templates/`, `messages/`
- `frontend/src/components/**` — nuevo: `DataTable`, `FormField`, `EmptyState`, `ErrorState`, `Skeleton`, `MaskedPhone`, `ConfirmDialog`
- `frontend/src/app/routes.tsx` — editar: registra las rutas de §6 (el layout `app/AppLayout.tsx` lo crea el paso 13)
- `frontend/tests/**` — nuevo: `screens-states.test.tsx`, `forms-validation.test.tsx`, `masking.test.tsx`, `keyboard.test.tsx`

**Acceptance**

Copiado de `acceptance` en `tasks.json` (identico salvo el enfasis). Cada criterio lo decide un comando de abajo, en esta maquina, durante la construccion.

1. **WHEN** each list screen renders with a pending request, an empty response and a 500 response **THE SYSTEM SHALL** show an element with `role="status"`, the screen's empty-state text, and an element with `role="alert"` containing a `Reintentar` button respectively.
2. **WHEN** a contact form is submitted with the phone `5512345678` **THE SYSTEM SHALL** show `Teléfono inválido (formato E.164, ej. +5215512345678)` beside the field and send no request.
3. **WHEN** a `viewer` opens the contacts list **THE SYSTEM SHALL** render phones as `+52xxxxxxx5678` for `+5215512345678`, and for `admin` it SHALL render the full number.
4. **WHEN** the user presses `Siguiente` on a paginated list **THE SYSTEM SHALL** request the URL carrying the previous response's `next_cursor`.
5. **WHEN** a dialog opens and closes via keyboard only **THE SYSTEM SHALL** move focus into the dialog and return it to the element that opened it.

**Verify** — cada comando, en orden, desde la raiz del proyecto. Cada uno sale 0 cuando la tarea es correcta; que el ultimo salga 0 la completa.

```bash
uv run lockus export-openapi --out frontend/openapi.json
pnpm --filter lockus-web gen:api
pnpm --filter lockus-web typecheck
pnpm --filter lockus-web lint
pnpm --filter lockus-web test
pnpm --filter lockus-web build
```

Estas lineas son el arreglo `verify` de `tasks.json`, copiadas con su envoltura de codigos de salida intacta (`status=0; cmd || status=$?; test "$status" -eq N`): no las desenvuelvas.

**Checkpoint**

```bash
git add -A && git commit -m "E2-T5: Crear pantallas operativas del panel"
git tag step-14-panel-operations
git ls-files --error-unmatch frontend/src/components/DataTable.tsx
```

Ejecuta ambos tras el ultimo `Verify` en verde y antes de la tarea siguiente. El tag es el destino de rollback (`git reset --hard` a este tag si la siguiente tarea falla). Copia el `checkpoint` de `tasks.json`; si falta, detente y reporta.

### `E2-T6` — Crear pantallas de consumo y super_admin con E2E

**Depends on:** `E2-T3`, `E2-T5` · **Priority:** p1 — metadata para recortes de alcance, no un orden de ejecucion

**Paso 15 — Panel: consumo, presupuestos, usuarios, auditoria y consola super_admin.** Este paso cierra el panel y deja la consola de pruebas operativa. Las vistas de Lockus nunca muestran costos reales; super_admin los ve y el break-glass es siempre visible. `seed-dev` solo corre en local y alimenta el E2E; los e2e no necesitan ningun secreto real.

Detalle de implementacion (lo que el paso exige construir):

Instalar la dependencia de accesibilidad no verificada ("verify before install"): `pnpm --filter lockus-web add -D @axe-core/playwright`.

Backend (los routers no contienen SQL: llaman a `finops/reports.py`, `ops/health.py` y `ops/test_console.py`; `simulate-inbound` llama a `queue.inbox.enqueue` desde `ops/test_console.py`; `runs/{id}` y `trace/{gps_event_id}` consultan en `ops/test_console.py`; todo super_admin salvo indicacion): `GET /api/v1/dashboard/summary` (admin/operator/viewer: mensajes de hoy, errores/`failed`/`dead`, presupuesto consumido, estado de salud, eventos de las ultimas 24 h); `GET /api/v1/platform/health` (colas pendientes/dead, ultimo evento por integracion, particion del mes siguiente presente, kill switch); consola de pruebas `POST /api/v1/test-console/replay` (reproduce `wialon_raw_payloads` almacenados como `test_runs`, devuelve `{test_run_id, inbox_created}`), `POST /api/v1/test-console/simulate-inbound` (crea un `inbox_events` Meta sintetico), `GET /api/v1/test-console/runs/{id}` (resultados: outbound creados por estado y `cost_estimated_usd` sumado de sus `usage_events`) y `GET /api/v1/test-console/trace/{gps_event_id}` (traza extremo a extremo); admin con `users.can_use_test_mode` puede usar replay solo contra numeros de `test_numbers`. `GET /api/v1/audit-log` (admin del tenant: su tenant; super_admin: plataforma).

`lockus seed-dev [--reset]` (solo si `ENVIRONMENT=local`; si no sale 1) crea el tenant `lockus` ("LOCKUS"), usuarios `super@example.com`, `admin@example.com`, `operator@example.com`, `viewer@example.com` con la contrasena `SEED_DEV_PASSWORD`, clientes y contactos de ejemplo (telefonos `+5215500000001` en adelante, ficticios), unidades de las fixtures, una regla, una plantilla `approved` y eventos de uso. `lockus seed-reference` ejecuta `seed_rate_cards` (idempotente).

Panel: Resumen, Consumo y reportes (grafica con `recharts`, filtros de periodo, descarga CSV), Presupuestos, Usuarios, Auditoria y, solo `super_admin`: Costos de plataforma, Tarifas (carga de nueva version), Salud, Consola de pruebas, Break-glass (solicitud con motivo; banner permanente y visible mientras haya un grant activo). Las rutas de super_admin tienen guardia en el router Y el backend responde 403 a otros roles. E2E (`frontend/tests/e2e/`, Playwright contra `lockus serve` en el puerto 8765, ver `playwright.config.ts`, que carga `../.env`; los specs leen `process.env.SEED_DEV_PASSWORD` y `webServer.env` se lo pasa al servidor): `consumo.spec.ts` (login admin → Clientes → Consumo → descarga CSV con el encabezado de §5) y `a11y.spec.ts` (`@axe-core/playwright` sobre Login, Clientes y Consumo: 0 violaciones).

**Files**
- `frontend/src/{features,app}/**` — nuevo: `features/` `dashboard/`, `integrations/` (ruta `/integraciones`), `usage/`, `budgets/`, `users/`, `audit/`, `platform/` (costos, tarifas, salud), `test-console/`, `break-glass/`; editar `app/routes.tsx` y `app/AppLayout.tsx` (navegacion y banner de break-glass)
- `src/lockus/{api/v1/**,finops/reports.py,ops/__init__.py,ops/health.py,ops/test_console.py}` — nuevo: routers `dashboard.py` (`GET /dashboard/summary`), `platform_health.py`, `test_console.py`, `audit.py`; consultas de lectura en `finops/reports.py` (conteos del dashboard y consumo; el paso 12 la crea y este paso la extiende) `ops/__init__.py`, `ops/health.py` (salud de plataforma, estadisticas de colas y listado de auditoria) y `ops/test_console.py` (consola de pruebas); los routers solo las llaman
- `src/lockus/commands/seed.py` — nuevo: `lockus seed-reference` (tarifas) y `lockus seed-dev [--reset]` (solo `ENVIRONMENT=local`)
- `tests/web_api/**` — nuevo: `test_console_api.py`, `test_dashboard_api.py`, `test_audit_api.py`
- `frontend/tests/**` — nuevo: `superadmin-guard.test.tsx` y los e2e `e2e/consumo.spec.ts`, `e2e/a11y.spec.ts`

**Acceptance**

Copiado de `acceptance` en `tasks.json` (identico salvo el enfasis). Cada criterio lo decide un comando de abajo, en esta maquina, durante la construccion.

1. **WHEN** a Lockus `admin` without `can_use_test_mode` calls a route under `/api/v1/test-console/`, or any Lockus role calls a route under `/api/v1/platform/`, **THE SYSTEM SHALL** return 403 `forbidden`, and WHEN a `super_admin` calls `POST /api/v1/test-console/replay` with two stored payloads THE SYSTEM SHALL return a `test_run_id` and `inbox_created` equal to 2.
2. **WHEN** the replayed events have been processed **THE SYSTEM SHALL** return from `GET /api/v1/test-console/runs/{id}` the outbound counts by status and the summed estimated cost of their `usage_events`.
3. **WHEN** `uv run lockus seed-dev --reset` runs with `ENVIRONMENT=local` **THE SYSTEM SHALL** exit 0 and leave the four seeded users able to log in, WHEN `uv run lockus seed-reference` runs twice THE SYSTEM SHALL exit 0 both times without duplicating rate cards, and `seed-dev` with `ENVIRONMENT` set to `cloud` SHALL exit 1 and change nothing.
4. **WHEN** the Playwright suite runs against the built panel and `lockus serve` **THE SYSTEM SHALL** pass the admin consumption flow and download a CSV whose first line is `date,kind,category,direction,quantity`.
5. **WHEN** `@axe-core/playwright` scans the Login, Clientes and Consumo screens **THE SYSTEM SHALL** report zero violations.
6. **WHEN** a Lockus `admin` opens a `super_admin` route **THE SYSTEM SHALL** redirect to the dashboard, and WHILE a break-glass grant is active THE SYSTEM SHALL show the persistent banner naming its expiry.

**Verify** — cada comando, en orden, desde la raiz del proyecto. Cada uno sale 0 cuando la tarea es correcta; que el ultimo salga 0 la completa.

```bash
bash scripts/proxy_up.sh
uv run alembic upgrade head
uv run alembic check
uv run pytest tests/web_api
uv run lockus seed-reference
uv run lockus seed-reference
uv run lockus seed-dev --reset
uv run lockus export-openapi --out frontend/openapi.json
pnpm --filter lockus-web gen:api
pnpm --filter lockus-web typecheck
pnpm --filter lockus-web lint
pnpm --filter lockus-web test
pnpm --filter lockus-web build
pnpm --filter lockus-web e2e
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run mypy src
```

Estas lineas son el arreglo `verify` de `tasks.json`, copiadas con su envoltura de codigos de salida intacta (`status=0; cmd || status=$?; test "$status" -eq N`): no las desenvuelvas.

**Checkpoint**

```bash
git add -A && git commit -m "E2-T6: Crear pantallas de consumo y super_admin con E2E"
git tag step-15-panel-consumption-admin
git ls-files --error-unmatch src/lockus/commands/seed.py
```

Ejecuta ambos tras el ultimo `Verify` en verde y antes de la tarea siguiente. El tag es el destino de rollback (`git reset --hard` a este tag si la siguiente tarea falla). Copia el `checkpoint` de `tasks.json`; si falta, detente y reporta.

### `E2-T7` — Crear gateway de IA, herramientas y autorizacion

**Depends on:** `E2-T2`, `E2-T3` · **Priority:** p0 — metadata para recortes de alcance, no un orden de ejecucion

**Paso 16 — Gateway de IA, agent loop, herramientas de solo lectura y autorizacion.** La seguridad de la ubicacion es lo primero: `authorize_unit_access` es deny-by-default y esta antes de cualquier lectura; el modelo solo ve alias autorizados. Gateway unico, modelo solo en config, herramientas read-only, todo auditado y con tope de gasto. Si algo falla, se deriva a un humano con el texto fijo.

Detalle de implementacion (lo que el paso exige construir):

UN solo gateway (`ai/gateway.py::answer_inbound(session, inbound_message)`); ninguna otra parte del codigo importa `openai`. `OpenAIResponsesClient` usa la **Responses API** del SDK `openai` (los items `function_call` y `function_call_output` se emparejan por `call_id`; sin `store`), con `model=settings.OPENAI_MODEL` (el ID de modelo vive SOLO en configuracion), `instructions=` el contenido de `ai/prompts/system_v1.md` (versionado en el repo; sin RAG) y `timeout=AI_TIMEOUT_SECONDS`. Los nombres exactos de parametros de la Responses API no se verificaron en esta sesion: "verify before install" contra la documentacion del SDK pinneado y el HUMAN CHECK de OpenAI. Todo el flujo se prueba con `FakeAIClient` (script de respuestas/llamadas a herramientas), nunca con red.

Herramientas (solo lectura): `get_unit_status(unit_ref)`, `get_last_position(unit_ref)`, `get_recent_events(unit_ref, limit<=10)`, `list_my_units()`. TODAS pasan por `authorize_unit_access(contact, unit)`, **deny-by-default**: permite solo si el contacto esta activo, su consentimiento vigente es opt_in, existe un `unit_access_grants` sin revocar y vigente para (contacto, unidad), y la unidad esta asignada hoy a un customer vinculado al contacto. El modelo nunca recibe un `unit_id` interno: usa `unit_ref` (alias corto de la unidad dentro de `list_my_units`) que se resuelve SOLO dentro del conjunto autorizado. Cada llamada (autorizada o no) escribe `ai_tool_executions` (`authorized`, `args` jsonb, `result_summary`, `duration_ms`). Las herramientas corren en una transaccion `SET TRANSACTION READ ONLY`; el insert en `ai_tool_executions` se hace en una transaccion de lectura-escritura SEPARADA, despues de cerrar la transaccion read-only de la herramienta. Cada resultado incluye `data_age_seconds` y, si supera `AI_STALE_NOTICE_SECONDS`, `stale: true` y `notice` ("Dato con antigüedad de N min.").

Bucle: maximo `AI_MAX_TOOL_ITERATIONS` rondas; al excederlo → derivacion humana. Tope de gasto: antes de cada llamada se consulta el presupuesto del customer con metrica `ai_cost_usd` (default `AI_DAILY_USD_CAP_DEFAULT` por dia si no hay presupuesto propio); si esta excedido no se llama al modelo, `ai_runs.status='blocked_by_budget'` y se responde el texto de derivacion. Fallos (`TimeoutError`, error de API) → mensaje de cortesia exacto `En este momento no puedo consultar tu unidad. Te paso con una persona del equipo.`, `conversations.needs_human=true`. Cada ejecucion escribe `ai_runs` (modelo desde config, `tokens_in`, `tokens_cached`, `tokens_out`, `latency_ms`, `status`) y llama a `record_ai_usage` (paso 12). Estados de `ai_runs.status`: `ok`, `handoff`, `blocked_by_budget`, `error`. La busqueda de IDs de modelo (`gpt-` + digito) escanea solo archivos `.py`; los datos (`rate_cards.json`, `scenarios.json`) quedan fuera a proposito.

**Files**
- `src/lockus/ai/**` — nuevo: `gateway.py`, `client.py` (protocolo `AIClient`, `FakeAIClient`, `OpenAIResponsesClient`), `loop.py`, `tools.py`, `authorize.py`, `handoff.py`, `prompts/system_v1.md`
- `src/lockus/messaging/**` — editar: `inbound.py` despacha texto entrante al gateway y envia la respuesta como texto libre en ventana
- `{src/lockus/db/models/ai.py,migrations/versions/**}` — editar: `models/ai.py` (`ai_runs`, `ai_tool_executions`) + el trigger `forbid_update_delete_unless_purge` sobre `ai_tool_executions` agregado A MANO en la revision (como en `usage_events`) + revision emitida por `uv run alembic revision --autogenerate -m "ai runs"`
- `tests/ai/**` — nuevo: `test_agent_loop.py`, `test_authorization_negative.py`, `test_budget_fallback.py`, `test_readonly_tools.py`

**Acceptance**

Copiado de `acceptance` en `tasks.json` (identico salvo el enfasis). Cada criterio lo decide un comando de abajo, en esta maquina, durante la construccion.

1. **WHEN** an inbound text from a contact with an active grant on unit U is answered and `FakeAIClient` scripts a `get_last_position` call for U **THE SYSTEM SHALL** run the tool, return its output as a `function_call_output` with the same `call_id`, send a free-form reply inside the open window, and store one `ai_runs` row and one `ai_tool_executions` row with `authorized` true.
2. **WHEN** the model requests a unit whose grant is missing, revoked, expired, belongs to another contact, another customer or another tenant **THE SYSTEM SHALL** record `authorized` false, return `not_authorized` to the model, and the reply SHALL not contain that unit's name or position (six parametrized cases).
3. **WHEN** a tool result is older than `AI_STALE_NOTICE_SECONDS` **THE SYSTEM SHALL** include `stale` true, `data_age_seconds` and the `notice` text in the tool output.
4. **WHEN** the customer's daily AI cap is reached **THE SYSTEM SHALL** make no call to the AI client, store `ai_runs.status='blocked_by_budget'` and reply with the handoff text.
5. **WHEN** the AI client raises a timeout or an API error, or the loop exceeds `AI_MAX_TOOL_ITERATIONS`, **THE SYSTEM SHALL** send `En este momento no puedo consultar tu unidad. Te paso con una persona del equipo.` and set `conversations.needs_human` true.
6. **WHEN** a tool attempts any write inside its transaction **THE SYSTEM SHALL** fail with a read-only error, and a search of the Python files under `src` for `gpt-` followed by a digit SHALL find nothing, and WHEN `bash scripts/deploy.sh` and `bash scripts/smoke_cloud.sh` run THE SYSTEM SHALL exit 0 with the four deployed services answering `/healthz`.

**Verify** — cada comando, en orden, desde la raiz del proyecto. Cada uno sale 0 cuando la tarea es correcta; que el ultimo salga 0 la completa.

```bash
bash scripts/proxy_up.sh
uv run alembic upgrade head
uv run alembic check
uv run pytest tests/ai
status=0; grep -rnE 'gpt-[0-9]' src --include='*.py' || status=$?; test "$status" -eq 1
uv run pytest
bash scripts/deploy.sh
bash scripts/smoke_cloud.sh
uv run ruff check .
uv run ruff format --check .
uv run mypy src
```

Estas lineas son el arreglo `verify` de `tasks.json`, copiadas con su envoltura de codigos de salida intacta (`status=0; cmd || status=$?; test "$status" -eq N`): no las desenvuelvas.

**Checkpoint**

```bash
git add -A && git commit -m "E2-T7: Crear gateway de IA, herramientas y autorizacion"
git tag step-16-ai-gateway
git ls-files --error-unmatch src/lockus/ai/authorize.py
```

Ejecuta ambos tras el ultimo `Verify` en verde y antes de la tarea siguiente. El tag es el destino de rollback (`git reset --hard` a este tag si la siguiente tarea falla). Copia el `checkpoint` de `tasks.json`; si falta, detente y reporta.

### `E2-T8` — Crear Scheduler, alertas, presupuesto y CI/CD

**Depends on:** `E2-T6`, `E2-T7` · **Priority:** p1 — metadata para recortes de alcance, no un orden de ejecucion

**Paso 17 — Endurecimiento del entorno unico: Scheduler, alertas, presupuesto y CI/CD.** No hay entorno de produccion separado: este paso añade al entorno unico el Scheduler, las alertas, el presupuesto GCP y el despliegue manual con aprobacion. Nada de esto se aplica solo: `terraform apply` y los despliegues los hace una persona (o el job aprobado). El CI no usa Docker local (el servicio postgres es un contenedor del runner).

Detalle de implementacion (lo que el paso exige construir):

**Hay UN SOLO entorno en GCP: este paso endurece ese mismo entorno, no crea otro.** Cuando se habilita un proveedor real (Meta, Wialon u OpenAI) el entorno unico pasa a contener datos reales; habilitar cada proveedor es un HUMAN CHECK con criterio observable (§20.1), no un paso de la construccion.

Terraform (mismo codigo y mismo estado; la variable `db_high_availability` ya existe con default `false` y puede activarse despues sin rediseño): **Cloud Scheduler** con un job por barrido (`requeue-stale-inbox`, `requeue-stale-outbox`, `requeue-stale-sending`, `rollup-usage`, `ensure-partitions`, `silence-check`, `retention`) que llama a `/internal/sweeps/<nombre>` con OIDC de una cuenta de servicio dedicada; alertas (ack del webhook, silencio de Wialon, DLQ no vacia, errores 5xx, uptime check de `/readyz`) y `google_billing_budget` con umbrales. Nunca valores secretos en `.tf`. Reversa de un mal despliegue: las revisiones de Cloud Run se revierten con `gcloud run services update-traffic lockus-<servicio> --to-revisions=<revision>=100` (documentado en `docs/RUNBOOKS.md`, paso 18).

`deploy.yml` (`workflow_dispatch`): un job de aprobacion manual (entorno protegido de GitHub), autenticacion con `google-github-actions/auth` por Workload Identity (sin `credentials_json`) y la ejecucion de `bash scripts/deploy.sh` (que usa `gcloud builds submit` y `gcloud run deploy`); las migraciones (`alembic upgrade head`) corren como paso previo del mismo job, nunca al arrancar el contenedor. `ci.yml` (paso 1) corre en cada push/PR exactamente: `uv sync --frozen`, `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src`, `uv run pytest --cov`, `pnpm install --frozen-lockfile`, `pnpm web:lint`, `pnpm web:typecheck` y `pnpm web:test`, con el servicio `postgres:18.6` del runner.

**Files**
- `infra/terraform/**` — editar: `scheduler.tf`, `alerts.tf`, `budget.tf` (mismo entorno unico; sin variantes dev/prod)
- `.github/workflows/**` — `deploy.yml` nuevo: aprobacion manual + Workload Identity + `bash scripts/deploy.sh`; `ci.yml` (paso 1) solo se lee
- `tests/infra/**` — editar: `test_terraform_static.py` (Scheduler, alertas, presupuesto) y nuevo `test_workflows_static.py`

**Acceptance**

Copiado de `acceptance` en `tasks.json` (identico salvo el enfasis). Cada criterio lo decide un comando de abajo, en esta maquina, durante la construccion.

1. **WHEN** `bash scripts/tf.sh fmt` and `bash scripts/tf.sh validate` run on the updated `infra/terraform` **THE SYSTEM SHALL** exit 0 on each.
2. **WHEN** `tests/infra/test_terraform_static.py` scans `infra/terraform` with text and regex checks **THE SYSTEM SHALL** find one Cloud Scheduler job for each of the seven sweeps, alert policies for webhook latency and Wialon silence, a billing budget resource, and no secret literal.
3. **WHEN** `tests/infra/test_workflows_static.py` scans `.github/workflows` with text and regex checks **THE SYSTEM SHALL** find a manual approval job and Workload Identity authentication with no `credentials_json` that run `bash scripts/deploy.sh` in `deploy.yml`, and `ci.yml` SHALL run, in order, `uv sync --frozen`, `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src`, `uv run pytest --cov`, `pnpm install --frozen-lockfile`, `pnpm web:lint`, `pnpm web:typecheck` and `pnpm web:test`.

**Verify** — cada comando, en orden, desde la raiz del proyecto. Cada uno sale 0 cuando la tarea es correcta; que el ultimo salga 0 la completa.

```bash
bash scripts/proxy_up.sh
bash scripts/tf.sh fmt
bash scripts/tf.sh validate
uv run pytest tests/infra
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run mypy src
```

Estas lineas son el arreglo `verify` de `tasks.json`, copiadas con su envoltura de codigos de salida intacta (`status=0; cmd || status=$?; test "$status" -eq N`): no las desenvuelvas.

**Checkpoint**

```bash
git add -A && git commit -m "E2-T8: Crear Scheduler, alertas, presupuesto y CI/CD"
git tag step-17-infra-cicd
git ls-files --error-unmatch .github/workflows/deploy.yml
```

Ejecuta ambos tras el ultimo `Verify` en verde y antes de la tarea siguiente. El tag es el destino de rollback (`git reset --hard` a este tag si la siguiente tarea falla). Copia el `checkpoint` de `tasks.json`; si falta, detente y reporta.

### `E2-T9` — Crear simulacros, retencion, runbooks y modelo de costos

**Depends on:** `E2-T6`, `E2-T7`, `E2-T8` · **Priority:** p1 — metadata para recortes de alcance, no un orden de ejecucion

**Paso 18 — Resiliencia y cierre: carga, simulacros de caida, retencion, runbooks y modelo de costos.** Cada caida del lado de Meta/Wialon/OpenAI/BD tiene un simulacro automatizado con fallos inyectados y un runbook. Las cifras de COSTOS.md salen de `costmodel.py`, no se teclean. La prueba de carga mide el ack del webhook (p95 < 500 ms) contra Postgres real de prueba. Al terminar, el gate completo de §20.1 debe estar en verde.

Detalle de implementacion (lo que el paso exige construir):

Simulacros (pruebas con fallos inyectados, sin servicios reales): (1) **BD caida** — el engine del ingress falla: el webhook publica el cuerpo crudo a `PUBSUB_TOPIC_INBOUND_RAW` (FakePublisher) y responde 200; si el publicador tambien falla responde 503. (2) **Meta caido** — el proveedor lanza `TransientError` siempre: los outbox llegan a `dead`, se publica al DLQ y `GET /api/v1/dashboard/summary` muestra el conteo de `dead`. (3) **Wialon caido** — `HttpWialonClient` con transporte que falla: el descubrimiento termina con error registrado y sin escribir filas parciales. (4) **OpenAI caido** — ya cubierto en el paso 16; aqui se verifica el extremo a extremo con mensaje de cortesia + `needs_human`.

Barridos (registrados en `src/lockus/ops/sweeps.py`, sin edicion de `services/`: `load_all()` los descubre): `silence-check` (si una integracion activa no recibio `inbox_events` en `SILENCE_ALERT_MINUTES`, escribe `audit_log` `integration.silent` y marca la alerta en `system_settings` `silence_alerts`; idempotente por integracion y ventana) y `retention` (purga con `SET LOCAL lockus.allow_purge='on'`: `wialon_raw_payloads` y payloads de `inbox_events` > `RETENTION_RAW_DAYS`; particiones de `gps_events` mas antiguas que `RETENTION_GPS_MONTHS` y de `outbound_messages` mas antiguas que `RETENTION_MESSAGES_MONTHS` se separan y eliminan, y las filas de `inbound_messages` mas antiguas que `RETENTION_MESSAGES_MONTHS` se borran; `usage_events` > `RETENTION_USAGE_MONTHS`; NUNCA `audit_log`). Se prueban con reloj inyectado.

Carga: `lockus load-test --requests N --concurrency C` levanta `integration-ingress` (como `smoke`), ejecuta primero `alembic upgrade head` contra `TEST_DATABASE_URL` (via `child_env`; asi no depende de que pytest haya corrido antes) y despues fuerza `DATABASE_URL=$TEST_DATABASE_URL` en el subproceso (entorno armado con `child_env` de `core/config.py`) (y se niega si no termina en `_test`), crea su propio tenant, integracion y unidad de prueba y los borra al terminar, dispara N webhooks Wialon con la clave `LOADTEST_WEBHOOK_KEY` (se pasa al subproceso por `child_env` y se registra como `webhook_secret_ref` de la integracion de prueba), mide la latencia de cada respuesta e imprime JSON `{"requests","errors","p50_ms","p95_ms"}`; sale 1 si `errors > 0` o `p95_ms >= LOAD_P95_MS` (default 500). Modelo de costos: `lockus cost-model --scenario 0.1x|1x|10x` imprime, con los supuestos fijos de §16 (mensajes 112500 / 1125000 / 11250000 al mes; consultas IA 2000 / 20000 / 200000 al mes; por consulta 3000 tokens de entrada no cacheados, 1000 cacheados, 400 de salida; tarifa de `gpt-6.1-terra` de `rate_cards.json`; el ID del modelo del escenario vive en el archivo de datos `src/lockus/ops/scenarios.json`, no en codigo `.py`), el costo IA mensual estimado y la cantidad de mensajes por categoria con costo "pendiente (tarifa oficial MX)". Resultados esperados de la parte IA: `10.10`, `101.00` y `1010.00` USD. `docs/COSTOS.md` contiene los 3 escenarios con formulas, el costo de la instancia Cloud SQL unica (mientras este encendida; apagada sigue cobrando almacenamiento e IP; cifras UNVERIFIED hasta validar en la calculadora), supuestos marcados como ilustrativos, tarifas con fecha y URL (§11) y las cifras GCP marcadas "indicativo — validar en la calculadora"; `test_docs_costs.py` exige que cada numero de la tabla de IA coincida con la salida de `costmodel.py`. `RUNBOOKS.md` tiene un runbook por caida (BD, Meta, Wialon, OpenAI, DLQ no vacia, silencio de Wialon, kill switch, rotacion de secretos, restauracion PITR). `SALIDA_A_PRODUCCION.md` replica la lista manual de §20.1 y el procedimiento de rotacion si `credential_whatsapp.env` se compartio.

**Files**
- `src/lockus/ops/**` — nuevo: `load_test.py`, `retention.py`, `silence.py`, `costmodel.py`, `sweeps.py`, `scenarios.json`
- `src/lockus/commands/**` — nuevo: `load_test.py` (`lockus load-test`), `cost_model.py` (`lockus cost-model --scenario`)
- `docs/**` — nuevo: `COSTOS.md`, `RUNBOOKS.md`, `SALIDA_A_PRODUCCION.md`
- `tests/resilience/**` — nuevo: `test_db_down_drill.py`, `test_provider_outage_drills.py`, `test_retention_silence.py`, `test_docs_costs.py`

**Acceptance**

Copiado de `acceptance` en `tasks.json` (identico salvo el enfasis). Cada criterio lo decide un comando de abajo, en esta maquina, durante la construccion.

1. **WHEN** the ingress database engine is forced to fail **THE SYSTEM SHALL** answer 200 and publish the raw body to the raw-inbound topic, and WHEN the publisher also fails it SHALL answer 503.
2. **WHEN** the WhatsApp provider raises a transient error on every attempt **THE SYSTEM SHALL** end with the outbox rows `dead`, one DLQ message per row, and the dashboard summary reporting their count.
3. **WHEN** `silence-check` runs with no inbox events for an active integration inside `SILENCE_ALERT_MINUTES` **THE SYSTEM SHALL** write one `integration.silent` audit row, and running it again in the same window SHALL write no second row.
4. **WHEN** `retention` runs with an injected clock **THE SYSTEM SHALL** remove raw payloads older than `RETENTION_RAW_DAYS` and expired partitions, and SHALL leave every `audit_log` row.
5. **WHEN** `uv run lockus load-test --requests 300 --concurrency 20` runs **THE SYSTEM SHALL** exit 0 with zero errors and `p95_ms` below `LOAD_P95_MS`.
6. **WHEN** `uv run lockus cost-model --scenario 0.1x`, `1x` and `10x` run **THE SYSTEM SHALL** print AI costs of 10.10, 101.00 and 1010.00 USD, and `docs/COSTOS.md` SHALL contain those figures.

**Verify** — cada comando, en orden, desde la raiz del proyecto. Cada uno sale 0 cuando la tarea es correcta; que el ultimo salga 0 la completa.

```bash
bash scripts/proxy_up.sh
uv run alembic upgrade head
uv run alembic check
uv run pytest tests/resilience
uv run lockus load-test --requests 300 --concurrency 20
uv run lockus cost-model --scenario 0.1x
uv run lockus cost-model --scenario 1x
uv run lockus cost-model --scenario 10x
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run mypy src
pnpm --filter lockus-web typecheck
pnpm --filter lockus-web lint
pnpm --filter lockus-web test
```

Estas lineas son el arreglo `verify` de `tasks.json`, copiadas con su envoltura de codigos de salida intacta (`status=0; cmd || status=$?; test "$status" -eq N`): no las desenvuelvas.

**Checkpoint**

```bash
git add -A && git commit -m "E2-T9: Crear simulacros, retencion, runbooks y modelo de costos"
git tag step-18-resilience-closure
git ls-files --error-unmatch docs/COSTOS.md
```

Ejecuta ambos tras el ultimo `Verify` en verde y antes de la tarea siguiente. El tag es el destino de rollback (`git reset --hard` a este tag si la siguiente tarea falla). Copia el `checkpoint` de `tasks.json`; si falta, detente y reporta.

### `E2-T10` — Crear base de conocimiento y herramienta buscar_ayuda

**Depends on:** `E2-T6`, `E2-T7` · **Priority:** p1 — metadata para recortes de alcance, no un orden de ejecucion

**Paso 19 — Base de conocimiento: el agente y el panel responden preguntas de ayuda (Wialon, funcionalidades, configuracion, preguntas frecuentes).** DECISION DEL USUARIO (2026-11-03): se reabre el Non-Goal «Base de conocimiento / RAG». Al empezar este paso, actualiza el Non-Goal en `blueprint.md` §1 (la fila pasa a «Incluido desde el paso 19; sin embeddings ni base vectorial») y la regla no negociable 8 de `CLAUDE.md` (quita «RAG» de la lista de lo que no se construye). No toques nada mas de esos textos.

Audiencias: **ambas**. Los contactos que escriben por WhatsApp y los operadores del panel hacen preguntas de ayuda. Cada articulo tiene una `audiencia` (`contacto`, `operador` o `ambos`): por WhatsApp solo se ven `contacto` y `ambos`; en el panel solo `operador` y `ambos`. Asi las guias tecnicas de configuracion no llegan a los contactos.

**CONTENIDO — regla dura.** El contenido real (documentacion de Wialon, funcionalidades, preguntas frecuentes) NO esta definido ni autorizado todavia: lo entregara el usuario. NO inventes contenido de Wialon ni copies documentacion de Gurtam (tiene derechos de autor). Las pruebas usan SOLO articulos sinteticos. `content/ayuda/` queda con una plantilla `_plantilla.md` y un `README.md` que explica el formato; ningun articulo real.

Detalle de implementacion (lo que el paso exige construir):

Tabla de articulos de ayuda, con migracion Alembic (skill `add-migration`; sigue la convencion de nombres en espanol que la BD ya adopto en la migracion `8b5f767f080b`): `titulo`, `cuerpo`, `fuente` (texto o URL que se cita), `audiencia`, `activo`, marcas de tiempo y un indice full-text de PostgreSQL con configuracion `spanish`. Los articulos son globales (sin `tenant_id`): son contenido de producto, no datos de un cliente. Sin embeddings, sin base vectorial y sin dependencias nuevas.

Herramienta de IA `buscar_ayuda` en `src/lockus/ai/tools.py` (o modulo propio si pasa de ~300 lineas): solo lectura (`SET TRANSACTION READ ONLY`), auditada en la tabla de auditoria de herramientas de IA (nombre vigente en la BD) como las demas, y no usa `authorize_unit_access` porque no toca unidades; la separacion la hace la `audiencia`. Devuelve hasta 3 fragmentos con titulo, extracto y fuente. Prompt nuevo `ai/prompts/system_v2.md` (el v1 se conserva): responde solo con lo que devuelve la herramienta, cita el articulo, y si no hay resultado dice que no sabe y deriva a una persona con el texto fijo de derivacion que ya existe (`needs_human`). Nunca devuelve ni explica valores reales de configuracion (claves, URLs internas, datos de otros clientes): los articulos son texto curado, no leen la configuracion en ejecucion. El consumo de IA de estas consultas entra al metering de finops como el resto.

Panel: endpoint de busqueda de ayuda en `api/` (protegido por `require_role`, devuelve solo `operador` y `ambos`, errores `application/problem+json`) y una pantalla «Ayuda» con buscador y resultados con su fuente (no es un chat). Consulta antes las skills `ui-ux-pro-max`, `frontend-design` y `web-design-guidelines`, respeta `tokens.css` y las reglas de `.claude/rules/frontend.md`; estados de carga, vacio y error. Regenera `schema.d.ts` con el flujo de tipos del API (`export-openapi` y `pnpm web:types`).

Comando `lockus seed-ayuda [--dry-run]` (`commands/seed_ayuda.py`, solo orquesta): lee los `.md` de `content/ayuda/` con front matter (titulo, fuente, audiencia, activo), valida y hace upsert por titulo; con `--dry-run` valida y no escribe. Editar articulos desde el panel (CRUD para super_admin) queda FUERA de este paso.

**Files**
- `migrations/versions/**` y `src/lockus/db/models/**` — nuevo: tabla de articulos de ayuda
- `src/lockus/ai/**` — nuevo: herramienta `buscar_ayuda`, `prompts/system_v2.md`
- `src/lockus/api/**` — nuevo: endpoint de busqueda de ayuda
- `src/lockus/commands/**` — nuevo: `seed_ayuda.py`
- `content/ayuda/**` — nuevo: `README.md` y `_plantilla.md`
- `frontend/src/**` y `frontend/tests/**` — nuevo: pantalla «Ayuda» y sus pruebas
- `tests/ayuda/**` — nuevo: busqueda, filtro por audiencia, sin resultado, solo lectura, endpoint, seed

**Acceptance**

Copiado de `acceptance` en `tasks.json` (identico salvo el enfasis). Cada criterio lo decide un comando de abajo, en esta maquina, durante la construccion.

1. **WHEN** a contact asks a help question over the agent and a published article with audience `contacto` or `ambos` matches **THE SYSTEM SHALL** answer using only the `buscar_ayuda` result and cite the article source, and WHEN only an article with audience `operador` matches THE SYSTEM SHALL return no result for that contact.
2. **WHEN** `buscar_ayuda` finds no article **THE SYSTEM SHALL** answer with the fixed human-handoff text and set `needs_human`, and SHALL NOT answer from model memory.
3. **WHEN** `buscar_ayuda` runs **THE SYSTEM SHALL** execute under a read-only transaction, write one row to the AI tool audit table, and write nothing to the business database.
4. **WHEN** an authenticated panel user with role admin, viewer or super_admin calls the help search endpoint **THE SYSTEM SHALL** return only articles with audience `operador` or `ambos`, and WHEN the request has no session THE SYSTEM SHALL answer 401 as `application/problem+json`.
5. **WHEN** `uv run lockus seed-ayuda --dry-run` runs on the content folder **THE SYSTEM SHALL** exit 0, validate every Markdown article front matter, and write nothing to the database.

**Verify** — cada comando, en orden, desde la raiz del proyecto. Cada uno sale 0 cuando la tarea es correcta; que el ultimo salga 0 la completa.

```bash
bash scripts/proxy_up.sh
uv run alembic upgrade head
uv run alembic check
uv run pytest tests/ayuda
uv run lockus seed-ayuda --dry-run
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run mypy src
pnpm --filter lockus-web typecheck
pnpm --filter lockus-web lint
pnpm --filter lockus-web test
```

Estas lineas son el arreglo `verify` de `tasks.json`, copiadas tal cual: no las edites.

**Checkpoint**

```bash
git add -A && git commit -m "E2-T10: Crear base de conocimiento y herramienta buscar_ayuda"
git tag step-19-knowledge-base
git ls-files --error-unmatch content/ayuda/_plantilla.md
```

Ejecuta ambos tras el ultimo `Verify` en verde. Reparto con Codex segun `CLAUDE.md`: la construccion va por el subagente codex-rescue con el modelo `gpt-6.1-sol`; si falla dos veces en la misma tarea, regresa a ti; revisa todo lo que vuelva y cuéntale al usuario que pediste y que volvio. No despliegues sin pedir confirmacion al usuario.

### `E2-T11` — Crear autenticacion de contactos por WhatsApp con usuario y contrasena

**Depends on:** `E2-T2`, `E2-T6`, `E2-T7` · **Priority:** p0 — metadata para recortes de alcance, no un orden de ejecucion

**Paso 20 — Autenticacion de contactos por WhatsApp: el agente pide usuario y contrasena en la conversacion; la identidad ya no es el numero.** DECISION DEL USUARIO (2026-11-06): hoy `messaging/inbound.py` identifica al contacto buscando `contactos.telefono_e164 == numero del remitente` y, si no hay coincidencia, no responde. Eso se ELIMINA como mecanismo de identidad. Un contacto se identifica con su usuario y su contrasena, escritos en la conversacion, desde CUALQUIER numero. Esto NO es el 2FA del panel (sigue siendo Non-Goal): es la autenticacion de quien habla con el agente.

**Principio.** El numero del remitente es solo la direccion por donde llega y se responde el mensaje; nunca prueba quien es. `contactos.telefono_e164` se conserva UNICAMENTE como destino de los avisos proactivos (alertas del motor de reglas).

**Enmienda a la regla no negociable 2 (decision del usuario, ya escrita en `CLAUDE.md`).** Se permiten SOLO los mensajes fijos de autenticacion de este paso (pedir usuario, pedir contrasena, error generico, confirmacion y cierre) a quien nos escribio primero, dentro de la ventana de 24 h abierta por su propio mensaje y con los topes de abajo. Todo lo demas de la regla 2 sigue igual: nada de IA, herramientas ni datos de unidades para quien no tiene sesion, y el modo prueba sigue exigiendo `test_numbers`. No amplies la excepcion.

Detalle de implementacion (lo que el paso exige construir):

**Credencial del contacto.** Una por contacto (generar una nueva revoca la anterior): un `usuario` unico por tenant (minusculas, digitos, `.`, `_`, `-`, 3 a 30 caracteres; el admin lo elige al generar, con una sugerencia derivada del nombre) y una `contrasena` de 10 caracteres generada con `secrets` sin caracteres ambiguos (sin 0/O, 1/l/I). La contrasena se puede VER siempre (decision del usuario, igual que las contrasenas del paso 6; no la «corrijas» a mostrar-una-vez): en BD hay el hash argon2id (lo que usa la verificacion) y una copia cifrada reversible con la maquinaria del paso 6 (Fernet, `PASSWORD_ENCRYPTION_KEY`, `encrypt_password` y `decrypt_password` de `domain/accounts/users.py`; sin dependencia ni clave nueva). Nunca en claro. Vigencia por defecto `WHATSAPP_KEY_VALID_DAYS` = 30.

**Conversacion de acceso (maquina de estados por remitente sin sesion).** Estados `esperando_usuario` y `esperando_contrasena`, con vigencia de 10 minutos. (1) Un remitente sin sesion escribe cualquier cosa: se crea el estado y se responde el texto fijo «Para continuar con la conversacion, escribe tu usuario.». (2) Responde su usuario: se guarda como candidato y se responde SIEMPRE «Ahora escribe tu contrasena.», exista o no ese usuario (sin enumeracion de usuarios). (3) Responde su contrasena: se verifica usuario y contrasena juntos; si el usuario no existe se verifica contra un hash falso para que el tiempo no delate nada; comparacion en tiempo constante. Exito = sesion + confirmacion fija con el nombre del contacto, duracion y «Escribe SALIR para cerrar tu sesion». Fallo = «Usuario o contrasena incorrectos. Escribe tu usuario para intentarlo de nuevo.», sin distinguir la causa. Exito exige contacto activo y `opt_in` vigente; si no, se trata como fallo generico. `CANCELAR` limpia el estado. Atajo de un solo mensaje, para el enlace `wa.me` del panel: `ACCESO <usuario> <contrasena>` hace los pasos 2 y 3 juntos. Los textos fijos van en un archivo de datos (`messaging/access_texts.json`, es-MX), no dentro de codigo.

**Sesion.** Al autenticar se crea una sesion ligada al contacto y al numero remitente, con vigencia absoluta `WHATSAPP_SESSION_HOURS` (default 24). Una sola sesion activa por contacto y una por numero: una autenticacion nueva revoca la anterior. Con sesion vigente, los mensajes de ese numero se atribuyen al contacto y siguen el flujo actual (`conversaciones`, `mensajes_entrantes`, `ai/gateway.py`). `authorize_unit_access` NO se toca: sigue exigiendo contacto activo, `opt_in`, grant y asignacion en cada herramienta; la sesion solo resuelve QUIEN es. `SALIR` (con sesion) la cierra y confirma con texto fijo.

**Respuestas al numero del remitente.** `mensajes_salientes.id_contacto` hoy es obligatorio y a un desconocido no se le puede asociar uno. Cambios: `id_contacto` pasa a nullable, se agrega `telefono_destino_e164` (nullable, CHECK E.164) y un CHECK que exige contacto O destino; el worker usa el destino si existe y si no el telefono del contacto (los avisos proactivos no cambian). Los mensajes de autenticacion son `categoria = 'service'`, `tipo = 'text'`, con una marca `autenticacion = true` que es la UNICA que el worker acepta sin `opt_in` y solo si existe un mensaje entrante del propio numero en las ultimas 24 h. Las respuestas del agente con sesion tambien van al numero de la sesion. El modo prueba se evalua contra el destino EFECTIVO: en modo prueba nadie fuera de `test_numbers` recibe ni siquiera el mensaje de usuario. Kill switch, presupuesto y metering de finops aplican a estos mensajes como a los demas. Para responder a desconocidos se guarda su numero E.164 en el estado de acceso, y una barrida (`@sweep`) lo purga a las 24 h.

**Secreto jamas en claro en reposo.** La unica copia permitida es el cifrado de la tabla de credenciales. NO se guarda en `mensajes_entrantes` ningun mensaje de un remitente sin sesion, NO se escribe en logs ni en `audit_log`, y el cuerpo de todo mensaje de la conversacion de acceso se redacta en `inbox_events.payload` (se reemplaza por `***`) al terminar de procesarlo. Revisa tambien `src/lockus/db/models/capture.py` y cualquier otro lugar donde se persista el cuerpo crudo de Meta, y cubre cada uno. La firma de Meta se sigue verificando sobre el cuerpo crudo ANTES de parsear y antes de redactar. Rastro permitido: filas de auditoria `acceso_whatsapp.ok` y `acceso_whatsapp.fallo` con `contact_id` (si se conoce) y telefono con `mask_phone`.

**Fuerza bruta y abuso.** Tras `WHATSAPP_ACCESS_MAX_ATTEMPTS` (5) fallos de un remitente en `WHATSAPP_ACCESS_WINDOW_MINUTES` (15) se ignora a ese remitente 30 minutos sin verificar ni responder. Cada credencial cuenta sus fallos y a los 10 seguidos queda bloqueada 30 minutos (se desbloquea sola; un admin puede generar otra). Tope de mensajes de acceso hacia un mismo numero: `WHATSAPP_ACCESS_PROMPTS_PER_DAY` (6) por 24 h; pasado el tope, silencio. Dedupe por `wamid` (Meta reintenta hasta 7 dias): un mensaje repetido no avanza la maquina de estados ni cuenta como intento. Los textos de acceso nunca revelan si un usuario existe, si esta bloqueado ni si tiene consentimiento.

**Datos (migracion Alembic con la skill `add-migration`; nombres en espanol como el resto de la BD).** FK compuestas `(id_organizacion, id)`. Tablas: credenciales de WhatsApp (contacto, usuario unico por tenant, hash, copia cifrada, creada por, vigencia, revocada, fallos, bloqueada hasta, ultimo uso), sesiones de WhatsApp (contacto, numero E.164, inicio, vigencia, ultimo mensaje, revocada, quien la revoco; indices unicos parciales: una activa por contacto y una por numero) y estados de acceso (numero E.164, estado, usuario candidato, intentos, vigencia, bloqueo, contador de mensajes de acceso, `wamid` ya procesados). Mas los cambios a `mensajes_salientes`. El tenant sale del `phone_number_id` de la integracion (como hoy), jamas del mensaje.

**Panel y API.** Con `require_role` (admin y super_admin con grant; viewer 403; otro tenant 404; errores `application/problem+json`): generar credencial (409 `consent_required` si el contacto no tiene `opt_in` vigente; 409 `usuario_en_uso` si el usuario ya existe; se audita `acceso_whatsapp.clave_generada`), ver la credencial vigente en cualquier momento (ruta propia, como `GET /api/v1/users/{id}/password`: descifra la copia, devuelve usuario y contrasena, el texto listo y el enlace `https://wa.me/<WHATSAPP_PUBLIC_NUMBER>?text=ACCESO%20<usuario>%20<contrasena>`; cada consulta se audita como `acceso_whatsapp.clave_vista`), revocar, cerrar sesion y consultar estado (sin credencial / vigente hasta / sesion activa desde `MaskedPhone` hasta). Tarjeta «Acceso por WhatsApp» en el detalle del contacto, con estados de carga, vacio y error y botones «Ver contrasena», «Copiar enlace» y «Cerrar sesion»; consulta `ui-ux-pro-max`, `frontend-design` y `web-design-guidelines`, respeta `tokens.css` y `.claude/rules/frontend.md`. Una credencial revocada o vencida ya no se puede ver. Regenera `schema.d.ts` (`export-openapi` y `pnpm web:types`).

**Variables nuevas** (en `core/config.py` y `.env.example`; nada de `os.environ` fuera de `config.py`): `WHATSAPP_SESSION_HOURS`, `WHATSAPP_KEY_VALID_DAYS`, `WHATSAPP_ACCESS_MAX_ATTEMPTS`, `WHATSAPP_ACCESS_WINDOW_MINUTES`, `WHATSAPP_ACCESS_PROMPTS_PER_DAY`, `WHATSAPP_PUBLIC_NUMBER` (numero publico del negocio en E.164, NO es secreto; el usuario lo da). Agrega las que apliquen a `scripts/deploy.sh`.

**Cambio de comportamiento que debes avisar al usuario.** Al desplegar, los contactos YA existentes dejan de ser atendidos por el agente hasta que un admin les genere usuario y contrasena. Actualiza `seed-dev`, el E2E y las pruebas que hoy asumen identidad por telefono (`tests/messaging`, `tests/ai`), sin editar comandos `verify`. No despliegues sin pedir confirmacion.

**Files**
- `migrations/versions/**` y `src/lockus/db/models/**` — nuevo: credenciales, sesiones, estados de acceso; modificado: `mensajes_salientes`
- `src/lockus/messaging/**` — modificado: `inbound.py` (sesion en lugar de busqueda por telefono) y `worker.py` (destino efectivo, marca `autenticacion`, modo prueba); nuevo: `access.py`, `access_texts.json`
- `src/lockus/ai/gateway.py` — modificado: respuesta al numero de la sesion
- `src/lockus/security/**` o `src/lockus/domain/**` — nuevo: generacion y verificacion de credenciales, sin dependencia nueva
- `src/lockus/api/**` — nuevo: endpoints de credencial y sesion
- `src/lockus/core/config.py` y `.env.example` — variables nuevas
- `frontend/src/**` y `frontend/tests/**` — nuevo: tarjeta «Acceso por WhatsApp»
- `tests/acceso/**` — nuevo: flujo completo con proveedor fake

**Acceptance**

Copiado de `acceptance` en `tasks.json` (identico salvo el enfasis). Cada criterio lo decide un comando de abajo, en esta maquina, durante la construccion.

1. **WHEN** a sender with no active session writes any text **THE SYSTEM SHALL** reply with the fixed text asking for the username, then ask for the password after any username, whether or not that username exists, and WHEN a valid username and password follow THE SYSTEM SHALL create one session for that contact bound to the sender number, confirm to that number, revoke the contact's previous session, and do so even when the sender number differs from the contact's registered phone.
2. **WHEN** the username or password is wrong, the credential is expired, revoked or locked, or the contact is inactive or has no valid `opt_in` **THE SYSTEM SHALL** answer the same generic failure text, call no tool and no model, store no message body, and write one `acceso_whatsapp.fallo` audit row with a masked phone.
3. **WHEN** a sender fails `WHATSAPP_ACCESS_MAX_ATTEMPTS` times inside the window **THE SYSTEM SHALL** ignore it without verifying or replying, WHEN a credential fails 10 times in a row THE SYSTEM SHALL lock it for 30 minutes, WHEN more than `WHATSAPP_ACCESS_PROMPTS_PER_DAY` access messages were sent to one number in 24 h THE SYSTEM SHALL send no more, and a repeated `wamid` SHALL NOT advance the conversation or count as an attempt.
4. **WHEN** any message of the access conversation is processed **THE SYSTEM SHALL** leave the plaintext password in no database text or JSON column (only the encrypted copy in the credential table is allowed) and in no log line, with the `inbox_events` payload redacted.
5. **WHEN** a session is active and the contact asks a question **THE SYSTEM SHALL** answer through the agent to the session number, and WHEN the session expires, is revoked or the sender writes `SALIR` THE SYSTEM SHALL require authentication again, and in test mode any message, including the username prompt, to a number outside `test_numbers` SHALL be blocked while proactive alerts keep going to the registered phone.
6. **WHEN** an admin generates a credential for a contact of their tenant **THE SYSTEM SHALL** store the argon2id hash and an encrypted copy, let the admin view it again at any time with each view audited as `acceso_whatsapp.clave_vista`, and WHEN the contact has no valid `opt_in` it SHALL answer 409 `consent_required`, WHEN the username is taken 409 `usuario_en_uso`, WHEN the contact belongs to another tenant 404, and WHEN the caller is a viewer 403.

**Verify** — cada comando, en orden, desde la raiz del proyecto. Cada uno sale 0 cuando la tarea es correcta; que el ultimo salga 0 la completa.

```bash
bash scripts/proxy_up.sh
uv run alembic upgrade head
uv run alembic check
uv run pytest tests/acceso
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run mypy src
pnpm --filter lockus-web typecheck
pnpm --filter lockus-web lint
pnpm --filter lockus-web test
```

Estas lineas son el arreglo `verify` de `tasks.json`, copiadas tal cual: no las edites.

**Checkpoint**

```bash
git add -A && git commit -m "E2-T11: Crear autenticacion de contactos por WhatsApp"
git tag step-20-whatsapp-auth
git ls-files --error-unmatch src/lockus/messaging/access.py
```

Ejecuta ambos tras el ultimo `Verify` en verde. Reparto con Codex segun `CLAUDE.md`: la construccion va por el subagente codex-rescue con el modelo `gpt-6.1-sol`; si falla dos veces en la misma tarea, regresa a ti; revisa todo lo que vuelva y cuentale al usuario que pediste y que volvio. Es un paso de seguridad: revisa tu mismo la comparacion en tiempo constante, la redaccion de los mensajes de acceso, que el texto de fallo sea identico en todos los casos y el filtro por tenant antes de dar nada por bueno.

### `E2-T12` — Crear memoria conversacional del agente

**Depends on:** `E2-T7`, `E2-T10`, `E2-T11` · **Priority:** p1 — metadata para recortes de alcance, no un orden de ejecucion

**Paso 21 — Memoria del agente: el agente recuerda lo que se ha dicho en la sesion de WhatsApp.** DECISION DEL USUARIO (2026-11-06). Hoy cada respuesta es independiente: `run_loop` en `ai/loop.py` arranca con una sola entrada, `[{"role": "user", "content": text}]`, asi que una pregunta como «¿y esa unidad donde esta?» no se entiende. Este paso le da memoria de corto plazo sin crear un almacen nuevo de datos personales.

**Que es memoria aqui.** Los mensajes que la persona escribio y las respuestas que el agente le dio en la sesion vigente, leidos de las tablas que ya existen (`mensajes_entrantes` y `mensajes_salientes` de esa conversacion). No hay tabla de memoria nueva: la retencion sigue gobernada por `RETENTION_MESSAGES_MONTHS` y la barrida existente. La memoria de largo plazo (preferencias o datos del contacto entre sesiones) queda FUERA de este paso y esta en Non-Goals.

Detalle de implementacion (lo que el paso exige construir):

**Carga del historial.** Modulo nuevo `ai/memory.py` con `load_history(...)`: recibe la sesion de BD, el tenant, la conversacion, el limite inferior `desde`, `max_messages` y `max_chars`, y devuelve la lista de entradas `{"role": "user" | "assistant", "content": ...}` en orden cronologico. Reglas: solo la conversacion de ese contacto y de ese tenant; solo texto; solo lo posterior a `max(inicio de la sesion de WhatsApp, conversaciones.memoria_desde)`; excluye el mensaje actual, los textos fijos de acceso del paso 20, el texto de derivacion a humano (`HANDOFF_TEXT`) y los envios fallidos o bloqueados por presupuesto. Topes `AI_MAX_HISTORY_MESSAGES` (default 10) y `AI_MAX_HISTORY_CHARS` (default 4000; se cuentan caracteres, sin tokenizador ni dependencia nueva): si se pasa, se descartan primero los mas antiguos y nunca se parte un mensaje por la mitad.

**Uso en el agente.** `ai/loop.py`: `run_loop` recibe `history` y arma `items = history + [mensaje actual]`. Los resultados de herramientas de turnos anteriores NO entran al historial: ubicacion, velocidad y estado cambian, y el agente debe volver a consultarlos. `ai/gateway.py` carga el historial antes de llamar a `run_loop`; si la carga falla, responde sin memoria y lo registra, nunca pierde el mensaje.

**Prompt.** Archivo nuevo `ai/prompts/system_v3.md` (el v2 se conserva) y `AI_PROMPT_VERSION` por defecto `v3`. Debe decir: tienes el historial reciente de esta conversacion; usalo para entender referencias como «esa unidad» o «¿y ayer?»; los datos de ubicacion, velocidad o estado SIEMPRE se vuelven a pedir a las herramientas y nunca se repiten de mensajes anteriores; si no esta claro a que unidad se refiere, pregunta. Las respuestas al usuario usan el nombre de la unidad, no `U1`, `U2`: esos alias pueden cambiar entre consultas.

**Control de la persona.** El texto `NUEVA` (con sesion) empieza un tema nuevo: fija `conversaciones.memoria_desde` en este momento y responde un texto fijo (en `messaging/access_texts.json`). La columna `memoria_desde` es nueva, nullable, con migracion Alembic (skill `add-migration`). `SALIR`, una sesion nueva o una sesion vencida tambien reinician la memoria, porque el historial nunca cruza el inicio de la sesion.

**La memoria no concede nada.** `authorize_unit_access` se evalua en cada llamada a herramienta exactamente como hoy. Si se revoca un permiso a mitad de sesion, la consulta siguiente se niega aunque el historial hable de esa unidad.

**Costo.** El historial suma tokens de entrada. Los topes diarios (`AI_DAILY_USD_CAP_DEFAULT`, `AI_DAILY_RUNS_CAP_DEFAULT`) y el metering de finops siguen aplicando. NO cambies los supuestos de `lockus cost-model` ni las cifras 10.10, 101.00 y 1010.00 (las fijan pruebas). Agrega a `docs/COSTOS.md` solo una nota: la memoria sube los tokens de entrada por consulta y conviene medir el promedio real de `ejecuciones_ia.tokens_entrada` tras desplegar; sin tocar la tabla de cifras.

**Variables nuevas** (en `core/config.py` y `.env.example`; nada de `os.environ` fuera de `config.py`): `AI_MAX_HISTORY_MESSAGES`, `AI_MAX_HISTORY_CHARS`; y `AI_PROMPT_VERSION` cambia su valor por defecto a `v3`. El panel no cambia en este paso.

Reparto con el resto: no despliegues sin pedir confirmacion al usuario. Avisale que tras desplegar las consultas costaran algo mas por el historial.

**Files**
- `migrations/versions/**` y `src/lockus/db/models/**` — nuevo: `conversaciones.memoria_desde`
- `src/lockus/ai/memory.py` — nuevo
- `src/lockus/ai/loop.py` y `src/lockus/ai/gateway.py` — modificado
- `src/lockus/ai/prompts/system_v3.md` — nuevo
- `src/lockus/messaging/**` — modificado: comando `NUEVA` y su texto fijo
- `src/lockus/core/config.py` y `.env.example` — variables nuevas
- `docs/COSTOS.md` — solo una nota, sin tocar las cifras
- `tests/memoria/**` — nuevo: historial, topes, reinicio, aislamiento y permisos

**Acceptance**

Copiado de `acceptance` en `tasks.json` (identico salvo el enfasis). Cada criterio lo decide un comando de abajo, en esta maquina, durante la construccion.

1. **WHEN** a contact with an active session sends a message and earlier messages exist in that session **THE SYSTEM SHALL** pass the earlier user and assistant texts to the model oldest first before the new message, within `AI_MAX_HISTORY_MESSAGES` and `AI_MAX_HISTORY_CHARS`, dropping the oldest first and never cutting a message in half.
2. **WHEN** the session is new, has expired, was closed with `SALIR`, or the contact writes `NUEVA` **THE SYSTEM SHALL** pass no message from before that point, and `NUEVA` SHALL reply with its fixed text.
3. **WHEN** the history is built **THE SYSTEM SHALL** include only plain texts of that contact's own conversation and tenant, and never access-conversation messages, human-handoff texts, failed or blocked sends, other contacts' or other tenants' messages, or tool results from earlier turns.
4. **WHEN** a unit permission is revoked after earlier turns mention that unit **THE SYSTEM SHALL** still deny the tool call with `not_authorized` and record `authorized = false`.
5. **WHEN** loading the history fails **THE SYSTEM SHALL** still answer the current message without history and SHALL NOT drop the message.
6. **WHEN** `AI_PROMPT_VERSION` is `v3` **THE SYSTEM SHALL** load `system_v3.md`, and the cost-model figures 10.10, 101.00 and 1010.00 SHALL stay unchanged.

**Verify** — cada comando, en orden, desde la raiz del proyecto. Cada uno sale 0 cuando la tarea es correcta; que el ultimo salga 0 la completa.

```bash
bash scripts/proxy_up.sh
uv run alembic upgrade head
uv run alembic check
uv run pytest tests/memoria
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run mypy src
pnpm --filter lockus-web typecheck
pnpm --filter lockus-web lint
pnpm --filter lockus-web test
```

Estas lineas son el arreglo `verify` de `tasks.json`, copiadas tal cual: no las edites.

**Checkpoint**

```bash
git add -A && git commit -m "E2-T12: Crear memoria conversacional del agente"
git tag step-21-agent-memory
git ls-files --error-unmatch src/lockus/ai/memory.py
```

Ejecuta ambos tras el ultimo `Verify` en verde. Reparto con Codex segun `CLAUDE.md`: la construccion va por el subagente codex-rescue con el modelo `gpt-6.1-sol`; si falla dos veces en la misma tarea, regresa a ti; revisa todo lo que vuelva y cuentale al usuario que pediste y que volvio. Revisa tu mismo que el historial filtre por tenant y contacto, que no entren mensajes de acceso ni resultados de herramientas, y que la memoria no salte `authorize_unit_access`.

### `E2-T13` — Crear saludo y menu de entrada del agente de WhatsApp

**Depends on:** `E2-T10`, `E2-T11`, `E2-T12` · **Priority:** p0 — metadata para recortes de alcance, no un orden de ejecucion

**Paso 22 — Saludo y menu antes de pedir usuario y contrasena.** DECISION DEL USUARIO (2026-12-01, a peticion del cliente): hoy el primer mensaje de cualquier remitente sin sesion se contesta con «Para continuar con la conversacion, escribe tu usuario.» (`messaging/access.py`, clave `username`) y se siente raro. Ahora el primer mensaje recibe un saludo fijo y un menu numerado de lo que Lockus ya ofrece; el usuario y la contrasena se piden DESPUES de elegir. El menu crece: cada funcion nueva que quede funcionando se agrega como una opcion mas, solo con datos.

**Menu inicial (dos opciones, en este orden).** 1. Dudas sobre la plataforma (ayuda de Wialon y Lockus, `ai/help_tool.py`). 2. Informacion de tu flotilla (unidades, ubicacion, estado, `ai/tools.py`). Se elige respondiendo el NUMERO; sin botones interactivos de Meta (decision del usuario). DECISION: las dudas sobre la plataforma TAMBIEN requieren sesion; antes de iniciar sesion no se contesta nada de ayuda ni se llama a IA. El menu y el saludo son textos fijos, no una respuesta del agente.

**Enmienda a la regla no negociable 2 (decision del usuario).** La excepcion del paso 20 suma dos mensajes fijos para quien nos escribio primero: el saludo con el menu y la repeticion del menu ante una opcion invalida. Mismos limites: dentro de su ventana de 24 h, con el tope de mensajes de acceso, y `test_numbers` sigue aplicando. Nada de IA, herramientas ni datos para quien no tiene sesion. No amplies mas la excepcion. Actualiza el texto de la regla 2 en `CLAUDE.md` con esta frase y nada mas.

Detalle de implementacion:

**Datos del menu.** Archivo nuevo `messaging/access_menu.json` (es-MX): `saludo` y una lista `opciones`, cada una con `numero`, `clave`, `etiqueta` y `despues_de_iniciar` (texto fijo que se envia tras confirmar la sesion). Agregar una funcion = agregar una entrada; sin tocar codigo. Al cargar el modulo se valida que los numeros y las claves no se repitan y que los numeros sean consecutivos desde 1; si no, falla al arrancar. El menu se arma en codigo con el formato «1. etiqueta» por linea. Los textos van en espanol y sin acentos en los JSON, como `access_texts.json`.

**Maquina de estados.** `WhatsAppAccessState` gana el estado `esperando_opcion` (antes de `esperando_usuario`) y la columna nullable `opcion_clave`. (1) Primer mensaje, estado vencido, tras `SALIR` o `CANCELAR`: se crea o reinicia el estado en `esperando_opcion` y se responde saludo y menu. (2) En `esperando_opcion`: si el texto, sin espacios, es el numero de una opcion, se guarda `opcion_clave` y se responde «Para continuar, escribe tu usuario.»; si no, se repite el menu sin avanzar. (3) Desde ahi, usuario y contrasena funcionan como en el paso 20 (misma respuesta fija siempre, sin enumeracion de usuarios, mismo fallo generico). (4) Exito: confirmacion fija mas el `despues_de_iniciar` de la opcion elegida; fallo: el texto de fallo y el estado vuelve a `esperando_usuario` conservando `opcion_clave`. El atajo `ACCESO <usuario> <contrasena>` sigue saltando el menu. La vigencia del estado sigue siendo de 10 minutos.

**Textos del paso 20 que cambian** (en `access_texts.json`): `username` pasa a «Para continuar, escribe tu usuario.»; `cancelled` y `closed` terminan invitando a escribir cualquier mensaje para ver el menu; `failure` no cambia en significado. Mensaje nuevo `menu_invalido`.

**Tope de mensajes.** Una conversacion normal manda 5 mensajes de acceso (menu, usuario, contrasena, confirmacion mas el texto de la opcion) y cada error suma otro: sube `WHATSAPP_ACCESS_PROMPTS_PER_DAY` de 6 a 10 en `core/config.py` y `.env.example`. El resto de topes (5 fallos en 15 minutos, bloqueo de credencial) no cambia. Avisa al usuario de este cambio de valor.

**Lo que NO cambia.** Identidad por usuario y contrasena, sesion, redaccion de `inbox_events`, dedupe por `wamid`, `NUEVA`, memoria, `authorize_unit_access` y el agente. La opcion elegida solo decide el texto de bienvenida tras iniciar sesion; el agente sigue respondiendo cualquier pregunta con sus herramientas ya autorizadas. Actualiza las pruebas de `tests/acceso` que asumen que el primer mensaje pide el usuario, sin editar comandos `verify`.

**Cambio de comportamiento que debes avisar al usuario.** Al desplegar, todo remitente sin sesion ve el menu en vez de la peticion de usuario. No despliegues sin pedir confirmacion.

**Files**
- `migrations/versions/**` y `src/lockus/db/models/whatsapp_access.py` — modificado: estado `esperando_opcion` y columna `opcion_clave`
- `src/lockus/messaging/access.py` — modificado; `access_texts.json` modificado; `access_menu.json` nuevo
- `src/lockus/core/config.py` y `.env.example` — `WHATSAPP_ACCESS_PROMPTS_PER_DAY` default 10
- `CLAUDE.md` — solo la frase de la regla 2
- `tests/acceso/**` — modificado y nuevo: menu, opcion invalida, atajo, validacion del archivo del menu

**Acceptance**

Copiado de `acceptance` en `tasks.json` (identico salvo el enfasis). Cada criterio lo decide un comando de abajo, en esta maquina, durante la construccion.

1. **WHEN** a sender with no active session writes any text, or writes after its access state expired or after `SALIR`, **THE SYSTEM SHALL** reply with one fixed greeting and the numbered menu read from `messaging/access_menu.json`, and SHALL NOT ask for the username yet.
2. **WHEN** the sender answers with the number of a menu option **THE SYSTEM SHALL** remember that option in the access state and ask for the username, then the password as in step 20, and WHEN the answer is not a valid option number THE SYSTEM SHALL repeat the menu without advancing, counting it toward `WHATSAPP_ACCESS_PROMPTS_PER_DAY`.
3. **WHEN** authentication succeeds after a chosen option **THE SYSTEM SHALL** confirm with the fixed success text plus that option's fixed follow-up text, and WHEN `ACCESO <usuario> <contrasena>` is sent THE SYSTEM SHALL authenticate as in step 20 without the menu.
4. **WHEN** a new option is added to `access_menu.json` **THE SYSTEM SHALL** show it in the menu and accept its number with no code change, and SHALL fail loudly at startup if two options share a number or a key.
5. **WHEN** a sender has no session **THE SYSTEM SHALL** call no tool and no model, store no message body, and send only the greeting, the menu and the fixed access texts, with test mode still requiring `test_numbers`.
6. **WHEN** the tests of step 20 run **THE SYSTEM SHALL** keep every previous guarantee (generic failure text, lockout, dedupe by `wamid`, redaction of `inbox_events`), updated only for the new first reply.

**Verify** — cada comando, en orden, desde la raiz del proyecto. Cada uno sale 0 cuando la tarea es correcta; que el ultimo salga 0 la completa.

```bash
bash scripts/proxy_up.sh
uv run alembic upgrade head
uv run alembic check
uv run pytest tests/acceso
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run mypy src
pnpm --filter lockus-web typecheck
pnpm --filter lockus-web lint
pnpm --filter lockus-web test
```

Estas lineas son el arreglo `verify` de `tasks.json`, copiadas tal cual: no las edites.

**Checkpoint**

```bash
git add -A && git commit -m "E2-T13: Crear saludo y menu de entrada del agente de WhatsApp"
git tag step-22-whatsapp-menu
git ls-files --error-unmatch src/lockus/messaging/access_menu.json
```

Ejecuta ambos tras el ultimo `Verify` en verde. Reparto con Codex segun `CLAUDE.md`: la construccion va por el subagente codex-rescue con el modelo `gpt-6.1-sol`; si falla dos veces en la misma tarea, regresa a ti; revisa todo lo que vuelva y cuentale al usuario que pediste y que volvio. Es un paso de seguridad: revisa tu mismo que el texto de fallo siga identico en todos los casos, que ninguna opcion del menu entregue datos antes del login y que el filtro por tenant y la redaccion de los mensajes de acceso no cambien.

---

## Epic acceptance

La epica esta terminada cuando cada tarea esta `done` **y**:

1. **WHEN** un `gps_event` produce un mensaje y el worker lo envia con el proveedor fake **THE SYSTEM SHALL** dejar el outbound `sent`, un `usage_events` unico con costo pendiente (tarifa MX no cargada) y reflejarlo en el Resumen y en `/consumo` sin campos `cost_*` para roles de Lockus.
2. **WHEN** un contacto sin grant pregunta por una unidad ajena **THE SYSTEM SHALL** negar la consulta, registrar `authorized = false` y no filtrar la posicion, y **WHEN** BD, Meta u OpenAI fallan **THE SYSTEM SHALL** degradar a DLQ, estado visible o mensaje de derivacion segun los simulacros del paso 18.

```bash
bash scripts/proxy_up.sh
uv run alembic upgrade head
uv run ruff check . && uv run ruff format --check . && uv run mypy src
uv run pytest
pnpm --filter lockus-web lint && pnpm --filter lockus-web typecheck && pnpm --filter lockus-web test
bash scripts/deploy.sh && bash scripts/smoke_cloud.sh panel
```

Ejecutalo desde la raiz del proyecto. Ambos criterios los deciden estos comandos y las pruebas de las tareas; ninguno espera a una persona ni a un servicio externo.

## Pitfalls

- **Unverified externo** — la forma de la peticion a Meta, la Responses API de OpenAI y los formatos de Wialon no estan verificados contra la API real: se prueban con transportes falsos; el HUMAN CHECK de §20.1 los confirma. No los "arregles" para una cuenta que no tienes.
- **Tarifas de WhatsApp MX** — `pending_official_rate` es correcto hasta que el super_admin cargue el CSV oficial; no inventes precios.
- **Tipos del API** — si falta un campo en el panel, corrige el backend, exporta el OpenAPI y regenera `schema.d.ts`; no uses `any`.
- **Paquetes sin pin** — `jsdom`, `@testing-library/dom`, `@testing-library/jest-dom`, `@types/react(-dom)`, `@types/node`, `@hookform/resolvers` y `@axe-core/playwright` se instalan sin version en sus pasos; anota la version resuelta en el commit.
- **E2E** — usa `uv run lockus seed-dev --reset` (solo `ENVIRONMENT=local`, contra `lockus` via el proxy) y `playwright install chromium` ya hecho en Bootstrap; el puerto es 8765.
- **Entorno unico** — un mal despliegue afecta a todo: revierte con `gcloud run services update-traffic` (runbook); los tokens de identidad de gcloud son solo para verificar; habilitar proveedores reales lo hace una persona tras el HUMAN CHECK.
- **Terraform** — `terraform validate` y las revisiones estaticas son los gates del paso 17; `terraform apply` lo ejecuta una persona o el job de deploy aprobado.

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
