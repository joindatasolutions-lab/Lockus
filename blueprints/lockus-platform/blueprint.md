# Lockus Platform — Blueprint

> Generado por The Architect el 2026-10-27
> Shape: automation-bot-integration (primario) + internal-tool (secundario) · `knowledge/shapes/automation-bot-integration.md`, `knowledge/shapes/internal-tool.md`
> Runtime track: Python, sub-track FastAPI · `knowledge/runtime-tracks/python.md`
> Capacidades: database, auth, api-design, deployment, observability, enterprise-readiness, ai-llm-integration (agent-loop), testing, frontend-architecture, styling, accessibility, credit-metering (adaptada a metering de consumo)
> Emission mode: bundle (22 pasos; los pasos 19 a 21 se agregaron el 2026-11-06 y el paso 22 el 2026-12-01 por decision del usuario)
> Blueprint version: 1
> Versions last verified: 2026-10-27 — ver §11 para la proveniencia de cada paquete

**Como leer este bundle.** `blueprint.md` explica el diseno y el orden de construccion (§9). `tasks.json` es el grafo de tareas (una tarea por paso de §9) y `epics/` son las unidades autocontenidas que ejecuta el constructor. El esqueleto del proyecto (`CLAUDE.md`, `AGENTS.md`, `.claude/`, `scripts/`, `infra/connection_budget.json`, `.env.example`, `pyproject.toml`, configs de pruebas y del panel, §19.6) **ya esta en la raiz del proyecto**; el bundle solo contiene `blueprint.md`, `tasks.json` y `epics/`. El bundle vive en `blueprints/lockus-platform/` DENTRO del proyecto, y todos los comandos `Verify` se ejecutan desde la raiz del proyecto.

**Decisiones del arquitecto** (valores por defecto elegidos porque el brief no los fijaba; todos en la tabla de decisiones §20.3 con su condicion de reversa):
1. Python sincrono de punta a punta (rutas `def` en el threadpool, SQLAlchemy sincrono): menos riesgo de bloquear el event loop y pruebas mas simples; el presupuesto de conexiones es exacto.
2. `psycopg-pool` NO se usa: el pool es el de SQLAlchemy (`QueuePool`, `max_overflow=0`); Cloud SQL se alcanza por socket Unix (`/cloudsql/<instancia>`), sin libreria conector.
3. Un `Fake` de cada integracion (Wialon, WhatsApp, IA, Pub/Sub) es el modo por defecto en local y CI; los modos reales se activan por variable de entorno y solo se validan en `cloud`.
4. Los colores de la paleta del brief que no cumplian WCAG AA se ajustaron (calculo en §7): `--primary` claro `#007BBB` → `#00709F`, `--primary-hover` claro `#00669D` → `#005E8E`, `--success` claro `#1B7F4B` → `#17703F`; se agregaron `--border-strong`, `--*-bg`, `--on-navy` y `--focus-ring-on-navy`.
5. La rama de trabajo es `main`; todo checkpoint es un tag `step-NN-slug`.
6. En el limite de "maximo 5 archivos por paso", un glob de modulo (`src/lockus/queue/**`) cuenta como un grupo; el esquema (modelos + la migracion que emite Alembic) cuenta como un grupo cuando se declara aparte; y un grupo con llaves dentro de un mismo arbol de directorios del mismo paso (p. ej. `src/lockus/{api/v1/**,finops/reports.py,ops/health.py}`) cuenta como UN grupo de modulos de ese paso (decision del arquitecto aceptada; ningun paso se parte por ello).
7. **Camino B — sin Docker local.** El usuario no puede instalar Docker. Todo se construye en Windows/Git Bash (sin admin) y se prueba y despliega contra GCP. **Hay UN SOLO entorno** (el proyecto GCP nuevo y aislado): no existen dev, staging ni prod. La BD es una unica instancia Cloud SQL PostgreSQL 18 `lockus-db` con dos bases, `lockus` (aplicacion) y `lockus_test` (pruebas), alcanzada por Cloud SQL Auth Proxy (binario en `./tools/bin`, 127.0.0.1:54329); Cloud Build construye la imagen (el `Dockerfile` se mantiene). Los `Verify` no necesitan secretos reales de Meta, Wialon ni OpenAI, pero SI el proyecto GCP, `gcloud` autenticado y el proxy: son prerrequisitos HUMAN CHECK (§10, §20.1).
8. **Infra temprana.** Terraform (paso 3) y el primer despliegue a Cloud Run (paso 4) van justo despues del esqueleto; desde ahi los pasos 10, 11, 13 y 16 terminan con `deploy.sh` + `smoke_cloud.sh`. El entorno unico guarda datos reales en cuanto se habilita un proveedor real: habilitar Meta, Wialon u OpenAI es un HUMAN CHECK (no un paso). Si mas adelante hace falta otro entorno, las variables de Terraform permiten un segundo proyecto.
9. **Decisiones de la instancia unica.** Tier `db-g1-small` con respaldo documentado al custom mas pequeno (PG18 en shared-core no confirmado; si se cambia el tier se actualiza `infra/connection_budget.json`); `deletion_protection = true`, backups automaticos y PITR; `db_high_availability` (default `false`) activable despues sin rediseño; IP publica SIN redes autorizadas (acceso solo por proxy con IAM; `--private-ip` no es viable desde un laptop); estado de Terraform local (un solo entorno); Terraform concede `roles/run.builder` a la cuenta de servicio de Compute; el despliegue usa `gcloud builds submit --tag` + `gcloud run deploy --image` (una sola construccion para 4 servicios); la contrasena de la BD la genera Terraform (`random_password`), vive en Secret Manager (`lockus-db-password`) y `proxy_up.sh` la copia al `.env` local. Presupuesto de conexiones recalculado para esta instancia (50 conexiones, permitido 25, total 18; §12).
10. **Nombres.** Instancia `lockus-db`; servicios Cloud Run `lockus-platform-api`, `lockus-integration-ingress`, `lockus-event-worker`, `lockus-messaging-worker`; secreto `lockus-db-password`; variable `DB_INSTANCE`; scripts `deploy.sh`, `proxy_up.sh`, `proxy_down.sh`, `db_start.sh`, `db_stop.sh`, `smoke_cloud.sh`, `tf.sh`, `tools_install.sh`.

---

## 1. Project Overview & Non-Goals

### Vision
Lockus (la empresa mexicana de rastreo GPS, lockus.com.mx) vende monitoreo a sus propios clientes (flotillas, transportistas). Hoy el operador de Lockus no puede avisar a esos clientes, por WhatsApp y a la hora, cuando una unidad Wialon dispara un evento (salida de geocerca, exceso de velocidad, ignicion, boton de panico), ni dejarles preguntar "¿donde esta mi unidad?" sin llamar a un monitorista. JOIN DATA SOLUTIONS, proveedor tecnologico, construye y opera una plataforma multi-tenant (v1: un solo tenant operativo, Lockus; el esquema ya admite varios) que conecta Wialon Hosting → reglas configurables → mensajes de WhatsApp enviados por la cuenta de Meta de JOIN → un agente OpenAI de solo lectura que responde ubicacion y estado de unidades a contactos autorizados por un administrador.

La plataforma mide desde el primer dia el consumo y el costo por cliente de Lockus (mensajes por categoria, consultas de IA, costo de infraestructura) porque ese es el insumo del cobro y del control de gasto. Lockus ve cantidades y sus propios presupuestos; JOIN DATA (super_admin) ve el costo real, la salud y las tarifas, y opera un modo de pruebas con numeros permitidos y reproduccion de eventos. Una fuga de ubicacion a la persona equivocada es el riesgo de mayor impacto: toda lectura de unidad pasa por una autorizacion deny-by-default y queda auditada.

### Users
| Persona | What they come to do | Frequency |
|---|---|---|
| `super_admin` JOIN DATA | Operar la plataforma: tenants, tarifas, costos reales, salud, consola de pruebas, break-glass | daily |
| `admin` de Lockus | Dar de alta clientes, contactos, consentimientos, reglas, plantillas, accesos a unidades, presupuestos, usuarios; ver consumo | daily |
| `operator` de Lockus | Mantener clientes/contactos/unidades/reglas y revisar mensajes | daily |
| `viewer` de Lockus | Consultar paneles y reportes con telefonos enmascarados | weekly |
| Contacto final (persona del cliente de Lockus) | Recibir alertas y consultar su unidad por WhatsApp; NO entra al panel en v1 | daily (solo WhatsApp) |

### Goals — v1 scope
1. Un webhook de Wialon se valida, se persiste y se confirma en menos de 500 ms (p95) y de ahi sigue por una cola en Postgres hasta producir un mensaje de WhatsApp o una decision auditable de no enviarlo (sin consentimiento, evento vencido, presupuesto o kill switch).
2. Un contacto con acceso otorgado puede preguntar por su unidad por WhatsApp y recibir ubicacion/estado con aviso de antiguedad del dato; cualquier otra unidad le es negada y queda registrada.
3. Cada mensaje y cada llamada de IA genera un evento de consumo con costo estimado a partir de tarifas versionadas; hay presupuestos por alcance con acciones `alert` o `block` y un kill switch global.
4. Un panel web en es-MX (WCAG 2.2 AA, claro/oscuro) permite administrar clientes, contactos, consentimientos, unidades, reglas, plantillas, mensajes, consumo con CSV, presupuestos, usuarios y auditoria; y al super_admin ver costos de plataforma, tarifas, salud, consola de pruebas y break-glass.
5. El sistema degrada de forma visible y recuperable cuando caen BD, Meta, Wialon u OpenAI (backoff con jitter, DLQ, estado en el panel, mensaje de cortesia y derivacion humana) y el consumo de conexiones a Cloud SQL esta acotado por una prueba automatica.

### Non-Goals — explicitly out of scope for v1

| Not building | Why not now | Revisit when |
|---|---|---|
| Facturacion fiscal (CFDI), cartera/cobranza, ERP | Es la etapa 3 del producto; v1 solo mide consumo | Lockus pide cobrar desde la plataforma y existe el modelo de precios por cliente |
| Agenda y tecnicos de campo | Etapa 4; no hay datos ni flujo definidos | Se cierra el alcance de servicio en sitio |
| SaaS de autoservicio / alta publica de tenants | Un solo tenant operativo; el alta la hace JOIN | Hay un segundo tenant comprometido contractualmente |
| 2FA / SSO | Diferido explicitamente por el usuario | Auditoria de seguridad lo exige o un cliente enterprise lo pide |
| Que los clientes de Lockus vinculen su propia cuenta Wialon | La jerarquia real de cuentas Wialon no esta confirmada (R1) | El spike real confirma la jerarquia y Lockus lo solicita |
| Voz, imagenes y adjuntos en WhatsApp | Aumenta costo, moderacion y superficie de privacidad | El agente necesita enviar mapas/fotos y el caso de uso esta validado |
| ~~Base de conocimiento / RAG~~ | **REABIERTO el 2026-11-03 por decision del usuario: se construye en el paso 19 (`E2-T10`), con busqueda full-text y sin embeddings ni base vectorial.** Antes: el agente solo respondia datos de unidades | El contenido real lo entrega el usuario; sin contenido autorizado el agente deriva a una persona |
| Memoria de largo plazo del agente (preferencias o datos del contacto entre sesiones) | El paso 21 da memoria solo de la sesion vigente, sin un almacen nuevo de datos personales | El usuario define que datos recordar, su retencion y el consentimiento correspondiente |
| Temas, colores o marca por cliente | UNA sola paleta de marca | Un segundo tenant exige marca propia |
| App movil nativa | El panel responsive cubre el uso | Los operadores piden notificaciones push nativas |
| Acceso de contactos finales al panel | Solo usan WhatsApp en v1 | Hay demanda medida de autoservicio de clientes finales |
| Escrituras o comandos hacia Wialon | v1 es estrictamente de solo lectura (menor riesgo) | Un caso de uso aprobado requiere comandos (p. ej. inmovilizar) y su autorizacion |
| Multi-region | Complejidad operativa sin necesidad de v1 | El SLO de 99,5 % no se sostiene en una region |
| Entornos separados dev/staging/prod | Hay UN SOLO entorno en GCP en v1; mas entornos duplican costo y operacion | Se necesita un segundo proyecto (las variables de Terraform lo permiten) |
| Export de facturacion GCP a BigQuery | v1 captura costos de infraestructura a mano/CSV | El costo GCP supera el umbral que justifique automatizarlo |

**El constructor no debe implementar nada de esta tabla**, aunque parezca una adicion pequena. Si un paso parece requerir un non-goal, es un defecto del blueprint: detenerse y reportarlo.

### Success metrics
| Metric | Target | How measured |
|---|---|---|
| Ack del webhook (Wialon y Meta) | p95 < 500 ms | metrica basada en logs del ingress (`latency_ms`) y `lockus load-test` |
| Evento → WhatsApp enviado | p95 < 30 s | `outbound_messages.sent_at - gps_events.received_at` (consulta de la vista Salud) |
| Respuesta del agente | p95 < 12 s | `ai_runs.latency_ms` mas envio |
| Panel (API) | p95 < 500 ms | logs de `platform-api` |
| Disponibilidad | 99,5 % / mes | uptime check de `/readyz` en Cloud Monitoring |
| Fugas de ubicacion a contacto no autorizado | 0 | pruebas negativas obligatorias (paso 16) y `ai_tool_executions.authorized = false` revisadas |
| Mensajes con consentimiento `opt_in` vigente al encolar | 100 % | prueba del motor de reglas y auditoria de `rule.skipped_no_consent` |

---

## 2. Tech Stack

**Runtime track: Python (sub-track FastAPI).** Esta tabla nombra elecciones, no versiones. Cada pin vive en §11 y en ningun otro lugar; los pines vienen del reporte `stack-researcher` de esta sesion (2026-10-27).

| Layer | Choice | Why this, over what |
|---|---|---|
| Language / runtime | Python 3.14 (gestionado por uv) | Pipelines de eventos y SDK de OpenAI son Python-first; se descarta Node para el backend porque el valor esta en datos/integraciones, no en compartir tipos (los tipos del panel se generan desde OpenAPI) |
| Framework | FastAPI + uvicorn, 4 servicios desde una imagen | Un monolito modular con 4 entrypoints evita 4 repos y mantiene el mismo modelo de datos; se descarta Django porque el panel es una SPA propia y el admin de Django no cubre RBAC multi-tenant |
| Styling | Tailwind CSS 4 + tokens CSS propios | Utilidades para layout y variables CSS para la paleta unica; se descarta CSS-in-JS runtime (choca con utilidades, ver stack-compatibility) |
| Component layer | Componentes propios sobre React 19 + TanStack Table | Panel utilitario/denso; no hay biblioteca de componentes verificada para esta version, y las tablas son el centro del producto |
| Database | PostgreSQL 18 (Cloud SQL, edicion Enterprise) | FK compuestas, EXCLUDE gist, particionado, `SKIP LOCKED`, `uuidv7()`; se descarta un documento/NoSQL por integridad relacional multi-tenant |
| ORM / data access | SQLAlchemy 2 (sincrono) + psycopg 3 + Alembic | Unica fuente del esquema en Alembic; se descarta SQLModel por menos control sobre constraints/particiones |
| Auth | Sesiones de servidor propias (argon2id, cookie httpOnly, CSRF doble envio) | Sin 2FA/SSO en v1 y un solo proveedor de identidad; se descarta Clerk/Auth0 por costo y porque super_admin y break-glass necesitan reglas propias |
| Background work | Cola en Postgres (`inbox_events`/`outbox_events`, `SKIP LOCKED`) + Pub/Sub push + Cloud Scheduler | Cloud Run no admite workers de larga vida; se descarta Celery/Redis (servicio extra, y Celery no corre en Windows) |
| Payments | NOT APPLICABLE | No hay cobro dentro de la plataforma en v1 (CFDI/cartera son non-goals); solo se mide consumo |
| File storage | NOT APPLICABLE | No se almacenan archivos; el logo es un asset estatico del panel |
| Email / notifications | WhatsApp Cloud API de Meta (adaptador `WhatsAppProvider`) | Es el canal del producto; el adaptador permite fake en pruebas y cambiar de BSP |
| Hosting | Google Cloud Run ×4 + Cloud SQL + Pub/Sub + Scheduler + Secret Manager, via Terraform | Escala a cero y por servicio; se descarta una VM unica por disponibilidad y por la regla de "cola en Postgres + despertar por Pub/Sub" |
| Package manager | uv (Python) · pnpm (panel) | Estandar del track; pnpm por velocidad y workspaces |

### Compatibility check
Checked against `knowledge/stack-compatibility.md` — ninguna de las filas de la tabla "Known-bad combinations" aplica tal cual, con estas precisiones: (1) *Linter que parsea CSS + estilos CSS-first*: no aplica, el panel usa ESLint (no parsea CSS) y Tailwind 4; no se usa Biome. (2) *Dos proveedores de identidad*: no aplica, solo hay sesiones propias. (3) *Proceso de larga vida + host por peticion*: no aplica, no hay workers en memoria; la cola es Postgres y Pub/Sub despierta a Cloud Run. (4) *Conexiones por peticion serverless + Postgres sin pooler*: SI aplica en el espiritu (Cloud Run autoescala y Cloud SQL tiene `max_connections` finito); el pooling gestionado de Cloud SQL requiere Enterprise Plus y NO se usa, asi que la mitigacion es el **presupuesto de conexiones** (`infra/connection_budget.json` + prueba automatica, §4/§12). (5) *Dos sistemas de migracion*: no aplica, solo Alembic. Gotchas del track Python que este blueprint arrastra: pin de uv en CI, `asyncio_mode = "auto"` en pytest, SQLAlchemy 2.1 sin greenlet (no se usa el modo async), `services/` sin imports de FastAPI, rutas delgadas, un solo `Settings`. Desviacion deliberada: se instala `fastapi` sin el extra `[standard]` para no arrastrar `httpx` 0.28.1 (sin releases desde 2024-12); el cliente HTTP es `httpx2`.

---

## 3. Directory Structure

```
lockus/                                  # raiz del proyecto (C:\Users\CAA4746\Documents\JOIN\Lockus)
  blueprints/lockus-platform/            # ESTE bundle (ignorado por git y por todas las herramientas)
  CLAUDE.md  AGENTS.md  README.md        # §19.1/§19.2 · README: paso 1
  pyproject.toml  uv.lock                # manifiesto emitido (§19.6) · lockfile lo genera `uv sync`
  .python-version  .nvmrc                # 3.14 · 24.22.1
  package.json  pnpm-workspace.yaml  pnpm-lock.yaml
  .env.example  .gitignore  .gitattributes  .dockerignore  alembic.ini
  Dockerfile                             # paso 4 (lo construye Cloud Build, no Docker local)
  .claude/{settings.json,skills/,rules/} # §19.3-§19.5
  .github/workflows/{ci.yml,deploy.yml}  # pasos 1 y 17 (CI usa el servicio postgres del runner, no Docker local)
  infra/
    connection_budget.json               # fuente unica del presupuesto de conexiones (§19.6)
    terraform/                           # paso 3 (infra) · paso 17 (Scheduler, alertas, presupuesto)
  migrations/
    env.py                               # paso 5
    script.py.mako                       # §19.6
    versions/                            # revisiones: las nombra `alembic revision`
  scripts/*.sh                           # §19.6: tools_install, proxy_up, proxy_down, db_start, db_stop, tf, deploy, smoke_cloud
  tools/                                 # ignorado por git: tools/bin (terraform.exe, cloud-sql-proxy.exe) y tools/run (pid y log del proxy)
  docs/{COSTOS.md,RUNBOOKS.md,SALIDA_A_PRODUCCION.md}   # paso 18
  src/lockus/
    __init__.py                          # __version__ = "0.1.0" (§19.6)
    cli.py                               # paso 1 · descubre subcomandos
    commands/                            # un modulo por subcomando: serve, smoke, bootstrap_super_admin, wialon_spike, ensure_partitions, export_openapi, seed, load_test, cost_model
    core/                                # config, logging, errors, context        (paso 2)
    services/                            # app_factory + platform_api, ingress, event_worker, messaging_worker
    db/                                  # base, engine, session, connection_budget, partitions, models/*
    security/                            # passwords, sessions, csrf, throttle, rbac (paso 6)
    domain/{accounts,clients}/ + wialon_integrations.py   # servicios de negocio, SIN imports de FastAPI (wialon_integrations.py: paso 9)
    api/{deps.py,router.py,v1/}          # routers delgados
    queue/                               # claim, inbox, outbox, backoff, sweeps, internal_auth, pubsub/
    integrations/wialon/                 # fake_data.json (datos sinteticos), client, fake, discovery, sync, redact, replay (paso 9)
    rules/                               # ingest, engine, stale, render (paso 10)
    messaging/                           # provider, fake, meta, signature, worker, inbound, statuses, window, testmode, crud, sweeps
    finops/                              # rates, usage, budgets, rollups, killswitch, reports, sweeps, rate_cards.json, csvout
    ai/                                  # gateway, client, loop, tools, authorize, handoff, prompts/system_v1.md
    ops/                                 # __init__, health, test_console (paso 15) · load_test, retention, silence, costmodel, sweeps, scenarios.json (paso 18)
  tests/
    conftest.py                          # §19.6 (no se edita)
    support/                             # __init__.py (§19.6, esqueleto de la raiz) · factories.py, client.py (paso 6)
    test_toolchain.py  test_app_factory.py  test_static_mount.py
    db/ auth/ clients/ queue/ wialon/ events/ messaging/ finops/ ai/ web_api/ infra/ resilience/
  frontend/
    package.json  tsconfig.json  vite.config.ts  vitest.config.ts  playwright.config.ts  eslint.config.js  index.html   # §19.6
    public/brand/{README.md,lockus-logo.png}   # el PNG lo pone el usuario; README en §19.6
    src/{main.tsx,app/,features/,components/,lib/,styles/,test/}   # styles/ y test/ en §19.6; el resto, pasos 13-15
    tests/ (unitarias *.test.ts[x]) · tests/e2e/ (Playwright *.spec.ts)
    openapi.json                         # exportado por `lockus export-openapi` (se versiona)
```

**Boundary rules**
- `src/lockus/domain/**`, `rules/`, `finops/`, `messaging/`, `ai/` no importan `fastapi`; pueden importar `db`, `core`, `integrations` y `queue` (y `rules`, `messaging`, `finops`, `ai` tambien `domain`; `messaging`→`finops`,`ai` y `ai`→`finops`). `integrations/wialon/{client,fake,redact}.py` solo importan `core`; `integrations/wialon/{discovery,sync,replay}.py` importan `core`, `db`, `queue` y `domain.clients`. `queue/` importa `core` y `db`; solo `queue/internal_auth.py` importa `fastapi`. La tabla completa esta en `CLAUDE.md` (§19.1). `api/` solo compone: valida, llama a `domain`, `rules`, `messaging`, `finops`, `ai`, `ops.health`, `ops.test_console` o `integrations.wialon.{discovery,sync,replay}` (ademas `security`, `core`, `db.session`) y da forma a la respuesta; nunca SQL en el router. Las consultas de lectura de los paneles viven en `domain/wialon_integrations.py` (paso 9), `messaging/crud.py` (paso 11), `finops/` (`reports.py`, `budgets.py`, `rates.py`, `killswitch.py`, paso 12) y `ops/health.py` y `ops/test_console.py` (paso 15; `simulate-inbound` usa `queue.inbox.enqueue` desde ahi). `ops/` importa `db`, `core`, `queue` y `finops`; `security/` importa `db`, `core` y `fastapi`; `commands/` puede importar todo y solo orquesta.
- `db/` solo puede importar `core` y, en `db/sweeps.py`, el decorador `@sweep` de `queue.sweeps` (unica excepcion).
- `src/lockus/db/` es el unico lugar que crea engines o sesiones; `core/config.py` es el unico lugar que lee variables de entorno.
- `integrations/wialon/{client,fake,redact}.py` y `messaging/{provider,fake,meta}.py` nunca importan `db`.
- Nada de `frontend/src/` importa de otra `features/<x>/`; lo compartido va a `components/` o `lib/`.
- La carpeta `blueprints/` no es parte del proyecto: ninguna herramienta la recorre (§19.6, exclusiones).

**Convencion de resolucion de modulos.** Python: imports absolutos `from lockus.<paquete> import ...` en codigo, pruebas, scripts y migraciones (el paquete se instala editable por `uv sync`). Panel: alias `@/...` → `frontend/src/...`. La reconciliacion contra cada cargador esta en §19.6, *Resolution convention matrix*.

Los valores de rutas de salida que aparecen aqui (`frontend/dist`, `src/lockus`, `infra/connection_budget.json`) salen de la tabla *Cross-artifact value reconciliation* de §19.6.

**Paquetes.** Todo directorio bajo `src/lockus/` que contenga modulos `.py` es un paquete regular con su propio `__init__.py`, creado por el paso que crea el directorio (`ai/prompts/` es solo datos y NO lleva `__init__.py`) (el descubrimiento con `pkgutil.walk_packages` de `queue.sweeps.load_all()` lo necesita); `tests/` es un paquete de espacio de nombres.

**Origen de cada archivo.** Los archivos marcados `§19.6` ya estan en la raiz del proyecto (esqueleto); los demas los autora el paso de §9 que los lista en **Do**.

---

## 4. Data Model

Terminologia fija: **tenant** = Lockus (v1 un solo tenant operativo); **customer** = cliente de Lockus; **contact** = persona con WhatsApp; **unit** = vehiculo/dispositivo Wialon.

**Reglas transversales.** (1) Toda tabla de negocio lleva `tenant_id uuid NOT NULL` y `UNIQUE (tenant_id, id)`; las relaciones entre tablas de negocio son **FK compuestas `(tenant_id, id)`** para que un cruce entre tenants sea imposible a nivel de base. (2) `id uuid PRIMARY KEY DEFAULT uuidv7()` (Python genera con `uuid.uuid7()`). (3) Fechas `timestamptz` en UTC; dinero `numeric` en USD. (4) Tablas inmutables con trigger: `audit_log`, `consent_records`, `ai_tool_executions`, `usage_events`. (5) `gps_events` y `outbound_messages` estan particionadas por mes; las referencias HACIA ellas (`gps_event_id`, `outbound_message_id`) son columnas `uuid` sin FK porque una FK a una tabla particionada exige incluir la clave de particion; la integridad la dan las pruebas. (6) Los errores de BD relevantes se mapean: 23001 → append-only, 23P01 → `conflict`, 23503/23505 → `conflict`/`validation_error`, 23514 → `validation_error`.

### Entities

Los campos, tipos, constraints e indices de cada entidad estan en el bloque **Schema** (SQL real, comentado). Esta tabla resume proposito y ciclo de vida; el "Paso" es donde la crea su migracion.

| Entidad | Paso | Que representa / ciclo de vida |
|---|---|---|
| `tenants` | 5 | Empresa proveedora de servicio (Lockus). `status` active/suspended; `test_mode`; `meta_phone_number_id` resuelve el tenant de un webhook de Meta |
| `users` | 5 | Usuarios del panel. `role` ∈ super_admin/admin/operator/viewer; `tenant_id` NULL **solo** para super_admin (CHECK). Nunca se borran: `is_active=false` |
| `sessions` | 5 | Sesion de servidor revocable; solo el sha256 del token |
| `login_attempts` | 5 | Intentos de login para el throttling |
| `audit_log` | 5 | Bitacora append-only de acciones, denegaciones y break-glass |
| `system_settings` | 5 | Clave/valor global (p. ej. `kill_switch`, `silence_alerts`) |
| `break_glass_grants` | 5 | Acceso temporal (≤ 60 min, con motivo) de un super_admin a un tenant; visible para admins de Lockus |
| `customers` | 7 | Cliente de Lockus (flotilla/empresa) |
| `contacts` | 7 | Persona con WhatsApp (E.164), unica por tenant |
| `customer_contacts` | 7 | Relacion N:M customer-contacto |
| `consent_records` | 7 | Historico inmutable de opt_in/opt_out con fuente y evidencia; el vigente es el ultimo |
| `wialon_integrations` | 7 | Conexion a Wialon Hosting: `base_url`, `secret_ref` (NOMBRE de variable de entorno, jamas el token), `webhook_secret_ref`, `field_mapping` |
| `wialon_accounts` | 7 | Cuentas Wialon **observadas** (la jerarquia real no esta confirmada): observed → confirmed/ignored |
| `wialon_resources` | 7 | Recursos Wialon descubiertos |
| `units` | 7 | Unidad Wialon sincronizada |
| `unit_customer_assignments` | 7 | Historial de a quien pertenece una unidad; EXCLUDE gist impide solapes |
| `unit_access_grants` | 7 | Permiso contacto × unidad otorgado por un admin, con vigencia y revocacion |
| `inbox_events` | 8 | Cola de entrada (webhooks y replays) con `dedupe_key` unico |
| `outbox_events` | 8 | Cola de salida (envios) con lease `locked_until` |
| `wialon_raw_payloads` | 9 | Payloads crudos redactados (90 dias) para el spike y el replay |
| `test_numbers` | 9 | Lista blanca de numeros para el modo prueba |
| `test_runs` | 9 | Corridas de la consola de pruebas con resultados y costo estimado |
| `gps_events` | 10 | Evento GPS canonico, particionado por mes (24 meses) |
| `message_templates` | 10 | Plantillas de WhatsApp con su estado de aprobacion en Meta |
| `notification_rules` | 10 | Regla: evento → plantilla → destinatarios, con politica stale y cooldown |
| `rule_recipients` | 10 | Destinatarios de una regla |
| `outbound_messages` | 10 | Mensaje saliente, particionado por mes (12 meses); maquina de estados queued→sending→sent→delivered→read, o failed/expired/blocked_by_budget |
| `conversations` | 11 | Hilo por contacto: ventana de 24 h y `needs_human` |
| `inbound_messages` | 11 | Mensajes recibidos por WhatsApp |
| `rate_cards` | 12 | Tarifas versionadas por proveedor/clave/pais/componente con fecha efectiva; solo super_admin |
| `usage_events` | 12 | Evento de consumo append-only (mensaje o llamada de IA) con costo estimado |
| `usage_daily_rollups` | 12 | Agregado diario por tenant/customer/kind/categoria/direccion |
| `budgets` | 12 | Tope por alcance y periodo con accion `alert` o `block` |
| `infra_cost_entries` | 12 | Costos de infraestructura capturados a mano/CSV |
| `ai_runs` | 16 | Una ejecucion del agente: modelo, tokens, latencia, estado |
| `ai_tool_executions` | 16 | Cada llamada a herramienta (autorizada o no), append-only |
| `alembic_version` | 5 | Tabla de control de Alembic (la crea la herramienta) |

### Relationships
- `tenants —(1:N)→` toda tabla de negocio (FK; sin cascada: un tenant no se borra, se suspende).
- `users —(N:1)→ tenants` (NULL solo super_admin) · `sessions —(N:1)→ users` (ON DELETE CASCADE) · `break_glass_grants —(N:1)→ tenants` y `→ users`.
- `customers —(N:M)→ contacts` via `customer_contacts` (ON DELETE CASCADE en ambos lados) · `contacts —(1:N)→ consent_records` (sin cascada; historico).
- `wialon_integrations —(1:N)→ wialon_accounts, wialon_resources, units, wialon_raw_payloads` (CASCADE en las tres primeras).
- `units —(1:N)→ unit_customer_assignments` y `unit_access_grants`; `customers —(1:N)→ unit_customer_assignments`; `contacts —(1:N)→ unit_access_grants`. Sin cascada: se cierran o revocan, no se borran.
- `notification_rules —(N:1)→ customers, message_templates`; `rule_recipients —(N:1)→ notification_rules, contacts` (CASCADE al borrar la regla).
- `outbound_messages —(N:1)→ contacts, customers, notification_rules, message_templates, conversations` (sin cascada).
- `conversations —(1:1)→ contacts` (una por contacto); `inbound_messages —(N:1)→ conversations`.
- `ai_runs —(1:N)→ ai_tool_executions`; `ai_runs —(N:1)→ conversations`.
- `usage_events` referencia por `(source_type, source_id)` al outbound o al ai_run (sin FK por la particion).

### Indexes
| Table | Index | Why |
|---|---|---|
| `users` | `UNIQUE (lower(email))` | login por email sin distinguir mayusculas |
| `sessions` | `token_hash` UNIQUE; `(user_id) WHERE revoked_at IS NULL` | validar sesion en cada peticion; revocar todas las de un usuario |
| `login_attempts` | `(email_lower, attempted_at DESC)`, `(ip, attempted_at DESC)` | contar fallos recientes |
| `audit_log` | `(tenant_id, created_at DESC)`, `(action, created_at DESC)` | pantalla de auditoria y consultas por accion |
| `contacts` | `UNIQUE (tenant_id, phone_e164)` | un telefono, un contacto por tenant |
| `consent_records` | `(tenant_id, contact_id, occurred_at DESC, id DESC)` | obtener el consentimiento vigente |
| `units` | `UNIQUE (integration_id, external_id)`, `(tenant_id, lower(name))` | upsert de sincronizacion y busqueda |
| `unit_customer_assignments` | EXCLUDE gist `(tenant_id, unit_id, tstzrange)` | impedir solapes y resolver el customer vigente |
| `unit_access_grants` | `(tenant_id, contact_id) WHERE revoked_at IS NULL`; UNIQUE parcial `(tenant_id, contact_id, unit_id)` | autorizacion de IA |
| `inbox_events` / `outbox_events` | `(available_at) WHERE status IN ('pending','processing')`; `UNIQUE (tenant_id, dedupe_key)` | reclamar lotes con SKIP LOCKED; idempotencia |
| `gps_events` | `(tenant_id, unit_id, occurred_at DESC)`; UNIQUE parcial `(integration_id, external_event_id, occurred_at)` | ultimo evento de una unidad; dedupe por id externo |
| `notification_rules` | `(tenant_id, customer_id, event_type) WHERE is_active` | buscar reglas aplicables a un evento |
| `outbound_messages` | `(wamid) WHERE wamid IS NOT NULL`; `(tenant_id, created_at DESC)`; `(sending_started_at) WHERE status='sending'`; `(tenant_id, customer_id, created_at DESC)` | estados de Meta, log del panel, barrido de `sending`, consumo por cliente |
| `usage_events` | `UNIQUE (source_type, source_id)`; `(tenant_id, customer_id, occurred_at)` | idempotencia; rollups |
| `usage_daily_rollups` | UNIQUE de expresion `(tenant_id, COALESCE(customer_id, nil), usage_date, kind, category, direction)` | upsert del rollup |
| `rate_cards` | `UNIQUE (provider, key, country, component, effective_from)` | tarifa vigente por fecha |

### Schema
```sql
-- ===== Paso 5: extensiones, funciones y nucleo ==========================================
CREATE EXTENSION IF NOT EXISTS btree_gist;

CREATE FUNCTION forbid_update_delete() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  RAISE EXCEPTION '% es append-only', TG_TABLE_NAME USING ERRCODE = 'restrict_violation';
END $$;

-- Permite DELETE solo cuando el job de retencion hizo: SET LOCAL lockus.allow_purge = 'on'
CREATE FUNCTION forbid_update_delete_unless_purge() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF TG_OP = 'DELETE' AND current_setting('lockus.allow_purge', true) = 'on' THEN
    RETURN OLD;
  END IF;
  RAISE EXCEPTION '% es append-only', TG_TABLE_NAME USING ERRCODE = 'restrict_violation';
END $$;

CREATE TABLE tenants (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  slug text NOT NULL UNIQUE CHECK (slug ~ '^[a-z0-9][a-z0-9-]{1,38}$'),
  name text NOT NULL,
  status text NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'suspended')),
  test_mode boolean NOT NULL DEFAULT false,
  meta_waba_id text,
  meta_phone_number_id text UNIQUE,
  default_timezone text NOT NULL DEFAULT 'America/Mexico_City',
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE users (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  tenant_id uuid REFERENCES tenants (id),                     -- NULL solo para super_admin
  email text NOT NULL,
  display_name text NOT NULL,
  password_hash text NOT NULL,                                -- argon2id
  role text NOT NULL CHECK (role IN ('super_admin', 'admin', 'operator', 'viewer')),
  is_active boolean NOT NULL DEFAULT true,
  can_use_test_mode boolean NOT NULL DEFAULT false,
  must_change_password boolean NOT NULL DEFAULT false,
  last_login_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT ck_users_role_tenant CHECK ((role = 'super_admin') = (tenant_id IS NULL)),
  UNIQUE (tenant_id, id)
);
CREATE UNIQUE INDEX uq_users_email ON users (lower(email));

CREATE TABLE sessions (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  user_id uuid NOT NULL REFERENCES users (id) ON DELETE CASCADE,
  tenant_id uuid REFERENCES tenants (id),
  token_hash bytea NOT NULL UNIQUE,                           -- sha256 del token; el token nunca se guarda
  csrf_hash bytea NOT NULL,                                   -- sha256 del token CSRF de doble envio
  created_at timestamptz NOT NULL DEFAULT now(),
  last_seen_at timestamptz NOT NULL DEFAULT now(),
  idle_expires_at timestamptz NOT NULL,
  absolute_expires_at timestamptz NOT NULL,
  revoked_at timestamptz,
  ip inet,
  user_agent text
);
CREATE INDEX ix_sessions_user_active ON sessions (user_id) WHERE revoked_at IS NULL;

CREATE TABLE login_attempts (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  email_lower text NOT NULL,
  ip inet,
  succeeded boolean NOT NULL,
  attempted_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_login_attempts_email ON login_attempts (email_lower, attempted_at DESC);
CREATE INDEX ix_login_attempts_ip ON login_attempts (ip, attempted_at DESC);

CREATE TABLE audit_log (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  tenant_id uuid REFERENCES tenants (id),
  actor_user_id uuid REFERENCES users (id),
  actor_role text,
  action text NOT NULL,                                       -- p. ej. authz.denied, auth.login_success, budget.blocked, break_glass.granted
  entity_type text,
  entity_id text,
  request_id text,
  ip inet,
  detail jsonb NOT NULL DEFAULT '{}'::jsonb,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TRIGGER trg_audit_log_append_only BEFORE UPDATE OR DELETE ON audit_log
  FOR EACH ROW EXECUTE FUNCTION forbid_update_delete();
CREATE INDEX ix_audit_tenant_created ON audit_log (tenant_id, created_at DESC);
CREATE INDEX ix_audit_action_created ON audit_log (action, created_at DESC);

CREATE TABLE system_settings (
  key text PRIMARY KEY,                                       -- kill_switch, silence_alerts
  value jsonb NOT NULL,
  updated_by uuid REFERENCES users (id),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE break_glass_grants (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  tenant_id uuid NOT NULL REFERENCES tenants (id),
  granted_to_user_id uuid NOT NULL REFERENCES users (id),
  reason text NOT NULL CHECK (char_length(reason) >= 10),
  created_at timestamptz NOT NULL DEFAULT now(),
  expires_at timestamptz NOT NULL,
  revoked_at timestamptz,
  CONSTRAINT ck_break_glass_window CHECK (expires_at > created_at AND expires_at <= created_at + interval '60 minutes')
);

-- ===== Paso 7: dominio de clientes y unidades =============================================
CREATE TABLE customers (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  tenant_id uuid NOT NULL REFERENCES tenants (id),
  name text NOT NULL,
  legal_name text,
  external_ref text,
  status text NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'inactive')),
  notes text,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, id)
);
CREATE UNIQUE INDEX uq_customers_name ON customers (tenant_id, lower(name));

CREATE TABLE contacts (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  tenant_id uuid NOT NULL REFERENCES tenants (id),
  full_name text NOT NULL,
  phone_e164 text NOT NULL CHECK (phone_e164 ~ '^\+[1-9][0-9]{7,14}$'),
  status text NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'blocked')),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, id),
  UNIQUE (tenant_id, phone_e164)
);

CREATE TABLE customer_contacts (
  tenant_id uuid NOT NULL,
  customer_id uuid NOT NULL,
  contact_id uuid NOT NULL,
  relationship text,
  created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (tenant_id, customer_id, contact_id),
  FOREIGN KEY (tenant_id, customer_id) REFERENCES customers (tenant_id, id) ON DELETE CASCADE,
  FOREIGN KEY (tenant_id, contact_id) REFERENCES contacts (tenant_id, id) ON DELETE CASCADE
);

CREATE TABLE consent_records (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  tenant_id uuid NOT NULL REFERENCES tenants (id),
  contact_id uuid NOT NULL,
  decision text NOT NULL CHECK (decision IN ('opt_in', 'opt_out')),
  source text NOT NULL CHECK (source IN ('web_form', 'whatsapp_reply', 'admin_import', 'customer_contract')),
  evidence text,
  occurred_at timestamptz NOT NULL,
  recorded_by uuid REFERENCES users (id),
  created_at timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (tenant_id, contact_id) REFERENCES contacts (tenant_id, id)
);
CREATE TRIGGER trg_consent_append_only BEFORE UPDATE OR DELETE ON consent_records
  FOR EACH ROW EXECUTE FUNCTION forbid_update_delete();
CREATE INDEX ix_consent_contact ON consent_records (tenant_id, contact_id, occurred_at DESC, id DESC);

CREATE TABLE wialon_integrations (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  tenant_id uuid NOT NULL REFERENCES tenants (id),
  name text NOT NULL,
  base_url text NOT NULL,                                     -- host de Wialon Hosting (no verificado: viene de la cuenta)
  secret_ref text NOT NULL CHECK (secret_ref ~ '^[A-Z][A-Z0-9_]{2,63}$'),          -- NOMBRE de una variable de entorno con el token
  webhook_secret_ref text NOT NULL CHECK (webhook_secret_ref ~ '^[A-Z][A-Z0-9_]{2,63}$'),
  field_mapping jsonb NOT NULL DEFAULT '{}'::jsonb,           -- clave canonica -> clave de origen del push
  status text NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'paused')),
  last_synced_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, id),
  UNIQUE (tenant_id, name)
);

CREATE TABLE wialon_accounts (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  tenant_id uuid NOT NULL REFERENCES tenants (id),
  integration_id uuid NOT NULL,
  external_id text NOT NULL,
  name text,
  status text NOT NULL DEFAULT 'observed' CHECK (status IN ('observed', 'confirmed', 'ignored')),
  customer_id uuid,
  raw jsonb NOT NULL DEFAULT '{}'::jsonb,
  first_seen_at timestamptz NOT NULL DEFAULT now(),
  last_seen_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, id),
  UNIQUE (integration_id, external_id),
  FOREIGN KEY (tenant_id, integration_id) REFERENCES wialon_integrations (tenant_id, id) ON DELETE CASCADE,
  FOREIGN KEY (tenant_id, customer_id) REFERENCES customers (tenant_id, id)
);

CREATE TABLE wialon_resources (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  tenant_id uuid NOT NULL REFERENCES tenants (id),
  integration_id uuid NOT NULL,
  account_id uuid,
  external_id text NOT NULL,
  name text,
  raw jsonb NOT NULL DEFAULT '{}'::jsonb,
  last_seen_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, id),
  UNIQUE (integration_id, external_id),
  FOREIGN KEY (tenant_id, integration_id) REFERENCES wialon_integrations (tenant_id, id) ON DELETE CASCADE,
  FOREIGN KEY (tenant_id, account_id) REFERENCES wialon_accounts (tenant_id, id)
);

CREATE TABLE units (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  tenant_id uuid NOT NULL REFERENCES tenants (id),
  integration_id uuid NOT NULL,
  resource_id uuid,
  external_id text NOT NULL,
  name text NOT NULL,
  alias text,
  plate text,
  status text NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'inactive')),
  raw jsonb NOT NULL DEFAULT '{}'::jsonb,
  last_seen_at timestamptz,
  last_synced_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, id),
  UNIQUE (integration_id, external_id),
  FOREIGN KEY (tenant_id, integration_id) REFERENCES wialon_integrations (tenant_id, id) ON DELETE CASCADE,
  FOREIGN KEY (tenant_id, resource_id) REFERENCES wialon_resources (tenant_id, id)
);
CREATE INDEX ix_units_tenant_name ON units (tenant_id, lower(name));

CREATE TABLE unit_customer_assignments (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  tenant_id uuid NOT NULL REFERENCES tenants (id),
  unit_id uuid NOT NULL,
  customer_id uuid NOT NULL,
  valid_from timestamptz NOT NULL,
  valid_to timestamptz,                                       -- NULL = vigente
  created_by uuid REFERENCES users (id),
  created_at timestamptz NOT NULL DEFAULT now(),
  CHECK (valid_to IS NULL OR valid_to > valid_from),
  UNIQUE (tenant_id, id),
  FOREIGN KEY (tenant_id, unit_id) REFERENCES units (tenant_id, id),
  FOREIGN KEY (tenant_id, customer_id) REFERENCES customers (tenant_id, id),
  EXCLUDE USING gist (tenant_id WITH =, unit_id WITH =, tstzrange(valid_from, valid_to, '[)') WITH &&)
);

CREATE TABLE unit_access_grants (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  tenant_id uuid NOT NULL REFERENCES tenants (id),
  contact_id uuid NOT NULL,
  unit_id uuid NOT NULL,
  granted_by uuid REFERENCES users (id),
  valid_from timestamptz NOT NULL DEFAULT now(),
  valid_until timestamptz,
  revoked_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  CHECK (valid_until IS NULL OR valid_until > valid_from),
  UNIQUE (tenant_id, id),
  FOREIGN KEY (tenant_id, contact_id) REFERENCES contacts (tenant_id, id),
  FOREIGN KEY (tenant_id, unit_id) REFERENCES units (tenant_id, id)
);
CREATE INDEX ix_grants_contact_active ON unit_access_grants (tenant_id, contact_id) WHERE revoked_at IS NULL;
CREATE UNIQUE INDEX uq_grants_active ON unit_access_grants (tenant_id, contact_id, unit_id) WHERE revoked_at IS NULL;

-- ===== Paso 8: cola en Postgres ===========================================================
CREATE TABLE inbox_events (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  tenant_id uuid NOT NULL REFERENCES tenants (id),
  source text NOT NULL CHECK (source IN ('wialon', 'meta', 'replay')),
  integration_id uuid,
  dedupe_key text NOT NULL,
  payload jsonb NOT NULL,
  headers jsonb NOT NULL DEFAULT '{}'::jsonb,
  status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'processing', 'processed', 'ignored', 'failed', 'dead')),
  attempts integer NOT NULL DEFAULT 0,
  available_at timestamptz NOT NULL DEFAULT now(),
  locked_until timestamptz,
  received_at timestamptz NOT NULL DEFAULT now(),
  processed_at timestamptz,
  last_error text,
  test_run_id uuid,
  UNIQUE (tenant_id, dedupe_key)
);
CREATE INDEX ix_inbox_claim ON inbox_events (available_at) WHERE status IN ('pending', 'processing');

CREATE TABLE outbox_events (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  tenant_id uuid NOT NULL REFERENCES tenants (id),
  kind text NOT NULL CHECK (kind IN ('send_message', 'notify_admin')),
  dedupe_key text NOT NULL,
  payload jsonb NOT NULL,                                     -- {"outbound_message_id": "...", "outbound_created_at": "..."}
  status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'processing', 'done', 'failed', 'dead')),
  attempts integer NOT NULL DEFAULT 0,
  available_at timestamptz NOT NULL DEFAULT now(),
  locked_until timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  processed_at timestamptz,
  last_error text,
  UNIQUE (tenant_id, dedupe_key)
);
CREATE INDEX ix_outbox_claim ON outbox_events (available_at) WHERE status IN ('pending', 'processing');

-- ===== Paso 9: captura y modo prueba ======================================================
CREATE TABLE wialon_raw_payloads (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  tenant_id uuid NOT NULL REFERENCES tenants (id),
  integration_id uuid NOT NULL,
  kind text NOT NULL CHECK (kind IN ('discovery', 'push', 'event')),
  content_type text,
  sha256 text NOT NULL,
  size_bytes integer NOT NULL,
  payload jsonb NOT NULL,                                     -- ya redactado (token/eid/sid/at -> [REDACTED])
  received_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, id),
  FOREIGN KEY (tenant_id, integration_id) REFERENCES wialon_integrations (tenant_id, id) ON DELETE CASCADE
);
CREATE INDEX ix_raw_integration_received ON wialon_raw_payloads (tenant_id, integration_id, received_at DESC);

CREATE TABLE test_numbers (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  tenant_id uuid NOT NULL REFERENCES tenants (id),
  phone_e164 text NOT NULL CHECK (phone_e164 ~ '^\+[1-9][0-9]{7,14}$'),
  label text,
  is_active boolean NOT NULL DEFAULT true,
  created_by uuid REFERENCES users (id),
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, phone_e164)
);

CREATE TABLE test_runs (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  tenant_id uuid NOT NULL REFERENCES tenants (id),
  kind text NOT NULL CHECK (kind IN ('replay', 'simulate_inbound', 'manual')),
  status text NOT NULL DEFAULT 'running' CHECK (status IN ('running', 'completed', 'failed')),
  started_by uuid REFERENCES users (id),
  started_at timestamptz NOT NULL DEFAULT now(),
  finished_at timestamptz,
  summary jsonb NOT NULL DEFAULT '{}'::jsonb,
  UNIQUE (tenant_id, id)
);

-- ===== Paso 10: eventos, reglas y mensajes salientes (particionado mensual) ==================
CREATE TABLE gps_events (
  id uuid NOT NULL DEFAULT uuidv7(),
  tenant_id uuid NOT NULL REFERENCES tenants (id),
  integration_id uuid NOT NULL,
  unit_id uuid NOT NULL,
  event_type text NOT NULL,
  occurred_at timestamptz NOT NULL,
  received_at timestamptz NOT NULL DEFAULT now(),
  lat numeric(9, 6) CHECK (lat BETWEEN -90 AND 90),
  lon numeric(9, 6) CHECK (lon BETWEEN -180 AND 180),
  speed_kmh numeric(6, 1) CHECK (speed_kmh >= 0),
  address text,
  external_event_id text,
  inbox_event_id uuid,                                        -- sin FK (referencia blanda)
  raw_payload_id uuid,                                        -- sin FK (los crudos se purgan a los 90 dias)
  PRIMARY KEY (id, occurred_at),
  FOREIGN KEY (tenant_id, integration_id) REFERENCES wialon_integrations (tenant_id, id),
  FOREIGN KEY (tenant_id, unit_id) REFERENCES units (tenant_id, id)
) PARTITION BY RANGE (occurred_at);                           -- particiones gps_events_YYYY_MM
CREATE INDEX ix_gps_unit_time ON gps_events (tenant_id, unit_id, occurred_at DESC);
CREATE UNIQUE INDEX uq_gps_external ON gps_events (integration_id, external_event_id, occurred_at) WHERE external_event_id IS NOT NULL;

CREATE TABLE message_templates (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  tenant_id uuid NOT NULL REFERENCES tenants (id),
  name text NOT NULL,
  meta_template_name text NOT NULL,
  language text NOT NULL DEFAULT 'es_MX',
  category text NOT NULL CHECK (category IN ('marketing', 'utility', 'authentication')),
  status text NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'pending', 'approved', 'rejected', 'disabled')),
  body_preview text NOT NULL,
  param_names text[] NOT NULL DEFAULT '{}',
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, id),
  UNIQUE (tenant_id, name)
);

CREATE TABLE notification_rules (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  tenant_id uuid NOT NULL REFERENCES tenants (id),
  customer_id uuid NOT NULL,
  name text NOT NULL,
  event_type text NOT NULL,
  unit_ids uuid[],                                            -- NULL = todas las unidades del customer en ese momento
  template_id uuid NOT NULL,
  param_bindings text[] NOT NULL DEFAULT '{}',                -- fuentes ordenadas: unit.name, event.type, event.occurred_at, event.address, event.speed_kmh, customer.name
  stale_after_seconds integer NOT NULL DEFAULT 1800 CHECK (stale_after_seconds BETWEEN 60 AND 86400),
  cooldown_seconds integer NOT NULL DEFAULT 0 CHECK (cooldown_seconds >= 0),
  is_active boolean NOT NULL DEFAULT true,
  created_by uuid REFERENCES users (id),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, id),
  FOREIGN KEY (tenant_id, customer_id) REFERENCES customers (tenant_id, id),
  FOREIGN KEY (tenant_id, template_id) REFERENCES message_templates (tenant_id, id)
);
CREATE INDEX ix_rules_lookup ON notification_rules (tenant_id, customer_id, event_type) WHERE is_active;

CREATE TABLE rule_recipients (
  tenant_id uuid NOT NULL,
  rule_id uuid NOT NULL,
  contact_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (tenant_id, rule_id, contact_id),
  FOREIGN KEY (tenant_id, rule_id) REFERENCES notification_rules (tenant_id, id) ON DELETE CASCADE,
  FOREIGN KEY (tenant_id, contact_id) REFERENCES contacts (tenant_id, id)
);

CREATE TABLE outbound_messages (
  id uuid NOT NULL DEFAULT uuidv7(),
  created_at timestamptz NOT NULL DEFAULT now(),              -- clave de particion
  tenant_id uuid NOT NULL REFERENCES tenants (id),
  customer_id uuid,
  contact_id uuid NOT NULL,
  conversation_id uuid,                                       -- FK agregada en el paso 11
  rule_id uuid,
  template_id uuid,
  gps_event_id uuid,                                          -- sin FK (referencia blanda)
  test_run_id uuid,
  kind text NOT NULL CHECK (kind IN ('template', 'text')),
  category text NOT NULL CHECK (category IN ('marketing', 'utility', 'authentication', 'service')),
  body_rendered text NOT NULL,
  params jsonb NOT NULL DEFAULT '[]'::jsonb,
  status text NOT NULL DEFAULT 'queued' CHECK (status IN ('queued', 'sending', 'sent', 'delivered', 'read', 'failed', 'expired', 'blocked_by_budget')),
  failure_code text,                                          -- stale, consent_revoked, window_closed, provider_error, ...
  wamid text,
  provider text CHECK (provider IN ('meta', 'fake')),
  attempts integer NOT NULL DEFAULT 0,
  sending_started_at timestamptz,
  sent_at timestamptz,
  delivered_at timestamptz,
  read_at timestamptz,
  PRIMARY KEY (id, created_at),
  FOREIGN KEY (tenant_id, contact_id) REFERENCES contacts (tenant_id, id),
  FOREIGN KEY (tenant_id, customer_id) REFERENCES customers (tenant_id, id),
  FOREIGN KEY (tenant_id, rule_id) REFERENCES notification_rules (tenant_id, id),
  FOREIGN KEY (tenant_id, template_id) REFERENCES message_templates (tenant_id, id)
) PARTITION BY RANGE (created_at);                            -- particiones outbound_messages_YYYY_MM
CREATE INDEX ix_out_wamid ON outbound_messages (wamid) WHERE wamid IS NOT NULL;
CREATE INDEX ix_out_tenant_created ON outbound_messages (tenant_id, created_at DESC);
CREATE INDEX ix_out_customer_created ON outbound_messages (tenant_id, customer_id, created_at DESC);
CREATE INDEX ix_out_sending ON outbound_messages (sending_started_at) WHERE status = 'sending';

-- ===== Paso 11: conversaciones y mensajes entrantes ===========================================
CREATE TABLE conversations (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  tenant_id uuid NOT NULL REFERENCES tenants (id),
  contact_id uuid NOT NULL,
  status text NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'closed')),
  last_inbound_at timestamptz,
  window_expires_at timestamptz,                              -- last_inbound_at + 24 h
  needs_human boolean NOT NULL DEFAULT false,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, id),
  UNIQUE (tenant_id, contact_id),
  FOREIGN KEY (tenant_id, contact_id) REFERENCES contacts (tenant_id, id)
);
ALTER TABLE outbound_messages
  ADD FOREIGN KEY (tenant_id, conversation_id) REFERENCES conversations (tenant_id, id);

CREATE TABLE inbound_messages (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  tenant_id uuid NOT NULL REFERENCES tenants (id),
  conversation_id uuid NOT NULL,
  contact_id uuid NOT NULL,
  wamid text NOT NULL,
  msg_type text NOT NULL,
  body text,
  received_at timestamptz NOT NULL,
  inbox_event_id uuid,
  ai_run_id uuid,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, wamid),
  FOREIGN KEY (tenant_id, conversation_id) REFERENCES conversations (tenant_id, id),
  FOREIGN KEY (tenant_id, contact_id) REFERENCES contacts (tenant_id, id)
);
CREATE INDEX ix_inbound_conversation ON inbound_messages (tenant_id, conversation_id, received_at DESC);

-- ===== Paso 12: consumo y FinOps ===========================================================
CREATE TABLE rate_cards (                                     -- global de plataforma: sin tenant_id
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  provider text NOT NULL CHECK (provider IN ('meta_whatsapp', 'openai', 'gcp')),
  key text NOT NULL,                                          -- categoria de WhatsApp o ID de modelo
  country text NOT NULL DEFAULT '*',
  unit text NOT NULL CHECK (unit IN ('message', '1m_tokens')),
  component text NOT NULL DEFAULT 'default' CHECK (component IN ('default', 'input', 'cached_input', 'output')),
  price_usd numeric(14, 8),
  status text NOT NULL CHECK (status IN ('official', 'pending_official_rate')),
  effective_from date NOT NULL,
  effective_to date,
  source_url text NOT NULL,
  verified_at date NOT NULL,
  created_by uuid REFERENCES users (id),
  created_at timestamptz NOT NULL DEFAULT now(),
  CHECK ((status = 'official') = (price_usd IS NOT NULL)),
  CHECK (effective_to IS NULL OR effective_to > effective_from),
  UNIQUE (provider, key, country, component, effective_from)
);

CREATE TABLE usage_events (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  tenant_id uuid NOT NULL REFERENCES tenants (id),
  customer_id uuid,
  occurred_at timestamptz NOT NULL,
  kind text NOT NULL CHECK (kind IN ('whatsapp_message', 'openai_call')),
  feature text NOT NULL CHECK (feature IN ('alert', 'agent_reply', 'agent_ai', 'test')),
  category text,                                              -- WhatsApp: marketing/utility/authentication/service
  direction text CHECK (direction IN ('outbound', 'inbound')),
  country text,
  model text,
  tokens_in bigint,                                           -- entrada NO cacheada
  tokens_cached bigint,
  tokens_out bigint,
  quantity numeric(14, 3) NOT NULL DEFAULT 1,
  cost_estimated_usd numeric(14, 6),                          -- NULL mientras la tarifa esta pendiente
  cost_status text NOT NULL CHECK (cost_status IN ('estimated', 'pending_official_rate', 'not_billable')),
  rate_card_ids uuid[] NOT NULL DEFAULT '{}',
  source_type text NOT NULL CHECK (source_type IN ('outbound_message', 'ai_run')),
  source_id uuid NOT NULL,
  test_run_id uuid,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (source_type, source_id),
  FOREIGN KEY (tenant_id, customer_id) REFERENCES customers (tenant_id, id)
);
CREATE TRIGGER trg_usage_events_append_only BEFORE UPDATE OR DELETE ON usage_events
  FOR EACH ROW EXECUTE FUNCTION forbid_update_delete_unless_purge();
CREATE INDEX ix_usage_customer_time ON usage_events (tenant_id, customer_id, occurred_at);

CREATE TABLE usage_daily_rollups (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  tenant_id uuid NOT NULL REFERENCES tenants (id),
  customer_id uuid,
  usage_date date NOT NULL,
  kind text NOT NULL,
  category text NOT NULL DEFAULT '',
  direction text NOT NULL DEFAULT '',
  quantity numeric(14, 3) NOT NULL,
  cost_estimated_usd numeric(14, 6),
  pending_quantity numeric(14, 3) NOT NULL DEFAULT 0,         -- cantidad con tarifa pendiente
  tokens_total bigint NOT NULL DEFAULT 0,
  computed_at timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX uq_rollup_key ON usage_daily_rollups
  (tenant_id, COALESCE(customer_id, '00000000-0000-0000-0000-000000000000'::uuid), usage_date, kind, category, direction);

CREATE TABLE budgets (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  tenant_id uuid REFERENCES tenants (id),                     -- NULL solo para alcance platform
  scope_type text NOT NULL CHECK (scope_type IN ('platform', 'tenant', 'customer')),
  customer_id uuid,
  metric text NOT NULL CHECK (metric IN ('messages', 'ai_calls', 'ai_cost_usd', 'estimated_cost_usd')),
  period text NOT NULL CHECK (period IN ('day', 'month')),
  limit_value numeric(14, 3) NOT NULL CHECK (limit_value > 0),
  action text NOT NULL CHECK (action IN ('alert', 'block')),
  is_active boolean NOT NULL DEFAULT true,
  notified_period date,                                       -- ultimo periodo en que se aviso
  created_by uuid REFERENCES users (id),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  CHECK ((scope_type = 'platform' AND tenant_id IS NULL AND customer_id IS NULL)
      OR (scope_type = 'tenant' AND tenant_id IS NOT NULL AND customer_id IS NULL)
      OR (scope_type = 'customer' AND tenant_id IS NOT NULL AND customer_id IS NOT NULL)),
  FOREIGN KEY (tenant_id, customer_id) REFERENCES customers (tenant_id, id),
  UNIQUE NULLS NOT DISTINCT (scope_type, tenant_id, customer_id, metric, period)
);

CREATE TABLE infra_cost_entries (                             -- solo super_admin; global de plataforma
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  period_month date NOT NULL CHECK (extract(day FROM period_month) = 1),
  service text NOT NULL CHECK (service IN ('cloud_run', 'cloud_sql', 'pubsub', 'scheduler', 'secret_manager', 'logging', 'artifact_registry', 'other')),
  amount_usd numeric(14, 2) NOT NULL CHECK (amount_usd >= 0),
  source text NOT NULL CHECK (source IN ('manual', 'csv')),
  note text,
  created_by uuid REFERENCES users (id),
  created_at timestamptz NOT NULL DEFAULT now()
);

-- ===== Paso 16: IA ==========================================================================
CREATE TABLE ai_runs (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  tenant_id uuid NOT NULL REFERENCES tenants (id),
  conversation_id uuid NOT NULL,
  inbound_message_id uuid,
  contact_id uuid NOT NULL,
  customer_id uuid,
  model text NOT NULL,                                        -- copiado de OPENAI_MODEL al ejecutar
  status text NOT NULL CHECK (status IN ('ok', 'handoff', 'blocked_by_budget', 'error')),
  tokens_in bigint NOT NULL DEFAULT 0,
  tokens_cached bigint NOT NULL DEFAULT 0,
  tokens_out bigint NOT NULL DEFAULT 0,
  latency_ms integer,
  iterations integer NOT NULL DEFAULT 0,
  error_code text,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, id),
  FOREIGN KEY (tenant_id, conversation_id) REFERENCES conversations (tenant_id, id),
  FOREIGN KEY (tenant_id, contact_id) REFERENCES contacts (tenant_id, id),
  FOREIGN KEY (tenant_id, customer_id) REFERENCES customers (tenant_id, id)
);

CREATE TABLE ai_tool_executions (
  id uuid PRIMARY KEY DEFAULT uuidv7(),
  tenant_id uuid NOT NULL REFERENCES tenants (id),
  ai_run_id uuid NOT NULL,
  tool_name text NOT NULL CHECK (tool_name IN ('get_unit_status', 'get_last_position', 'get_recent_events', 'list_my_units')),
  unit_id uuid,
  authorized boolean NOT NULL,
  args jsonb NOT NULL DEFAULT '{}'::jsonb,
  result_summary text,
  duration_ms integer,
  created_at timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (tenant_id, ai_run_id) REFERENCES ai_runs (tenant_id, id)
);
CREATE TRIGGER trg_ai_tool_append_only BEFORE UPDATE OR DELETE ON ai_tool_executions
  FOR EACH ROW EXECUTE FUNCTION forbid_update_delete_unless_purge();
CREATE INDEX ix_ai_tool_run ON ai_tool_executions (tenant_id, ai_run_id);
```

**Conteo (derivado de este bloque):** 36 sentencias `CREATE TABLE` de negocio mas `alembic_version` (la crea la herramienta). Ningun `Verify` afirma ese numero: cada paso comprueba por nombre las tablas que le corresponden y `uv run alembic check` comprueba que los modelos y la base no derivan.

### Migrations
Herramienta: Alembic (`alembic.ini` en la raiz, `migrations/`). Los archivos de revision los nombra la herramienta (`uv run alembic revision --autogenerate -m "..."` o `uv run alembic revision -m "..."` para las escritas a mano: particiones, EXCLUDE, triggers); **nunca se inventa un nombre de archivo** y una revision aplicada o commiteada no se edita. Un hook de `alembic.ini` pasa cada revision nueva por `ruff check --fix` y `ruff format`. Las migraciones se ejecutan como paso previo del job de deploy, nunca al arrancar un contenedor; regla expand-then-contract (jamas una migracion destructiva en el mismo despliegue que el codigo que la necesita). Los datos de referencia (tarifas) NO viajan en migraciones: `uv run lockus seed-reference` los siembra de forma idempotente.

### Seed data
- E2E y datos de ejemplo: `uv run lockus seed-dev --reset` (solo con `ENVIRONMENT=local`) crea el tenant `lockus`, los usuarios `super@example.com`, `admin@example.com`, `operator@example.com`, `viewer@example.com` (contrasena = `SEED_DEV_PASSWORD`), clientes y contactos ficticios (`+5215500000001` en adelante), unidades de las fixtures, una regla, una plantilla aprobada y consumo de ejemplo.
- Referencia: `uv run lockus seed-reference` carga las tarifas verificadas (OpenAI) y las tarifas de WhatsApp Mexico como `pending_official_rate`.
- Primer arranque en la nube: `uv run lockus bootstrap-super-admin` (variables `BOOTSTRAP_SUPER_ADMIN_*` desde Secret Manager) y despues el super_admin crea el tenant y su primer admin desde el panel.

---

## 5. API Design

### Conventions
- Base path: `/api/v1` (JSON). Fuera de la base: `/healthz`, `/readyz`, `/webhooks/*`, `/internal/*`. OpenAPI en `/api/v1/openapi.json`; de ahi se generan los tipos TypeScript (`openapi-typescript`).
- Respuesta exitosa: **el recurso tal cual** (objeto) para una entidad; para listas `{"items": [...], "next_cursor": "<opaco>"|null}`. Sin envoltorio adicional. Mutaciones que crean devuelven 201 con el recurso; las que no devuelven contenido, 204.
- Errores (RFC 7807-like, siempre `Content-Type: application/problem+json`):
  `{"type": "https://lockus.mx/problems/<code>", "title": "...", "status": 422, "code": "<code>", "detail": "...", "request_id": "<uuid>", "errors": [{"field": "phone_e164", "message": "..."}]}` (`errors` solo en `validation_error`).
- Codigos de error y estado HTTP:

| code | HTTP | Cuando |
|---|---|---|
| `validation_error` | 422 | cuerpo/parametros invalidos |
| `invalid_credentials` | 401 | email o contrasena incorrectos (mismo mensaje en ambos casos) |
| `unauthorized` | 401 | sin sesion valida / sin credencial interna |
| `forbidden` | 403 | rol insuficiente |
| `csrf_failed` | 403 | `X-CSRF-Token` ausente o distinto de la cookie |
| `break_glass_required` | 403 | super_admin sin grant vigente sobre el tenant |
| `not_found` | 404 | no existe **o pertenece a otro tenant** |
| `method_not_allowed` | 405 | metodo no soportado |
| `conflict` | 409 | duplicado, solape de asignacion, FK cruzada |
| `unit_not_owned_by_customer` | 422 | acceso a unidad que el customer del contacto no posee |
| `template_not_approved` | 422 | regla apunta a plantilla no aprobada |
| `too_many_attempts` | 429 | throttling de login (`Retry-After`) |
| `database_not_configured` / `database_unavailable` / `migrations_pending` | 503 | `/readyz` |
| `internal_error` | 500 | error no controlado (sin traza) |

- Validacion: Pydantic v2 en cada ruta; los esquemas viven junto al router en `api/v1/` y los de dominio en `domain/`.
- Paginacion: por cursor. Parametros `limit` (default 50, max 200) y `cursor` (opaco = base64url de `(created_at, id)`); orden estable `created_at DESC, id DESC`.
- Idempotencia: webhooks por `dedupe_key` en `inbox_events` (Wialon: sha256 del cuerpo + integracion; Meta: `wamid` + estado); envios por `outbox_events.dedupe_key`; consumo por `(source_type, source_id)`. Las mutaciones del panel no usan llave de idempotencia (formularios con deshabilitado de boton).
- Autenticacion: cookie `lockus_session` + cabecera `X-CSRF-Token` en mutaciones; roles `S`=super_admin, `A`=admin, `O`=operator, `V`=viewer. Las rutas de tenant resuelven el tenant de la sesion (o de `X-Tenant-Id` + grant break-glass para `S`).
- Rate limits: login por throttling en BD (5 fallos/15 min por email, 20 por IP); resto sin limite propio en v1 (Cloud Run `max_instance_request_concurrency` acota la carga). Webhooks: sin limite, responden rapido.
- Telefonos: E.164 en BD; en respuestas, completos para `A`/`O` y con `mask_phone` (`+52xxxxxxx5678`) para `V`.

### Routes

| Method | Path | Description | Auth | Rate limit |
|---|---|---|---|---|
| POST | /api/v1/auth/login | Inicia sesion (cookies de sesion y CSRF) | public | throttling BD |
| POST | /api/v1/auth/logout | Revoca la sesion actual | S A O V | — |
| GET | /api/v1/auth/me | Usuario actual y rol | S A O V | — |
| POST | /api/v1/auth/change-password | Cambia contrasena (≥ 12 caracteres) | S A O V | — |
| GET | /api/v1/tenants/current | Tenant del usuario | A O V | — |
| PATCH | /api/v1/tenants/current/test-mode | Activa/desactiva modo prueba | A (con `can_use_test_mode`), S | — |
| GET | /api/v1/tenants | Lista tenants | S | — |
| POST | /api/v1/tenants | Crea tenant | S | — |
| PATCH | /api/v1/tenants/{id} | Edita tenant (estado, numero Meta) | S | — |
| POST | /api/v1/tenants/{id}/admins | Crea el primer admin del tenant | S | — |
| GET | /api/v1/users | Lista usuarios del tenant | A | — |
| POST | /api/v1/users | Crea usuario | A | — |
| GET | /api/v1/users/{id} | Detalle | A | — |
| PATCH | /api/v1/users/{id} | Rol, activo, `can_use_test_mode` | A | — |
| POST | /api/v1/users/{id}/revoke-sessions | Revoca todas las sesiones | A | — |
| GET | /api/v1/customers | Lista (cursor, `q`, `status`) | A O V | — |
| POST | /api/v1/customers | Crea cliente | A O | — |
| GET | /api/v1/customers/{id} | Detalle | A O V | — |
| PATCH | /api/v1/customers/{id} | Edita / desactiva | A O | — |
| GET | /api/v1/customers/{id}/summary | Unidades, contactos y consumo del periodo | A O V | — |
| GET | /api/v1/contacts | Lista (cursor, `q`) | A O V | — |
| POST | /api/v1/contacts | Crea contacto (E.164) | A O | — |
| GET | /api/v1/contacts/{id} | Detalle | A O V | — |
| PATCH | /api/v1/contacts/{id} | Edita / bloquea | A O | — |
| POST | /api/v1/customers/{id}/contacts | Vincula un contacto al cliente | A O | — |
| DELETE | /api/v1/customers/{id}/contacts/{contact_id} | Desvincula | A O | — |
| GET | /api/v1/contacts/{id}/consents | Historico de consentimientos | A O | — |
| POST | /api/v1/contacts/{id}/consents | Registra opt_in/opt_out (append-only) | A O | — |
| GET | /api/v1/units | Lista (cursor, `q`, `customer_id`) | A O V | — |
| GET | /api/v1/units/{id} | Detalle | A O V | — |
| PATCH | /api/v1/units/{id} | Alias / placa | A O | — |
| GET | /api/v1/units/{id}/assignments | Historial de asignaciones | A O V | — |
| POST | /api/v1/units/{id}/assignments | Asigna la unidad a un cliente | A O | — |
| POST | /api/v1/assignments/{id}/close | Cierra una asignacion | A O | — |
| GET | /api/v1/access-grants | Lista (`contact_id`, `unit_id`) | A | — |
| POST | /api/v1/access-grants | Otorga contacto × unidad | A | — |
| POST | /api/v1/access-grants/{id}/revoke | Revoca | A | — |
| GET | /api/v1/wialon-integrations | Lista integraciones | A | — |
| POST | /api/v1/wialon-integrations | Crea (valida `secret_ref`) | A | — |
| PATCH | /api/v1/wialon-integrations/{id} | Edita / pausa / `field_mapping` | A | — |
| POST | /api/v1/wialon-integrations/{id}/discovery | Ejecuta descubrimiento y sincroniza unidades | A | — |
| PATCH | /api/v1/wialon-accounts/{id} | Cambia `status` / vincula customer | A | — |
| GET | /api/v1/rules | Lista reglas | A O V | — |
| POST | /api/v1/rules | Crea (plantilla `approved` obligatoria) | A O | — |
| GET | /api/v1/rules/{id} | Detalle | A O V | — |
| PATCH | /api/v1/rules/{id} | Edita / activa | A O | — |
| PUT | /api/v1/rules/{id}/recipients | Reemplaza destinatarios | A O | — |
| GET | /api/v1/templates | Lista plantillas | A O V | — |
| POST | /api/v1/templates | Crea (queda `draft`) | A O | — |
| PATCH | /api/v1/templates/{id} | Edita | A O | — |
| POST | /api/v1/templates/{id}/status | Marca `pending`/`approved`/`rejected`/`disabled` | A, S | — |
| GET | /api/v1/messages | Log de mensajes salientes (cursor, filtros) | A O V | — |
| GET | /api/v1/conversations | Lista conversaciones | A O | — |
| GET | /api/v1/conversations/{id}/messages | Mensajes de una conversacion | A O | — |
| GET | /api/v1/dashboard/summary | Resumen: hoy, errores, presupuesto, salud | A O V | — |
| GET | /api/v1/usage/customers | Consumo por cliente (periodo) | A O V | — |
| GET | /api/v1/usage/customers/{id} | Detalle de consumo | A O V | — |
| GET | /api/v1/usage/customers/{id}/export.csv | CSV del consumo | A O V | — |
| GET | /api/v1/budgets | Lista presupuestos del tenant | A O V | — |
| POST | /api/v1/budgets | Crea (metricas `messages`/`ai_calls`; las de costo solo `S`) | A, S | — |
| PATCH | /api/v1/budgets/{id} | Edita | A, S | — |
| DELETE | /api/v1/budgets/{id} | Elimina | A, S | — |
| GET | /api/v1/audit-log | Auditoria (tenant, o plataforma para `S`) | A, S | — |
| GET | /api/v1/break-glass | Grants vigentes e historicos del tenant | A, S | — |
| POST | /api/v1/break-glass | Solicita acceso temporal (`tenant_id`, `reason`, `minutes` ≤ 60) | S | — |
| DELETE | /api/v1/break-glass/{id} | Revoca | S, A | — |
| GET | /api/v1/test-numbers | Lista numeros permitidos | A (permiso), S | — |
| POST | /api/v1/test-numbers | Agrega | A (permiso), S | — |
| DELETE | /api/v1/test-numbers/{id} | Elimina | A (permiso), S | — |
| POST | /api/v1/test-console/replay | Reproduce `wialon_raw_payloads` almacenados como `test_run` | S, A (permiso, solo a `test_numbers`) | — |
| POST | /api/v1/test-console/simulate-inbound | Simula un mensaje entrante | S | — |
| GET | /api/v1/test-console/runs/{id} | Resultados y costo estimado | S, A (permiso) | — |
| GET | /api/v1/test-console/trace/{gps_event_id} | Traza extremo a extremo | S | — |
| GET | /api/v1/platform/costs | Costo real por servicio (Meta, OpenAI, GCP) y consumo | S | — |
| POST | /api/v1/platform/infra-costs | Captura costo de infraestructura (manual/CSV) | S | — |
| GET | /api/v1/platform/health | Colas, ultimo evento por integracion, particiones, kill switch | S | — |
| GET | /api/v1/rate-cards | Tarifas vigentes e historico | S | — |
| POST | /api/v1/rate-cards | Nueva version de tarifa | S | — |
| GET | /api/v1/settings/kill-switch | Estado | S | — |
| PUT | /api/v1/settings/kill-switch | Enciende/apaga (con motivo) | S | — |
| GET | /healthz | Liveness `{"status":"ok","service":"..."}` | public | — |
| GET | /readyz | BD alcanzable y migraciones en el head | public | — |
| POST | /webhooks/wialon/{integration_id} | Recibe push de Wialon (`?k=<clave>`) | clave compartida | — |
| GET | /webhooks/meta | Handshake de verificacion de Meta | verify token | — |
| POST | /webhooks/meta | Eventos de Meta (firma `X-Hub-Signature-256`) | HMAC | — |
| POST | /internal/pubsub/push | Despierta a un worker (drena un lote) | OIDC / token interno | — |
| POST | /internal/sweeps/{name} | Barridos: `requeue-stale-inbox`, `requeue-stale-outbox`, `requeue-stale-sending`, `rollup-usage`, `ensure-partitions`, `silence-check`, `retention` | OIDC / token interno | — |

Los barridos se alojan asi: `event-worker` → `requeue-stale-inbox`, `rollup-usage`, `ensure-partitions`, `silence-check`, `retention`; `messaging-worker` → `requeue-stale-outbox`, `requeue-stale-sending`. Cloud Scheduler los invoca con OIDC.

### Critical endpoints — full detail

**1. `POST /api/v1/auth/login`**
- Request: `{"email": "admin@example.com", "password": "<>= 12 caracteres>"}`.
- 200: `{"user": {"id": "<uuid>", "email": "...", "display_name": "...", "role": "admin", "tenant_id": "<uuid>|null", "must_change_password": false}}` y cookies `lockus_session` (`HttpOnly`, `Secure`, `SameSite=Lax`, `Path=/`) y `lockus_csrf` (legible por JS).
- Errores: 401 `invalid_credentials` (mismo cuerpo para email desconocido o clave mala), 429 `too_many_attempts` con `Retry-After` (aun con clave correcta), 403 `forbidden` si el usuario o el tenant estan inactivos, 422 `validation_error`.
- Efectos: fila en `login_attempts`; `audit_log` (`auth.login_success` / `auth.login_failure`); `last_login_at`; rehash si `check_needs_rehash`.

**2. `POST /webhooks/wialon/{integration_id}?k=<clave>`**
- Request: cuerpo (JSON, form o query GET) hasta 1 MB; la clave `k` se compara en tiempo constante con la clave que resuelve `integration.webhook_secret_ref`.
- 200 `{"ok": true}` en cuanto el payload queda persistido (`wialon_raw_payloads` + una fila de `inbox_events`) y publicado a Pub/Sub; repetir el mismo cuerpo devuelve 200 y no agrega filas. 401 `unauthorized` si `k` no coincide (no escribe nada). 404 `not_found` si la integracion no existe o esta pausada. 413 si el cuerpo excede 1 MB.
- Caida de BD: publica el cuerpo crudo al topic `PUBSUB_TOPIC_INBOUND_RAW` y responde 200; si tambien falla, 503 para que el emisor reintente. Decision por defecto (la documentacion de Wialon sobre reintentos del push no se leyo): Pub/Sub como respaldo.
- Nunca ejecuta logica de negocio en la peticion.

**3. `POST /webhooks/meta`** (y `GET` para el handshake)
- GET: `hub.mode=subscribe`, `hub.verify_token`, `hub.challenge` → 200 con el `hub.challenge` como texto plano si el token coincide con `META_WEBHOOK_VERIFY_TOKEN`; 403 si no.
- POST: se calcula HMAC-SHA256 hexadecimal del cuerpo CRUDO con `META_APP_SECRET` y se compara en tiempo constante con la cabecera `X-Hub-Signature-256` (`sha256=<hex>`); falta o no coincide → 401 y no se escribe nada. Valido → una fila de `inbox_events` por cada `messages[].id` y por cada `statuses[].id`+estado; el tenant se resuelve con `metadata.phone_number_id`; 200 inmediato. Meta reintenta hasta 7 dias: la deduplicacion es obligatoria. El algoritmo y el nombre del header se confirman contra la documentacion/sandbox en el HUMAN CHECK de Meta.

**4. `POST /api/v1/rules`**
- Request: `{"customer_id": "<uuid>", "name": "Exceso de velocidad", "event_type": "overspeed", "unit_ids": null, "template_id": "<uuid>", "param_bindings": ["unit.name", "event.speed_kmh", "event.occurred_at"], "stale_after_seconds": 1800, "cooldown_seconds": 0, "recipient_contact_ids": ["<uuid>"]}`.
- Validacion: la plantilla debe tener `status='approved'` (422 `template_not_approved`); cada `param_bindings[i]` ∈ las 6 fuentes fijas y su cantidad igual a `len(template.param_names)`; los destinatarios deben estar vinculados al customer; `stale_after_seconds` entre 60 y 86400.
- 201 con la regla; `audit_log` `rule.created`. 403 `forbidden` para `V`; 404 si el customer/plantilla es de otro tenant.

**5. `GET /api/v1/usage/customers/{id}/export.csv?from=2026-10-01&to=2026-10-31`**
- Roles de Lockus: `Content-Type: text/csv; charset=utf-8`, sin BOM, fin de linea `\n`, primera linea exacta `date,kind,category,direction,quantity` y una fila por dia/kind/categoria/direccion. Nunca incluye costos.
- `super_admin` (con break-glass o por ruta de plataforma): primera linea `date,kind,category,direction,quantity,cost_estimated_usd,cost_status`; `cost_estimated_usd` vacio cuando `cost_status` es `pending_official_rate`.
- 422 si `from > to` o el rango excede 366 dias.

---

## 6. Frontend Architecture

SPA React 19 + Vite + TypeScript, **servida por la misma API** (`platform-api` monta `frontend/dist`): mismo origen, cookies httpOnly, sin CORS. UI en espanol es-MX.

### Routes
| Route | Page | Data source | Auth |
|---|---|---|---|
| `/login` | Login | `POST /auth/login` | public |
| `/cambiar-contrasena` | Cambio de contrasena (obligatorio si `must_change_password`) | `POST /auth/change-password` | user |
| `/` | Resumen (salud, mensajes hoy, errores, presupuesto) | `GET /dashboard/summary` | A O V |
| `/clientes` | Lista de clientes | `GET /customers` | A O V |
| `/clientes/:id` | Detalle: pestañas Unidades, Contactos, Consentimientos, Consumo | `GET /customers/{id}/summary` + subrecursos | A O V |
| `/unidades` | Unidades y asignaciones | `GET /units` | A O V |
| `/contactos` | Contactos, consentimientos y accesos a unidades | `GET /contacts`, `/access-grants` | A O V |
| `/reglas` · `/plantillas` | Reglas y plantillas | `GET /rules`, `/templates` | A O V (edicion A O) |
| `/mensajes` · `/conversaciones/:id` | Log de mensajes y conversaciones (enmascarado por rol) | `GET /messages`, `/conversations` | A O V (conversaciones A O) |
| `/consumo` | Consumo y reportes con CSV | `GET /usage/customers` | A O V |
| `/presupuestos` | Presupuestos del tenant | `GET /budgets` | A O V (edicion A) |
| `/usuarios` · `/auditoria` | Usuarios y auditoria | `GET /users`, `/audit-log` | A |
| `/integraciones` | Integraciones Wialon y cuentas observadas | `GET /wialon-integrations` | A |
| `/plataforma/costos` · `/plataforma/tarifas` · `/plataforma/salud` | Costos reales, tarifas, salud | `GET /platform/*`, `/rate-cards` | S |
| `/plataforma/pruebas` · `/plataforma/break-glass` | Consola de pruebas y break-glass | `GET/POST /test-console/*`, `/break-glass` | S (pruebas tambien A con permiso) |

### Rendering strategy
Todo es **client-only** (SPA). `index.html` y los assets con hash los sirve `platform-api` con `Cache-Control: public, max-age=31536000, immutable` para `/assets/*` y `no-cache` para `index.html`. Los datos se cargan con `@tanstack/react-query` (`staleTime` 30 s; `refetchOnWindowFocus` desactivado en tablas con filtros). Las rutas de `plataforma/*` tienen guardia de rol en el router **y** el backend responde 403 a otros roles.

### Component hierarchy
```
<App>                         (providers: QueryClient, Router, ThemeProvider)
  <RequireAuth>               (cliente: redirige a /login?next=...; cosmetico, el servidor decide)
    <AppLayout>               (header navy con <Logo/> + selector de tema + usuario; <SideNav/> por rol; <main id="contenido"> ; enlace "Saltar al contenido")
      <Outlet/>
  /clientes                   <CustomersPage>
                                <PageHeader/> <FilterBar/> <DataTable>(carga | vacio | error) <CursorPagination/>
  /clientes/:id               <CustomerDetailPage>
                                <Tabs: Unidades | Contactos | Consentimientos | Consumo>
  /plataforma/pruebas         <TestConsolePage> (solo S) <ReplayForm/> <SimulateInboundForm/> <RunResults/> <TracePanel/>
```

### State management
Estado de servidor: React Query. Formularios: `react-hook-form` + `zod`. Estado global minimo: la sesion (`/auth/me`) y el tema (`localStorage`, solo conveniencia). **No** va a estado global: listas, filtros (viven en la URL: `?q=`, `?cursor=`), resultados de formularios. Cliente API: `lib/api/client.ts` agrega `credentials: "same-origin"` y `X-CSRF-Token` (de la cookie `lockus_csrf`) a toda mutacion y convierte problem+json en `ApiError`. Mutaciones invalidan las queries del recurso; sin actualizaciones optimistas en v1.

### Loading, empty, and error states
Cada lista y cada superficie asincrona implementa los tres: **carga** (esqueleto con `role="status"` y texto accesible "Cargando…"), **vacio** (texto propio de la pantalla con la accion siguiente, p. ej. "Aun no hay clientes. Crea el primero.") y **error** (`role="alert"`, mensaje del problem+json sin tecnicismos y boton "Reintentar"). Las pruebas `screens-states.test.tsx` lo exigen para todas las pantallas.

---

## 7. Design System

Origen: logo LOCKUS "Tecnologia y seguridad" (azul ≈ `#007BBB`, marino ≈ `#00355C`). Verificado con el calculo de contraste (WCAG 2.x, luminancia relativa) de este bundle; los hex del brief que no llegaban a AA se ajustaron. **Una sola paleta de marca; temas por cliente = Non-Goal.** Fuente unica: `frontend/src/styles/tokens.css` (§19.6).

### Colors
| Token | Light | Dark | Usage |
|---|---|---|---|
| `--bg` | `#F5F8FB` | `#08141F` | fondo de pagina |
| `--surface` | `#FFFFFF` | `#0F2234` | tarjetas, tablas, modales |
| `--surface-2` | `#EAF0F6` | `#16304A` | cabeceras de tabla, zonas secundarias |
| `--border` | `#D3DEE9` | `#26425C` | separadores decorativos (no es limite de componente) |
| `--border-strong` | `#6F8296` | `#6F8CA6` | bordes de inputs, botones y tarjetas interactivas (≥ 3:1) |
| `--text` | `#0F1F2E` | `#E6EEF5` | texto base |
| `--text-muted` | `#4A5D70` | `#9DB2C6` | texto secundario |
| `--primary` | `#00709F` | `#3AA7E0` | botones primarios, enlaces, foco |
| `--primary-hover` | `#005E8E` | `#6BBFEA` | hover/active del primario |
| `--on-primary` | `#FFFFFF` | `#04121D` | texto sobre `--primary` |
| `--navy` | `#00355C` | `#0B2A45` | encabezado y barra lateral |
| `--on-navy` | `#FFFFFF` | `#E6EEF5` | texto sobre `--navy` |
| `--focus-ring` | `#00709F` | `#3AA7E0` | anillo de foco (2 px + offset 2) sobre fondos claros/superficies |
| `--focus-ring-on-navy` | `#7CC7F0` | `#7CC7F0` | anillo de foco dentro de la barra navy |
| `--success` / `--success-bg` | `#17703F` / `#E3F4EB` | `#4CC38A` / `#0F2E20` | confirmaciones, estados `sent`/`delivered` |
| `--warning` / `--warning-bg` | `#8A5A00` / `#FFF4DB` | `#F2B84B` / `#2B2108` | avisos, estados `expired`/pendiente |
| `--danger` / `--danger-bg` | `#B42318` / `#FDECEA` | `#FF7A6B` / `#3A1612` | errores, `failed`, destructivo |
| `--info` / `--info-bg` | `#00709F` / `#E1F0F9` | `#3AA7E0` / `#0E2D45` | informacion (= primario) |

**Contrast:** cada par declarado en `frontend/src/styles/contrast-pairs.json` cumple WCAG 2.2 AA (≥ 4.5:1 texto, ≥ 3:1 limites de componente y anillos de foco) en el bloque claro, el oscuro y el `@media (prefers-color-scheme: dark)`; `tests/contrast.test.ts` (paso 13) lo recalcula desde el CSS. Medidos al escribir este bundle, los tres pares mas ajustados: `--border-strong` sobre `--surface-2` claro **3.45:1** (minimo 3:1), `--info` sobre `--info-bg` claro **4.72:1** (minimo 4.5:1) y `--primary` sobre `--surface-2` claro **4.79:1** (minimo 4.5:1). Ajustes respecto al brief: `--primary` claro `#007BBB` daba 4.02:1 sobre `--surface-2` (falla) → `#00709F`; `--success` claro `#1B7F4B` daba 4.37:1 sobre `--surface-2` (falla) → `#17703F`; `--primary-hover` claro pasa a `#005E8E` para mantener la jerarquia. `--warning` `#8A5A00` sobre `#FFF4DB` da 5.42:1 y `--danger` `#B42318` sobre `#FDECEA` da 5.75:1.

### Typography
| Role | Family | Size / line-height | Weight | Tracking |
|---|---|---|---|---|
| Display | `system-ui, -apple-system, "Segoe UI", Roboto, sans-serif` | 32 px / 40 px | 600 | 0 |
| Heading | misma pila | 24 / 32, 20 / 28 y 16 / 24 | 600 | 0 |
| Body | misma pila | 14 px / 20 px en tablas · 16 px / 24 px en formularios | 400 | 0 |
| Mono | `ui-monospace, "SFMono-Regular", Consolas, monospace` | 14 px / 20 px (IDs, telefonos, wamid) | 400 | 0 |

**Font loading:** solo fuentes del sistema (sin descargas, sin `font-display`); la pila de respaldo es la propia pila.

### Spacing, radius, elevation
- Escala de espaciado (base 4 px): 4, 8, 12, 16, 24, 32 (`--space-1`…`--space-8`). Sin valores arbitrarios.
- Radios: 4 px (inputs, botones, chips) y 8 px (tarjetas, modales).
- Sombras: `--shadow-1: 0 1px 2px rgba(0, 0, 0, 0.12)` para tarjetas y menus; nada mas. Tablas con bordes, no sombras.
- Ancho maximo de contenido: 1280 px · Breakpoints: 360 (minimo usable), 768, 1024, 1280. Optimo en escritorio; ≥ 360 px debe funcionar sin scroll horizontal de pagina.

### Motion
Transiciones de color/opacidad de `--motion-fast` (120 ms) a `--motion-base` (150 ms), `ease-out`; nada de movimiento > 150 ms. `prefers-reduced-motion: reduce` pone ambas duraciones en 0 ms (ya en `tokens.css`).

### Component style
Utilitario y denso: tablas con filtros y paginacion, bordes `--border-strong` en controles, encabezado y barra lateral `--navy` con texto blanco, sin gradientes ni ilustraciones. Un componente nuevo pertenece si usa solo tokens, tiene los tres estados (carga/vacio/error), es operable por teclado y mantiene objetivos ≥ 24 px. Logo: `frontend/public/brand/lockus-logo.png` (lo pone el usuario); si falta, el texto `LOCKUS` en `--on-navy`.

---

## 8. Authentication & Authorization

### Provider and rationale
Sesiones de servidor propias con usuario y contrasena (sin 2FA en v1, decision del usuario; ver Non-Goals). Un solo sistema de identidad: la tabla `users`. Contrasenas con argon2id; sesion = token aleatorio de 32 bytes cuyo sha256 se guarda en `sessions` (revocable), entregado en cookie `HttpOnly`. Se descartan JWT sin estado (no se pueden revocar) y proveedores externos (costo, y super_admin/break-glass requieren reglas propias).

### Flows
- **Login:** `POST /auth/login` → cookies `lockus_session` y `lockus_csrf` → `GET /auth/me` → si `must_change_password`, redirige a `/cambiar-contrasena`. Fallos: 401 `invalid_credentials`, 429 `too_many_attempts` tras 5 fallos del email en 15 min (o 20 de la IP).
- **Sesion:** expira por inactividad (`SESSION_IDLE_MINUTES`=480) y por tope absoluto (`SESSION_ABSOLUTE_HOURS`=12); cada peticion valida hash, vigencia y `is_active` del usuario y del tenant.
- **Logout:** `POST /auth/logout` revoca la sesion. **Revocacion administrativa:** `POST /users/{id}/revoke-sessions`.
- **Alta de usuarios:** el admin crea al usuario con una contrasena temporal (`must_change_password=true`); no hay registro publico ni recuperacion por correo en v1 (el admin restablece). **Baja:** `is_active=false` (no se borra) y se revocan sus sesiones.
- **Primer super_admin:** `lockus bootstrap-super-admin` (variables `BOOTSTRAP_SUPER_ADMIN_*`); el super_admin crea el tenant y su primer admin.
- **Break-glass:** `POST /break-glass` con `tenant_id`, `reason` (≥ 10 caracteres) y `minutes` (≤ 60) → grant con `expires_at`; mientras vigente el super_admin envia `X-Tenant-Id` y ve el contenido del tenant (conversaciones, telefonos completos); cada peticion se audita y los admins del tenant lo ven en `GET /break-glass` y en un banner.

### Route protection
| Surface | Rule | Enforced where |
|---|---|---|
| `/api/v1/*` salvo `auth/login` | sesion valida + CSRF en mutaciones | `api/deps.py::current_session`, `security/csrf.py` |
| Rutas de tenant (customers, contacts, units, rules, messages, usage…) | rol del tenant, o `S` con break-glass vigente | `api/deps.py::tenant_context` + `security/rbac.py::require_role` |
| `/api/v1/tenants*` (salvo `/current`), `/platform/*`, `/rate-cards`, `/settings/*` | rol `S` | `require_role("super_admin")` |
| `/api/v1/test-console/*` | `S`; `A` con `can_use_test_mode` y solo a `test_numbers` | `require_role` + chequeo del permiso |
| `/webhooks/wialon/*` | clave compartida en tiempo constante | `services/ingress.py` |
| `/webhooks/meta` | verify token / HMAC del cuerpo crudo | `messaging/signature.py` |
| `/internal/*` | token interno (local) u OIDC de Google (`cloud`) | `queue/internal_auth.py::require_internal_caller` |
| Pantallas `/plataforma/*` del panel | guardia de rol (cosmetica) | `frontend/src/app/guard.tsx` — el servidor decide |

**Enforcement rule:** la autorizacion se comprueba en el servidor en cada peticion. Las guardias del cliente son cosmeticas y nunca el unico control. Un boton oculto no es un permiso.

### Roles and permissions
| Role | Can | Cannot |
|---|---|---|
| `super_admin` (JOIN DATA, sin tenant) | Crear/editar tenants y su primer admin; ver costos reales y consumo, salud; gestionar tarifas, kill switch, presupuestos de costo; consola de pruebas completa; solicitar break-glass; ver auditoria de plataforma | Leer conversaciones, mensajes con contenido o telefonos de un tenant sin grant break-glass vigente; pasar por alto el aislamiento |
| `admin` (Lockus) | Todo dentro de su tenant: usuarios, clientes, contactos, consentimientos, unidades y asignaciones, accesos a unidades (grants), integraciones Wialon, reglas, plantillas (incluido marcar `approved`), presupuestos de mensajes/IA, auditoria; consumo en cantidades; modo prueba si `can_use_test_mode`; ver los break-glass | Ver costos reales de JOIN, tarifas; crear presupuestos de costo; tocar otros tenants |
| `operator` (Lockus) | Crear/editar clientes, contactos (y consentimientos), asignaciones, reglas, plantillas (`draft`); ver mensajes, conversaciones y consumo | Gestionar usuarios, accesos a unidades, integraciones, presupuestos, auditoria |
| `viewer` (Lockus) | Leer paneles, listados y reportes con telefonos enmascarados | Cualquier mutacion; ver contenido de mensajes o conversaciones |
| Contacto final | Solo WhatsApp (alertas y consultas de sus unidades autorizadas) | Entrar al panel (Non-Goal v1) |

### Sessions
Token `secrets.token_urlsafe(32)`; en BD solo `sha256` (`token_hash`). Cookie `lockus_session`: `HttpOnly`, `Secure` (obligatorio en `cloud`; `COOKIE_SECURE=false` solo en `http://localhost`), `SameSite=Lax`, `Path=/`. CSRF por doble envio: cookie `lockus_csrf` (legible) + cabecera `X-CSRF-Token` en toda mutacion, verificada contra el `csrf_hash` de la sesion. Sin tokens en `localStorage`.

### Multi-tenancy / row-level isolation
Mecanismo en tres capas (ninguna es "acordarse de filtrar"): (1) **dependencia** `tenant_context` que fija el tenant desde la sesion (o el grant break-glass) e ignora cualquier `tenant_id` del cliente; (2) **repositorios** que reciben un `TenantContext` obligatorio y agregan `tenant_id = :tenant` a toda consulta; un id de otro tenant responde 404; (3) **base de datos**: `tenant_id NOT NULL` y FK compuestas `(tenant_id, id)` que hacen imposible a nivel de esquema enlazar filas de tenants distintos. Una prueba parametrizada recorre todas las rutas del paso 7 con ids ajenos. No se usa RLS de Postgres en v1 (conexiones agrupadas y `SET LOCAL` por peticion anaden complejidad); se reevalua al incorporar el segundo tenant (§20.3).

---

## 9. BUILD ORDER

Esta es la seccion para la que existe el blueprint. Todo lo anterior es contexto; esto es el conjunto de instrucciones. Un constructor que sigue la Seccion 9 al pie de la letra y se detiene cuando cada gate esta en verde, entrega el proyecto.

### The rules of a step

1. **Una sentada por paso.** Cada paso tiene 2–6 criterios de aceptacion y como maximo 5 grupos de archivos (un glob de modulo cuenta como un grupo; el esquema —modelos + la revision que emite Alembic— cuenta como un grupo; ver «Decisiones del arquitecto», punto 6). Si un paso crece mas, se parte. **Decision del arquitecto (aceptada explicitamente):** la regla de tamano de paso se cumple contando por GRUPOS (glob de modulo o esquema); ningun paso se parte por ello.
2. **Cada paso tiene los cuatro campos:** `Do`, `Done when`, `Verify`, `Checkpoint`. El `Checkpoint` es un bloque de shell literal: `git add -A && git commit -m "step NN: slug"` y `git tag step-NN-slug` (el tag es el destino de rollback del paso siguiente); las aserciones sobre estado commiteado van DESPUES del commit, dentro del Checkpoint.
3. **"Done when" es observable y automatizable** (forma EARS: **WHEN** … **THE SYSTEM SHALL** …). Prohibido «funciona», «se ve bien», «esta implementado».
4. **`Verify` es shell literal que se ejecuta desde la RAIZ DEL PROYECTO en Git Bash (Windows)** y cuya propia salida de estado enforza el resultado: cada linea sale 0 cuando el paso es correcto. Los gates de un codigo de salida distinto de 0 se escriben `status=0; cmd || status=$?; test "$status" -eq N`; nunca `!` ni `test $? -ne 0`. Ningun `Verify` necesita secretos reales de Meta, Wialon ni OpenAI; SI necesitan red, el proyecto GCP, `gcloud` autenticado y el proxy (prerrequisitos HUMAN CHECK). Ningun `Verify` usa `docker` ni `make`, y ningun argumento de un programa nativo empieza con `/` (Git Bash lo convierte en ruta de Windows).
5. **Un paso no esta terminado hasta que sus `Verify` pasan y los de los pasos anteriores siguen pasando.** Desde el paso 6 cada `Verify` incluye `uv run pytest` completo (el paso 14, solo de panel, ejecuta el equivalente del panel), asi un paso nuevo no rompe uno anterior.
6. **Nada se salta.** Si el paso N esta bloqueado, se detiene y se reporta; no se empieza el N+1.
7. **Ningun paso introduce un requisito que rompa el `Verify` de uno anterior.** La validacion de entorno es **por funcionalidad** (§10, columna *Required by step*): en `local`/`test` todo corre con fakes y ningun secreto es obligatorio; los secretos de Meta/Wialon/OpenAI solo se exigen cuando su proveedor real esta activo en `cloud`.
8. **Los numeros que un `Verify` afirma se cuentan, o se afirma una propiedad.** Este blueprint no afirma conteos de tablas, rutas ni pruebas: cada paso comprueba por nombre lo que crea y `alembic check` comprueba la deriva.
9. **Los artefactos generados no tienen nombre hasta que se generan:** migraciones (`uv run alembic revision`), tipos TS (`pnpm web:types`), lockfiles (`uv sync`, `pnpm install`). Se describen por el comando que los produce y se verifica su efecto, no su nombre.
10. **El primer artefacto ejecutable se ejecuta en el paso que lo crea:** el CLI `lockus` en el paso 1 (`--version`), cada uno de los 4 servicios en el paso 2 (`lockus smoke`) y su despliegue en Cloud Run en el paso 4 (`smoke_cloud.sh`).

### One step, one unit — the counting rule

Un paso de §9 = una tarea de `tasks.json` = un bloque de tarea en un archivo de `epics/`. Este bundle tiene **22 pasos** y **2 epicas** (`01` de 9 pasos y `02` de 13; el paso 22 se agrego el 2026-12-01 y los pasos 19 a 21 se agregaron el 2026-11-06 por decision del usuario, despues de la validacion y fuera del rango original de 5 a 9 pasos por epica): `01-foundations-core` (pasos 1–9: esqueleto, app factory, infra en GCP, Dockerfile y primer despliegue, BD, auth, dominio de clientes, cola, adaptador Wialon) y `02-delivery-panel-ops` (pasos 10–22: eventos y reglas, mensajeria, FinOps, panel, IA, Scheduler/alertas/presupuesto/CI-CD, cierre, base de conocimiento, autenticacion de contactos por WhatsApp, memoria del agente). Ids de tarea: `E1-T1`…`E1-T9` ↔ pasos 1–9 y `E2-T1`…`E2-T13` ↔ pasos 10–22. Los pasos que dependen de cuentas externas reales (habilitar los proveedores reales Meta, Wialon y OpenAI) **no son pasos**: son HUMAN CHECK con criterio observable en §10 y §20.1; los `Verify` usan fakes de esos tres proveedores. Los prerrequisitos de GCP (proyecto GCP nuevo, `gcloud` autenticado, proxy) tambien son HUMAN CHECK, pero SI los necesitan los `Verify` desde el paso 3.

### Step map

| # | Step | Depends on | Touches | Gate |
|---|---|---|---|---|
| 1 | Esqueleto del repositorio y herramientas | — | `src/lockus/cli.py` · `src/lockus/commands/__init__.py` · `tests/test_toolchain.py` · `.github/workflows/ci.yml` · `README.md` | `uv run pytest tests/test_toolchain.py` |
| 2 | Configuracion, fabrica de apps, salud y logging estructurado | 1 | `src/lockus/core/**` · `src/lockus/services/**` · `src/lockus/commands/**` · `tests/test_app_factory.py` | `uv run lockus smoke --service platform-api` |
| 3 | Infra en un proyecto GCP nuevo: Terraform, proxy y base de datos | 2 | `infra/terraform/**` · `tests/infra/**` | `uv run pytest tests/infra/test_db_reachable.py` |
| 4 | Dockerfile unico y primer despliegue a Cloud Run | 3 | `Dockerfile` · `tests/infra/**` | `bash scripts/smoke_cloud.sh` |
| 5 | Base de datos base: Alembic, presupuesto de conexiones y tablas del nucleo | 4 | `src/lockus/db/**` · `migrations/env.py` · `src/lockus/services/app_factory.py` · `tests/db/**` | `uv run pytest tests/db` |
| 6 | Autenticacion, RBAC y break-glass | 5 | `src/lockus/security/**` · `src/lockus/domain/{__init__.py,accounts/**}` · `src/lockus/api/**` · `src/lockus/commands/bootstrap_super_admin.py` · `tests/{auth,support}/**` | `uv run pytest tests/auth` |
| 7 | Dominio de clientes, contactos, consentimiento, unidades y accesos | 6 | `src/lockus/db/**` · `src/lockus/domain/clients/**` · `src/lockus/api/v1/**` · `tests/clients/**` | `uv run pytest tests/clients` |
| 8 | Inbox/outbox en Postgres, entrypoints, adaptador Pub/Sub y barridos | 5 | `src/lockus/queue/**` · `src/lockus/services/**` · `src/lockus/db/**` · `tests/queue/**` | `uv run pytest tests/queue` |
| 9 | Adaptador Wialon de solo lectura, descubrimiento, captura y replay | 7, 8 | `src/lockus/integrations/{__init__.py,wialon/**}` · `src/lockus/commands/wialon_spike.py` · `src/lockus/db/**` · `src/lockus/{api/v1/wialon_integrations.py,domain/wialon_integrations.py}` · `tests/wialon/**` | `uv run pytest tests/wialon` |
| 10 | Ingreso de eventos, gps_events, motor de reglas y outbox | 7, 8, 9 | `src/lockus/rules/**` · `src/lockus/services/**` · `src/lockus/db/**` · `src/lockus/commands/ensure_partitions.py` · `tests/events/**` | `uv run pytest tests/events` |
| 11 | Worker de mensajeria y WhatsApp (fake y Meta), plantillas, ventana 24 h, reintentos | 10 | `src/lockus/messaging/**` · `src/lockus/services/**` · `src/lockus/api/v1/**` · `{src/lockus/db/models/events.py,src/lockus/db/models/messaging.py,migrations/versions/**}` · `tests/messaging/**` | `uv run pytest tests/messaging` |
| 12 | Consumo y FinOps: tarifas, usage_events, presupuestos, rollups y kill switch | 11 | `src/lockus/finops/**` · `src/lockus/messaging/**` · `src/lockus/api/v1/**` · `{src/lockus/db/models/finops.py,migrations/versions/**}` · `tests/finops/**` | `uv run pytest tests/finops` |
| 13 | Panel base: tokens de diseno, layout, login, guardia de rutas, tipos OpenAPI y prueba de contraste | 6 | `frontend/src/**` · `frontend/tests/**` · `src/lockus/services/**` · `src/lockus/commands/{export_openapi,smoke}.py` · `tests/test_static_mount.py` | `pnpm --filter lockus-web test` |
| 14 | Panel: pantallas operativas (clientes, unidades, contactos, reglas, plantillas, mensajes) | 11, 12, 13 | `frontend/src/features/**` · `frontend/src/components/**` · `frontend/src/app/routes.tsx` · `frontend/tests/**` | `pnpm --filter lockus-web test` |
| 15 | Panel: consumo, presupuestos, usuarios, auditoria y consola super_admin | 12, 14 | `frontend/src/{features,app}/**` · `src/lockus/{api/v1/**,finops/reports.py,ops/__init__.py,ops/health.py,ops/test_console.py}` · `src/lockus/commands/seed.py` · `tests/web_api/**` · `frontend/tests/**` | `pnpm --filter lockus-web e2e` |
| 16 | Gateway de IA, agent loop, herramientas de solo lectura y autorizacion | 11, 12 | `src/lockus/ai/**` · `src/lockus/messaging/**` · `{src/lockus/db/models/ai.py,migrations/versions/**}` · `tests/ai/**` | `uv run pytest tests/ai` |
| 17 | Endurecimiento del entorno unico: Scheduler, alertas, presupuesto y CI/CD | 15, 16 | `infra/terraform/**` · `.github/workflows/**` · `tests/infra/**` | `uv run pytest tests/infra` |
| 18 | Resiliencia y cierre: carga, simulacros de caida, retencion, runbooks y modelo de costos | 15, 16, 17 | `src/lockus/ops/**` · `src/lockus/commands/**` · `docs/**` · `tests/resilience/**` | `uv run lockus load-test --requests 300 --concurrency 20` |

#### Step 1 — Esqueleto del repositorio y herramientas

**Do**
El esqueleto del proyecto ya esta en la raiz (no hay copia desde `workspace/`): `pyproject.toml`, `package.json`, `pnpm-workspace.yaml`, `scripts/*.sh` (herramientas, proxy, Terraform, despliegue), `.env.example`, `.gitignore`, las configs de ruff/mypy/pytest, `frontend/*` y `src/lockus/__init__.py` **existen antes de este paso** y NO se crean aqui. Este paso añade lo minimo que los ejecuta y lo prueba de punta a punta.

`tests/test_toolchain.py` contiene exactamente estas comprobaciones: (a) `sys.version_info[:2] == (3, 14)`; (b) `lockus.__version__ == "0.1.0"` y que `lockus.cli.main(["--version"])` imprime `lockus 0.1.0` (usar `capsys`); (c) `.python-version` vale `3.14` y `.nvmrc` empieza con `24.`; (d) `pyproject.toml` declara el script `lockus = "lockus.cli:main"` y `tool.ruff.extend-exclude` contiene `blueprints`; (e) via `subprocess.run(["git", "check-ignore", "-q", "credential_whatsapp.env"])` el codigo de retorno es 0 (ignorado) y para `.env.example` es 1 (no ignorado); cualquier otro codigo falla la prueba; (f) `git check-ignore -q tools/bin/terraform.exe` devuelve 0 (las herramientas descargadas no se commitean).

`ci.yml`: disparadores `push` y `pull_request`; job `backend` con `actions/checkout`, `astral-sh/setup-uv` (version de uv `0.13.6`), servicio `postgres:18.6` del runner de GitHub Actions (contenedor de servicio del runner, NO Docker local; usuario `lockus`, contrasena de CI `ci_only_password`, base `lockus_test`, `health-cmd pg_isready`), `uv sync --frozen`, `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src`, `uv run pytest --cov` con `TEST_DATABASE_URL` apuntando al servicio; job `frontend` con `pnpm/action-setup`, `actions/setup-node` (`node-version-file: .nvmrc`), `pnpm install --frozen-lockfile`, `pnpm web:lint`, `pnpm web:typecheck`, `pnpm web:test`, cuyos pasos de lint/typecheck/test llevan `if: hashFiles('frontend/src/main.tsx') != ''` A NIVEL DE PASO, no del job (el panel aparece en el paso 13). Las versiones de las actions son las de §11.

Archivos del paso (Files touched):
- `src/lockus/cli.py` — nuevo: `main(argv=None) -> int` con argparse; `--version` configura stdout con LF (`sys.stdout.reconfigure` con salto de linea LF) y escribe exactamente `lockus 0.1.0` seguido de un LF (valor de `lockus.__version__`; sin CR en Windows); descubre subcomandos importando cada modulo de `lockus.commands` y llamando `register(subparsers)`
- `src/lockus/commands/__init__.py` — nuevo: paquete de subcomandos (docstring, sin logica)
- `tests/test_toolchain.py` — nuevo: prueba del esqueleto (ver abajo)
- `.github/workflows/ci.yml` — nuevo: CI base con los pines de §11
- `README.md` — nuevo: arranque rapido (comandos de §19.1) y el aviso sobre `credential_whatsapp.env`

**Done when**
- [ ] WHEN `uv run lockus --version` runs THE SYSTEM SHALL print exactly `lockus 0.1.0` and exit 0.
- [ ] WHEN `uv run pytest tests/test_toolchain.py` runs THE SYSTEM SHALL pass, asserting Python 3.14, `lockus.__version__ == "0.1.0"`, that git ignores `credential_whatsapp.env` and does not ignore `.env.example`.
- [ ] WHEN `uv run ruff check .`, `uv run ruff format --check .` and `uv run mypy src` run from the project root with the bundle present at `blueprints/lockus-platform/` THE SYSTEM SHALL exit 0 on each because `blueprints` is excluded.
- [ ] WHEN `pnpm --filter lockus-web exec tsc --version` runs THE SYSTEM SHALL report `Version 5.9.3`.
- [ ] WHEN `./tools/bin/terraform.exe version` and `./tools/bin/cloud-sql-proxy.exe --version` run THE SYSTEM SHALL exit 0 on each, and the first SHALL report `Terraform v1.17.0`.

**Verify**
```bash
test "$(uv run lockus --version)" = "lockus 0.1.0"   # expect: exit 0
uv run pytest tests/test_toolchain.py   # expect: exit 0, 0 failed
uv run ruff check .   # expect: exit 0
uv run ruff format --check .   # expect: exit 0
uv run mypy src   # expect: exit 0
pnpm --filter lockus-web exec tsc --version | grep -q "Version 5.9.3"   # expect: exit 0
./tools/bin/terraform.exe version | grep -q "Terraform v1.17.0"   # expect: exit 0
./tools/bin/cloud-sql-proxy.exe --version   # expect: exit 0
```

**Checkpoint**
```bash
git add -A && git commit -m "step 01: toolchain"
git tag step-01-toolchain
git ls-files --error-unmatch src/lockus/cli.py   # expect: exit 0 — ya commiteado una linea arriba
# rollback si el paso 02 falla: git reset --hard step-01-toolchain
```

---

#### Step 2 — Configuracion, fabrica de apps, salud y logging estructurado

**Do**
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

Archivos del paso (Files touched):
- `src/lockus/core/**` — nuevo: `config.py` (Settings), `logging.py` (structlog JSON + enmascarado), `errors.py` (problem+json), `context.py` (request id)
- `src/lockus/services/**` — nuevo: `app_factory.py` (`create_app`, registro `SERVICES`), `platform_api.py`, `ingress.py`, `event_worker.py`, `messaging_worker.py`
- `src/lockus/commands/**` — nuevo: `serve.py` (`lockus serve`) y `smoke.py` (`lockus smoke`)
- `tests/test_app_factory.py` — nuevo: pruebas de configuracion, salud, errores, enmascarado

**Done when**
- [ ] WHEN `uv run lockus smoke --service <s>` runs for each of `platform-api`, `integration-ingress`, `event-worker` and `messaging-worker` THE SYSTEM SHALL start that service on a free port, receive 200 with JSON `{"status":"ok","service":"<s>"}` from `/healthz` and exit 0.
- [ ] WHEN `GET /readyz` is called with `DATABASE_URL` empty THE SYSTEM SHALL return 503 `application/problem+json` whose `code` is `database_not_configured`.
- [ ] WHEN a handler raises an unhandled exception THE SYSTEM SHALL return 500 `application/problem+json` with `code` `internal_error`, no stack trace in the body, and a `request_id` equal to the `X-Request-ID` response header.
- [ ] WHEN a log event contains `+5215512345678` THE SYSTEM SHALL emit it masked as `+52xxxxxxx5678`, and values under keys `token`, `secret`, `password`, `authorization` and `api_key` SHALL be emitted as `[REDACTED]`.
- [ ] WHEN `Settings` loads with `ENVIRONMENT=cloud` and `META_ACCESS_TOKEN` empty while `WHATSAPP_PROVIDER=meta` THE SYSTEM SHALL raise a validation error naming `META_ACCESS_TOKEN`, and with `ENVIRONMENT=local` it SHALL load using defaults only.
- [ ] WHEN any response is served THE SYSTEM SHALL include the headers `X-Content-Type-Options: nosniff`, `Referrer-Policy: same-origin` and a `Content-Security-Policy` containing `frame-ancestors 'none'`.

**Verify**
```bash
uv run lockus smoke --service platform-api   # expect: exit 0, imprime `smoke ok: <servicio>`
uv run lockus smoke --service integration-ingress   # expect: exit 0, imprime `smoke ok: <servicio>`
uv run lockus smoke --service event-worker   # expect: exit 0, imprime `smoke ok: <servicio>`
uv run lockus smoke --service messaging-worker   # expect: exit 0, imprime `smoke ok: <servicio>`
uv run pytest tests/test_app_factory.py   # expect: exit 0, 0 failed
uv run ruff check .   # expect: exit 0
uv run ruff format --check .   # expect: exit 0
uv run mypy src   # expect: exit 0
```

**Checkpoint**
```bash
git add -A && git commit -m "step 02: app-factory"
git tag step-02-app-factory
git ls-files --error-unmatch src/lockus/services/app_factory.py   # expect: exit 0 — ya commiteado una linea arriba
# rollback si el paso 03 falla: git reset --hard step-02-app-factory
```

---

#### Step 3 — Infra en un proyecto GCP nuevo: Terraform, proxy y base de datos

**Do**
**Camino B: no hay Docker local. Hay UN SOLO entorno: un proyecto GCP NUEVO y AISLADO (nunca `flora-471805`). La base de datos (aplicacion y pruebas) es una unica instancia Cloud SQL `lockus-db` con las bases `lockus` y `lockus_test`, alcanzada por Cloud SQL Auth Proxy.** Ya existen (emitidos en §19.6 y ya presentes en la raiz del proyecto): `scripts/tools_install.sh` (descarga `terraform` y `cloud-sql-proxy` a `./tools/bin`), `scripts/tf.sh`, `scripts/proxy_up.sh`, `scripts/proxy_down.sh`, `scripts/db_start.sh`, `scripts/db_stop.sh`, `scripts/deploy.sh` y `scripts/smoke_cloud.sh`. Este paso escribe la infraestructura como codigo y la aplica.

**Prerrequisitos HUMAN CHECK (§10 y §20.1; el constructor NO los inventa):** proyecto GCP nuevo con facturacion; `gcloud auth login` y `gcloud auth application-default login`; `gcloud config get-value project` imprime el id del proyecto nuevo y `GCP_PROJECT_ID`/`GCP_REGION` estan en `.env`; las APIs `serviceusage.googleapis.com` y `cloudresourcemanager.googleapis.com` habilitadas a mano (Terraform necesita esas dos para habilitar el resto); la organizacion no bloquea IP publica en Cloud SQL (politica `constraints/sql.restrictPublicIp`, nombre UNVERIFIED); `./tools/bin/cloud-sql-proxy.exe --version` sale 0 en el equipo corporativo (AppLocker).

Terraform (`./tools/bin/terraform.exe` via `bash scripts/tf.sh <init|validate|fmt|plan|apply|output>`; estado LOCAL en `infra/terraform/terraform.tfstate`, ignorado por git; `hashicorp/google` 8.9.0, `hashicorp/random` sin version verificada → "verify before install"): `versions.tf` (`required_version`, proveedores), `variables.tf` (`project_id`, `region` default `us-central1`, `db_tier` default `db-g1-small`, `db_high_availability` default `false`), `apis.tf` (`google_project_service` para run, sqladmin, cloudbuild, artifactregistry, secretmanager, pubsub, cloudscheduler, iam, serviceusage y cloudresourcemanager, todos con sufijo `.googleapis.com`), `artifact.tf` (repositorio Docker `lockus`), `sql.tf` (instancia PostgreSQL 18 `lockus-db`, edicion Enterprise, `db_tier` con respaldo documentado: si el tier compartido no admite PG18, usar el custom mas pequeno soportado; **IP publica habilitada con `authorized_networks` VACIO** —el acceso es solo via Auth Proxy con IAM—, HA solo si `db_high_availability` (default `false`), `deletion_protection = true`, backups automaticos y recuperacion a un punto en el tiempo (PITR) activos; bases `lockus` y `lockus_test`; usuario `lockus_app` con `random_password` alfanumerica), `secrets.tf` (secreto `lockus-db-password` con la contrasena generada; permisos `roles/secretmanager.secretAccessor`, `roles/cloudsql.client` y `roles/run.builder` para la cuenta de servicio de Compute por defecto —el primer despliegue falla si falta `run.builder` y tarda minutos en propagar—), `pubsub.tf` (topics `lockus-inbound-events`, `lockus-outbound-events`, `lockus-inbound-raw`, `lockus-dlq`), `run.tf` (4 `google_cloud_run_v2_service` llamados `lockus-<servicio>` con `scaling.max_instance_count` y `max_instance_request_concurrency` leidos de `infra/connection_budget.json` via `jsondecode(file(...))`, imagen inicial publica de ejemplo, acceso privado (sin `allUsers`) y `lifecycle { ignore_changes }` sobre imagen y variables que fija `deploy.sh`) y `outputs.tf` (`cloudsql_instance_connection_name`, `artifact_repo`, URLs). `bash scripts/tf.sh apply` termina escribiendo `CLOUDSQL_INSTANCE_CONNECTION_NAME` en `.env` con `sed` (nadie lee `.env`). El Scheduler, las alertas y el presupuesto GCP llegan en el paso 17.

Pruebas (`tests/infra/`): `test_terraform_static.py` revisa con texto y regex (sin parser HCL) cada propiedad de los criterios; `test_scripts_static.py` lee `scripts/*.sh` y exige que no contengan `docker`, que `db_stop.sh` use `--activation-policy=NEVER` y `db_start.sh` `--activation-policy=ALWAYS`; `test_db_reachable.py` se conecta con `TEST_DATABASE_URL` (marcado `db`) y comprueba `server_version_num >= 180000` y que `current_database()` termine en `_test`.

Archivos del paso (Files touched):
- `infra/terraform/**` — nuevo: `versions.tf`, `variables.tf`, `apis.tf`, `artifact.tf`, `sql.tf`, `secrets.tf`, `pubsub.tf`, `run.tf`, `outputs.tf`
- `tests/infra/**` — nuevo: `test_terraform_static.py`, `test_scripts_static.py`, `test_db_reachable.py`

**Done when**
- [ ] WHEN `bash scripts/tf.sh init`, `bash scripts/tf.sh fmt` and `bash scripts/tf.sh validate` run THE SYSTEM SHALL exit 0 on each.
- [ ] WHEN `tests/infra/test_terraform_static.py` scans `infra/terraform` with text and regex checks THE SYSTEM SHALL find four Cloud Run services with an explicit `max_instance_count` taken from `infra/connection_budget.json`, the Artifact Registry repository `lockus`, a Cloud SQL instance with the databases `lockus` and `lockus_test`, an empty authorized-networks list, `deletion_protection` enabled with automated backups and point-in-time recovery, the secret `lockus-db-password`, the four Pub/Sub topics including the DLQ, and no secret literal.
- [ ] WHEN `tests/infra/test_scripts_static.py` scans `scripts` THE SYSTEM SHALL find no `docker` command, `--activation-policy=NEVER` in `db_stop.sh` and `--activation-policy=ALWAYS` in `db_start.sh`.
- [ ] WHEN `bash scripts/tf.sh apply` completes with the HUMAN CHECK prerequisites met THE SYSTEM SHALL exit 0 and `bash scripts/tf.sh output` SHALL print `cloudsql_instance_connection_name`.
- [ ] WHEN `bash scripts/proxy_up.sh` runs THE SYSTEM SHALL exit 0 with the proxy listening on 127.0.0.1 port 54329, and `tests/infra/test_db_reachable.py` SHALL pass against the `_test` database of PostgreSQL 18.

**Verify**
```bash
bash scripts/tf.sh init   # expect: exit 0
bash scripts/tf.sh fmt   # expect: exit 0
bash scripts/tf.sh validate   # expect: exit 0
uv run pytest tests/infra/test_terraform_static.py   # expect: exit 0, 0 failed
uv run pytest tests/infra/test_scripts_static.py   # expect: exit 0, 0 failed
bash scripts/tf.sh apply   # expect: exit 0
bash scripts/tf.sh output | grep -q cloudsql_instance_connection_name   # expect: exit 0
bash scripts/proxy_up.sh   # expect: exit 0
uv run pytest tests/infra/test_db_reachable.py   # expect: exit 0, 0 failed
uv run ruff check .   # expect: exit 0
uv run ruff format --check .   # expect: exit 0
uv run mypy src   # expect: exit 0
```

**Checkpoint**
```bash
git add -A && git commit -m "step 03: infra"
git tag step-03-infra
git ls-files --error-unmatch infra/terraform/versions.tf   # expect: exit 0 — ya commiteado una linea arriba
# rollback si el paso 04 falla: git reset --hard step-03-infra
```

---

#### Step 4 — Dockerfile unico y primer despliegue a Cloud Run

**Do**
`Dockerfile` (imagen unica para los 4 servicios, construida por **Cloud Build** con `gcloud builds submit`; no hay Docker local): etapa `web` `FROM node:24-slim` con `RUN corepack enable` (usa el campo `packageManager` `pnpm@12.15.0` de `package.json`) y luego `pnpm install --frozen-lockfile` y, solo si existe `frontend/src/main.tsx` (el panel aparece en el paso 13), `pnpm --filter lockus-web build` (si no, crea un `frontend/dist` vacio para que el `COPY` de la etapa final funcione); etapa `build` `FROM python:3.14-slim-trixie` con `uv` copiado de `ghcr.io/astral-sh/uv:0.13.6`: `COPY pyproject.toml uv.lock` → `uv sync --frozen --no-dev --no-install-project` → `COPY src/` → `uv sync --frozen --no-dev --no-editable` (venv en `/app/.venv`); etapa final `FROM python:3.14-slim-trixie` que copia `.venv` a `/app/.venv`, `alembic.ini`, `migrations/` y `frontend/dist` a `/app/static`, y fija `STATIC_DIR=/app/static`, `PYTHONUNBUFFERED=1`, `ENV PATH=/app/.venv/bin:$PATH`, `USER` no root, `EXPOSE 8080`, `ENV PORT=8080` y `ENTRYPOINT ["lockus","serve","--host","0.0.0.0"]`. El servicio se elige con `LOCKUS_SERVICE`. Un solo contenedor por instancia, sin gunicorn. Cloud Build sube el arbol respetando `.gitignore` (por eso `.env`, `credential_whatsapp.env`, `tools/`, `blueprints/` y `node_modules/` no viajan).

`bash scripts/deploy.sh` (emitido en §19.6) ejecuta `gcloud builds submit --tag <region>-docker.pkg.dev/<proyecto>/lockus/lockus:latest .` y, por cada servicio, `gcloud run deploy lockus-<servicio> --image ... --max-instances/--concurrency` (valores de `infra/connection_budget.json`) `--no-allow-unauthenticated --add-cloudsql-instances ... --set-env-vars ENVIRONMENT=cloud,... --set-secrets DB_PASSWORD=lockus-db-password:latest`. `bash scripts/smoke_cloud.sh` obtiene la URL de cada servicio con `gcloud run services describe`, llama a `/healthz` con `gcloud auth print-identity-token` (solo para esta verificacion) y exige el JSON del servicio. Sintaxis exacta de flags de `gcloud builds submit` / `gcloud run deploy`: UNVERIFIED — verify before install contra `gcloud ... --help`. Si el primer despliegue falla por permisos, falta `roles/run.builder` de la cuenta de servicio de Compute (HUMAN CHECK, §20.1); tarda minutos en propagar.

`tests/infra/test_dockerfile_static.py` lee `Dockerfile` con texto y regex (sin parser) y exige cada propiedad del criterio 1.

Archivos del paso (Files touched):
- `Dockerfile` — nuevo: imagen unica multi-etapa para los 4 servicios; la construye Cloud Build, nunca Docker local
- `tests/infra/**` — nuevo: `test_dockerfile_static.py`

**Done when**
- [ ] WHEN `tests/infra/test_dockerfile_static.py` scans `Dockerfile` THE SYSTEM SHALL find the three stages (node:24-slim with `corepack enable` that builds the panel only when `frontend/src/main.tsx` exists, a python:3.14-slim-trixie build stage with the two `uv sync` calls, and a python:3.14-slim-trixie final stage with `/app/.venv`, `ENV PATH`, a non-root `USER` and `ENTRYPOINT ["lockus","serve","--host","0.0.0.0"]`) and no credential literal.
- [ ] WHEN `bash scripts/deploy.sh` runs THE SYSTEM SHALL build the image with Cloud Build, deploy `lockus-platform-api`, `lockus-integration-ingress`, `lockus-event-worker` and `lockus-messaging-worker` to Cloud Run with the `max_instances` of `infra/connection_budget.json`, and exit 0.
- [ ] WHEN `bash scripts/smoke_cloud.sh` runs THE SYSTEM SHALL call each deployed private service with an identity token, receive 200 from `/healthz` with its own service name, and exit 0.

**Verify**
```bash
uv run pytest tests/infra/test_dockerfile_static.py   # expect: exit 0, 0 failed
bash scripts/deploy.sh   # expect: exit 0
bash scripts/smoke_cloud.sh   # expect: exit 0
uv run ruff check .   # expect: exit 0
uv run ruff format --check .   # expect: exit 0
uv run mypy src   # expect: exit 0
```

**Checkpoint**
```bash
git add -A && git commit -m "step 04: first-deploy"
git tag step-04-first-deploy
git ls-files --error-unmatch Dockerfile   # expect: exit 0 — ya commiteado una linea arriba
# rollback si el paso 05 falla: git reset --hard step-04-first-deploy
```

---

#### Step 5 — Base de datos base: Alembic, presupuesto de conexiones y tablas del nucleo

**Do**
Esquema: las 7 tablas del nucleo de §4 (`tenants`, `users`, `sessions`, `login_attempts`, `audit_log`, `system_settings`, `break_glass_grants`) como modelos SQLAlchemy 2 (`Mapped[...]`) en `db/models/core.py`; la unica fuente del esquema es Alembic (jamas `create_all`). `migrations/env.py` obtiene la URL de `get_settings().DATABASE_URL` (cargador del `.env` dentro de la propia config de la herramienta, §19.6) y, si `config.attributes["url"]` existe (pruebas), usa esa; `include_object` ignora particiones hijas (`relispartition`) y `alembic_version`; `compare_type=True`. `src/lockus/db/models/__init__.py` importa TODOS los modulos del paquete con `pkgutil.iter_modules` (asi el autogenerate ve cualquier modelo nuevo que los pasos 7-16 agreguen dentro de `db/models/`); `tests/db/test_migrations.py` incluye una prueba de descubrimiento: un modulo ficticio colocado en un paquete temporal es importado por la misma funcion `import_submodules`.

La revision se crea con `uv run alembic revision --autogenerate -m "core tables"` (el nombre de archivo lo pone la herramienta; no lo inventes) y en ESA revision recien generada se anaden a mano: `CREATE EXTENSION IF NOT EXISTS btree_gist`; las funciones `forbid_update_delete()` (siempre lanza `restrict_violation`, SQLSTATE 23001, mensaje `<tabla> es append-only`) y `forbid_update_delete_unless_purge()` (igual, salvo que `current_setting('lockus.allow_purge', true) = 'on'`); el trigger `BEFORE UPDATE OR DELETE` de `audit_log` con la primera; los CHECK y los indices parciales/funcionales de §4 si el autogenerate no los emitio. Las revisiones posteriores se crean igual y solo se editan mientras son la mas reciente.

`connection_budget.py` lee `infra/connection_budget.json` (emitido en §19.6) y expone `evaluate(config) -> BudgetReport(total, allowed, per_service)` con `allowed = floor(ratio * max_connections) - reserve`, `total = Σ max_instances × pool_size_max`, y lanza `ConnectionBudgetExceeded` si `total > allowed` o si algun servicio declara `concurrency > 4 × pool_size_max`. `engine.py` construye el engine sincrono (`create_engine` con psycopg3, `pool_size=DB_POOL_SIZE_MAX`, `max_overflow=0`, `pool_timeout=DB_POOL_TIMEOUT_SECONDS`, `pool_pre_ping=True`); si `CLOUDSQL_INSTANCE_CONNECTION_NAME` existe (Cloud Run) la URL se arma con el socket `host=/cloudsql/<nombre>` y `DB_USER`, `DB_PASSWORD`, `DB_NAME`; si no, se usa `DATABASE_URL` (proxy local `127.0.0.1:54329` o servicio de CI). El presupuesto de conexiones (`infra/connection_budget.json`) es el de la instancia unica: tier `db-g1-small` con 50 conexiones, permitido `floor(0.7 × 50) − 10 = 25` y total `Σ max_instances × pool_size_max = 18` (2×3 + 2×3 + 1×3 + 1×3); `deploy.sh` fija `DB_POOL_SIZE_MAX` de cada servicio con su `pool_size_max` del JSON. `/readyz` pasa a usar ese engine y devuelve 503 `migrations_pending` si `alembic_version` no es el head. `migrations/env.py` llama a `logging.config.fileConfig(config.config_file_name, disable_existing_loggers=False)` (secciones de logging en `alembic.ini`).

Archivos del paso (Files touched):
- `src/lockus/db/**` — nuevo: `__init__.py`, `base.py`, `engine.py`, `session.py`, `connection_budget.py`, `models/__init__.py` (descubre los modulos de modelos), `models/core.py`
- `migrations/env.py` — nuevo: entorno Alembic (carga `Settings`, `include_object`) + la revision que emite `uv run alembic revision --autogenerate -m "core tables"` en `migrations/versions/`
- `src/lockus/services/app_factory.py` — editar: `/readyz` usa el pool y comprueba que `alembic_version` coincide con el head
- `tests/db/**` — nuevo: `test_core_schema.py`, `test_append_only.py`, `test_connection_budget.py`, `test_migrations.py`

**Done when**
- [ ] WHEN `uv run alembic upgrade head` runs on an empty database THE SYSTEM SHALL exit 0 and create `tenants`, `users`, `sessions`, `login_attempts`, `audit_log`, `system_settings` and `break_glass_grants`.
- [ ] WHEN `uv run alembic upgrade head` runs a second time THE SYSTEM SHALL exit 0 and `uv run alembic check` SHALL report no schema drift.
- [ ] WHEN an `UPDATE` or `DELETE` is issued on `audit_log` THE SYSTEM SHALL fail with SQLSTATE `23001` and leave the row unchanged.
- [ ] WHEN a `users` row has `role='admin'` with `tenant_id` NULL, or `role='super_admin'` with a `tenant_id`, THE SYSTEM SHALL reject the insert with SQLSTATE `23514`.
- [ ] WHEN a new module is placed inside a package scanned by `import_submodules` THE SYSTEM SHALL import it without editing `db/models/__init__.py`.
- [ ] WHEN `evaluate()` reads the committed `infra/connection_budget.json` THE SYSTEM SHALL report a total not greater than the allowed budget, and WHEN a copy raises a service's `max_instances` until the total exceeds it THE SYSTEM SHALL raise `ConnectionBudgetExceeded`.

**Verify**
```bash
bash scripts/proxy_up.sh   # expect: exit 0
uv run alembic upgrade head   # expect: exit 0 (la segunda ejecucion tambien)
uv run alembic upgrade head   # expect: exit 0 (la segunda ejecucion tambien)
uv run alembic check   # expect: exit 0, sin deriva de esquema
uv run pytest tests/db   # expect: exit 0, 0 failed
uv run pytest tests/test_app_factory.py   # expect: exit 0, 0 failed
uv run ruff check .   # expect: exit 0
uv run ruff format --check .   # expect: exit 0
uv run mypy src   # expect: exit 0
```

**Checkpoint**
```bash
git add -A && git commit -m "step 05: db-core"
git tag step-05-db-core
git ls-files --error-unmatch migrations/env.py   # expect: exit 0 — ya commiteado una linea arriba
# rollback si el paso 06 falla: git reset --hard step-05-db-core
```

---

#### Step 6 — Autenticacion, RBAC y break-glass

**Do**
Contrato completo en §5 (rutas `auth`, `users`, `tenants`, `break-glass`) y §8 (flujos, matriz de roles, sesiones). Reglas que el codigo debe cumplir literalmente:

- Contrasenas con `argon2.PasswordHasher()` (argon2id, parametros por defecto de la libreria), minimo 12 caracteres; `check_needs_rehash` en cada login correcto. Login desconocido: se verifica un hash ficticio para igualar tiempos y se responde el mismo 401 `invalid_credentials`.
- Sesion: token `secrets.token_urlsafe(32)`; en BD solo `sha256` (columna `token_hash`). Cookie `lockus_session` (`HttpOnly`, `Secure` segun `COOKIE_SECURE`, `SameSite=Lax`, `Path=/`) y cookie legible `lockus_csrf` (doble envio: toda mutacion exige header `X-CSRF-Token` igual a la cookie, si no 403 `csrf_failed`). Expira por inactividad (`SESSION_IDLE_MINUTES`) y por tope absoluto (`SESSION_ABSOLUTE_HOURS`); logout y revocacion administrativa ponen `revoked_at`.
- Throttling con `login_attempts`: tras `LOGIN_MAX_FAILURES` fallos del mismo email en `LOGIN_WINDOW_SECONDS` (o 20 fallos de la misma IP en la misma ventana) el siguiente intento responde 429 `too_many_attempts` con `Retry-After`, aun con contrasena correcta.
- Descubrimiento de rutas: `src/lockus/api/router.py` incluye el `router` de cada modulo `lockus.api.v1.*` con `pkgutil.iter_modules`; los pasos 7-15 solo agregan modulos en `api/v1/` (una prueba en `tests/auth/` coloca un modulo ficticio en un paquete temporal y comprueba que `include_discovered` lo monta).
- RBAC server-side por dependencia: `require_role(...)`; un rol insuficiente responde 403 `forbidden` y escribe `audit_log` con `action='authz.denied'`. Contexto de tenant: usuarios de tenant usan el suyo (se ignora `X-Tenant-Id`); un `super_admin` sin `break_glass_grants` activo para el tenant del header `X-Tenant-Id` recibe 403 `break_glass_required`; con grant vigente (motivo de al menos 10 caracteres, caducidad maxima 60 minutos) pasa y cada peticion queda en `audit_log`. Los admins del tenant ven los grants (`GET /api/v1/break-glass`).
- Prueba `tests/auth/test_bootstrap_super_admin.py`: ejecuta `bootstrap-super-admin` DOS veces con las variables `BOOTSTRAP_SUPER_ADMIN_*` de prueba, exige que ambas salgan 0, que exista un solo super_admin y que la contrasena no aparezca en stdout ni stderr.
- `lockus bootstrap-super-admin` lee `BOOTSTRAP_SUPER_ADMIN_EMAIL`/`BOOTSTRAP_SUPER_ADMIN_PASSWORD`, crea el super_admin si no existe (segunda ejecucion sale 0 sin cambios) y nunca imprime la contrasena.

Pruebas: `tests/auth/conftest.py` monta la app de `platform_api` sobre `lockus_test` (`clean_db`) con un router de sonda de prueba que usa `tenant_context`; `tests/support/factories.py` crea tenants/usuarios; `tests/support/client.py` crea el cliente `httpx2` con base `https://test` y maneja cookies + CSRF.

Archivos del paso (Files touched):
- `src/lockus/security/**` — nuevo: `passwords.py` (argon2id), `sessions.py`, `csrf.py`, `throttle.py`, `rbac.py`
- `src/lockus/domain/{__init__.py,accounts/**}` — nuevo: paquete `domain` y servicios de usuarios, tenants y break-glass (sin imports de FastAPI)
- `src/lockus/api/**` — nuevo: `deps.py`, `router.py`, `v1/auth.py`, `v1/users.py`, `v1/tenants.py` (incluye `GET /tenants/current` y `PATCH /tenants/current/test-mode`), `v1/break_glass.py`; montaje en `platform_api`
- `src/lockus/commands/bootstrap_super_admin.py` — nuevo: `lockus bootstrap-super-admin` (idempotente)
- `tests/{auth,support}/**` — nuevo: `tests/auth/` (`test_login_sessions.py`, `test_csrf_throttle.py`, `test_rbac_breakglass.py`, `test_router_discovery.py`, `conftest.py`) y helpers `tests/support/factories.py` y `tests/support/client.py` (`tests/support/__init__.py` ya existe: lo emite §19.6, no este paso), `tests/auth/test_bootstrap_super_admin.py` (importados como `from tests.support.factories import ...`)

**Done when**
- [ ] WHEN `POST /api/v1/auth/login` receives valid credentials THE SYSTEM SHALL return 200, set `lockus_session` with `HttpOnly`, `Secure` and `SameSite=Lax` plus a readable `lockus_csrf` cookie, and persist only the sha256 hash of the session token.
- [ ] WHEN an authenticated mutation omits or mismatches the `X-CSRF-Token` header THE SYSTEM SHALL return 403 with `code` `csrf_failed` and change nothing.
- [ ] WHEN `LOGIN_MAX_FAILURES` failed logins for one email occur within `LOGIN_WINDOW_SECONDS` THE SYSTEM SHALL answer the next attempt with 429, a `Retry-After` header and `code` `too_many_attempts` even if the password is correct.
- [ ] WHEN a `viewer` calls `POST /api/v1/users` THE SYSTEM SHALL return 403 `forbidden` and write an `audit_log` row with `action='authz.denied'`.
- [ ] WHEN a `super_admin` requests a tenant resource without an active break-glass grant THE SYSTEM SHALL return 403 `break_glass_required`, and WHEN a grant exists (reason of at least 10 characters, at most 60 minutes) THE SYSTEM SHALL allow it and write an `audit_log` row per request until `expires_at`.
- [ ] WHEN a session is logged out or revoked THE SYSTEM SHALL answer `GET /api/v1/auth/me` with that token as 401.

**Verify**
```bash
bash scripts/proxy_up.sh   # expect: exit 0
uv run alembic upgrade head   # expect: exit 0 (la segunda ejecucion tambien)
uv run pytest tests/auth   # expect: exit 0, 0 failed
uv run lockus --help | grep -q bootstrap-super-admin   # expect: exit 0
uv run pytest   # expect: exit 0, 0 failed
uv run ruff check .   # expect: exit 0
uv run ruff format --check .   # expect: exit 0
uv run mypy src   # expect: exit 0
```

**Checkpoint**
```bash
git add -A && git commit -m "step 06: auth-rbac"
git tag step-06-auth-rbac
git ls-files --error-unmatch src/lockus/security/passwords.py   # expect: exit 0 — ya commiteado una linea arriba
# rollback si el paso 07 falla: git reset --hard step-06-auth-rbac
```

---

#### Step 7 — Dominio de clientes, contactos, consentimiento, unidades y accesos

**Do**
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

Archivos del paso (Files touched):
- `src/lockus/db/**` — editar: `models/customers.py`, `models/wialon.py` (tablas del paso) + la revision que emite `uv run alembic revision --autogenerate -m "clients and units"` en `migrations/versions/` (con EXCLUDE gist y trigger append-only de consentimientos)
- `src/lockus/domain/clients/**` — nuevo: servicios de customers, contacts, consents, units, assignments, access grants (sin FastAPI)
- `src/lockus/api/v1/**` — nuevo: `customers.py`, `contacts.py`, `consents.py`, `units.py`, `access_grants.py`
- `tests/clients/**` — nuevo: `test_customers_api.py`, `test_contacts_consent.py`, `test_units_assignments.py`, `test_tenant_isolation.py`, `test_schema_clients.py`

**Done when**
- [ ] WHEN an admin of tenant B requests any customer, contact, unit, assignment or grant id that belongs to tenant A THE SYSTEM SHALL return 404 on every route of this step.
- [ ] WHEN a contact is created with a phone that does not match `^\+[1-9][0-9]{7,14}$` THE SYSTEM SHALL return 422 `validation_error`, and WHEN the same phone is created twice in one tenant THE SYSTEM SHALL return 409 `conflict`.
- [ ] WHEN an `opt_in` and later an `opt_out` consent are recorded for a contact THE SYSTEM SHALL report the `opt_out` as current while keeping both rows, and an `UPDATE` or `DELETE` on `consent_records` SHALL fail with SQLSTATE `23001`.
- [ ] WHEN a second assignment overlaps in time with an existing assignment of the same unit THE SYSTEM SHALL return 409 `conflict` (EXCLUDE violation 23P01) and keep one open assignment.
- [ ] WHEN a `customer_contacts` row joins a customer and a contact of different tenants THE SYSTEM SHALL reject it at the database with SQLSTATE `23503`.
- [ ] WHEN an access grant is requested for a contact not linked to the customer that currently owns the unit THE SYSTEM SHALL return 422 `unit_not_owned_by_customer` and create no row.

**Verify**
```bash
bash scripts/proxy_up.sh   # expect: exit 0
uv run alembic upgrade head   # expect: exit 0 (la segunda ejecucion tambien)
uv run alembic check   # expect: exit 0, sin deriva de esquema
uv run pytest tests/clients   # expect: exit 0, 0 failed
uv run pytest   # expect: exit 0, 0 failed
uv run ruff check .   # expect: exit 0
uv run ruff format --check .   # expect: exit 0
uv run mypy src   # expect: exit 0
```

**Checkpoint**
```bash
git add -A && git commit -m "step 07: clients-domain"
git tag step-07-clients-domain
git ls-files --error-unmatch src/lockus/domain/clients   # expect: exit 0 — ya commiteado una linea arriba
# rollback si el paso 08 falla: git reset --hard step-07-clients-domain
```

---

#### Step 8 — Inbox/outbox en Postgres, entrypoints, adaptador Pub/Sub y barridos

**Do**
Tablas `inbox_events` y `outbox_events` (§4). La cola ES Postgres; Pub/Sub solo despierta a los workers.

- `claim_batch(session, table, limit, lease_seconds)` hace un `UPDATE ... WHERE id IN (SELECT id ... WHERE (status='pending' AND available_at <= now()) OR (status='processing' AND locked_until < now()) ORDER BY available_at FOR UPDATE SKIP LOCKED LIMIT :n) RETURNING *` que pone `status='processing'`, `locked_until = now() + lease`, `attempts = attempts + 1`.
- `enqueue(...)` inserta con `ON CONFLICT (tenant_id, dedupe_key) DO NOTHING` y devuelve el id existente si ya estaba (idempotente).
- `next_delay(attempt)` = `random.uniform(0, min(OUTBOX_BACKOFF_CAP_SECONDS, OUTBOX_BACKOFF_BASE_SECONDS * 2**attempt))` (full jitter), con `random.Random` inyectable para pruebas. `fail(row, error)` reprograma `available_at = now() + next_delay`, o marca `dead` y publica a `PUBSUB_TOPIC_DLQ` al llegar a `OUTBOX_MAX_ATTEMPTS`.
- `Publisher` protocolo con `publish(topic, data: bytes, attributes: dict[str, str]) -> str`; `FakePublisher` guarda mensajes en memoria (tests/local); `GcpPublisher` usa `google-cloud-pubsub` y solo se instancia con `PUBSUB_MODE=gcp`.
- `require_internal_caller`: `INTERNAL_AUTH_MODE=shared_secret` compara `X-Internal-Token` con `INTERNAL_DEV_TOKEN` en tiempo constante; `oidc` descarga (con `httpx2`, en cache) los certificados publicos de Google (`https://www.googleapis.com/oauth2/v1/certs`, URL "verify before install") y verifica el ID token con `google.auth.jwt.decode` (RS256, requiere `cryptography`) contra `INTERNAL_OIDC_AUDIENCE` y `INTERNAL_OIDC_SERVICE_ACCOUNT`. Sin credencial valida: 401 `unauthorized`.
- Registro de barridos: `queue/sweeps.py` expone `SWEEPS: dict[str, Callable]` y el decorador `@sweep("nombre")`; `load_all()` importa con `pkgutil.walk_packages` todo modulo `lockus.*.sweeps` (`queue/sweeps.py`, `db/sweeps.py`, `finops/sweeps.py`, `messaging/sweeps.py`, `ops/sweeps.py`), asi que los pasos posteriores registran sus barridos solo agregando un modulo `sweeps.py` dentro de su propio paquete.
- Rutas internas de event-worker y messaging-worker: `POST /internal/pubsub/push` (cuerpo de push de Pub/Sub; responde 204 y drena un lote) y `POST /internal/sweeps/{name}` con `name` ∈ {`requeue-stale-inbox` (event-worker), `requeue-stale-outbox` (messaging-worker)} registrados en `queue/sweeps.py` (los demas barridos se registran en pasos posteriores) que responde `{"requeued": n}`.
- Los pasos 10 y 11 registran los handlers reales; aqui el registro `HANDLERS` queda vacio y un mensaje sin handler se marca `ignored`.

Archivos del paso (Files touched):
- `src/lockus/queue/**` — nuevo: `claim.py` (SKIP LOCKED), `inbox.py`, `outbox.py`, `backoff.py`, `sweeps.py`, `pubsub/` (protocolo `Publisher`, `FakePublisher`, `GcpPublisher`), `internal_auth.py`
- `src/lockus/services/**` — editar: rutas internas de los workers (`/internal/pubsub/push`, `/internal/sweeps/{name}`) con `require_internal_caller`
- `src/lockus/db/**` — editar: `models/queue.py` (`inbox_events`, `outbox_events`) + la revision que emite `uv run alembic revision --autogenerate -m "inbox outbox"` en `migrations/versions/`
- `tests/queue/**` — nuevo: `test_claim_skip_locked.py`, `test_dedupe_backoff.py`, `test_internal_endpoints.py`, `test_schema_queue.py`

**Done when**
- [ ] WHEN two concurrent claimers on separate connections claim from 20 pending `inbox_events` rows THE SYSTEM SHALL give them disjoint sets whose union is all 20 rows.
- [ ] WHEN the same `(tenant_id, dedupe_key)` is enqueued twice THE SYSTEM SHALL keep exactly one row and return the same id both times.
- [ ] WHEN a row's `locked_until` is in the past THE SYSTEM SHALL let another claimer take it with `attempts` incremented, and WHEN `attempts` reaches `OUTBOX_MAX_ATTEMPTS` THE SYSTEM SHALL mark it `dead` and publish one message to the DLQ topic of the `FakePublisher`.
- [ ] WHEN `next_delay` runs with a seeded `random.Random` for attempts 0 to 12 THE SYSTEM SHALL return values between 0 and `OUTBOX_BACKOFF_CAP_SECONDS` or `OUTBOX_BACKOFF_BASE_SECONDS` times two to the power of `attempt`, whichever is smaller, inclusive.
- [ ] WHEN a `sweeps.py` module with a `@sweep` function is added to a scanned package THE SYSTEM SHALL list it in `SWEEPS` after `load_all()` with no edit to `queue/sweeps.py`.
- [ ] WHEN `POST /internal/sweeps/requeue-stale-inbox` is called without credentials THE SYSTEM SHALL return 401, and with a valid `X-Internal-Token` THE SYSTEM SHALL return 200 with JSON containing the integer `requeued`.

**Verify**
```bash
bash scripts/proxy_up.sh   # expect: exit 0
uv run alembic upgrade head   # expect: exit 0 (la segunda ejecucion tambien)
uv run alembic check   # expect: exit 0, sin deriva de esquema
uv run pytest tests/queue   # expect: exit 0, 0 failed
uv run pytest   # expect: exit 0, 0 failed
uv run ruff check .   # expect: exit 0
uv run ruff format --check .   # expect: exit 0
uv run mypy src   # expect: exit 0
```

**Checkpoint**
```bash
git add -A && git commit -m "step 08: queue-pubsub"
git tag step-08-queue-pubsub
git ls-files --error-unmatch src/lockus/queue/claim.py   # expect: exit 0 — ya commiteado una linea arriba
# rollback si el paso 09 falla: git reset --hard step-08-queue-pubsub
```

---

#### Step 9 — Adaptador Wialon de solo lectura, descubrimiento, captura y replay

**Do**
**Solo lectura (Non-Goal: escribir en Wialon).** `HttpWialonClient` usa `httpx2.Client` con un `transport` inyectable y solo permite estos servicios, definidos en la constante `ALLOWED_SERVICES = {"token/login", "core/search_items", "core/search_item", "core/logout"}`; cualquier otro `svc` lanza `ReadOnlyViolation` antes de hacer la peticion. Peticion: `POST {WIALON_BASE_URL}/wialon/ajax.html` con campos de formulario `svc`, `params` (JSON) y `sid` (ruta habitual de la API, NO verificada). Formato (documentacion de Wialon, leida en la investigacion): `svc=token/login&params={"token":"<token>"}` devuelve `eid`, `host`, `au`; la sesion muere a los 5 minutos sin peticiones (re-login si pasaron mas de 270 s); limites: 10 peticiones simultaneas por sesion (semaforo de 10). **No verificado**: el path/host exacto de la API y los parametros de `avl_evts`; `WIALON_BASE_URL` es configuracion y el spike (HUMAN CHECK, §20.1) los confirma con una cuenta real. Las lecturas idempotentes (login, busquedas) usan reintentos cortos con `tenacity` (3 intentos, `wait_random_exponential`). El token se resuelve con `resolve_secret(integration.secret_ref)` (la referencia es el NOMBRE de una variable de entorno, p. ej. `WIALON_TOKEN_MAIN`; jamas se guarda el token en BD) y nunca aparece en logs ni en `wialon_raw_payloads` (`redact.py` sustituye `token`, `eid`, `sid`, `at` por `[REDACTED]` de forma recursiva).

`discovery.py`: con `core/search_items` para `avl_resource` y `avl_unit` (paginado hasta agotar) hace upsert idempotente por `(integration_id, external_id)` en `wialon_resources`, `units` y `wialon_accounts` (estado `observed`; un admin puede pasarlas a `confirmed`/`ignored`; la jerarquia real de cuentas NO esta confirmada). `sync.py` expone `sync_units(integration_id)` y marca `last_synced_at`. `replay.py`: `replay_raw_payloads(session, integration_id, payload_ids, test_run)` reinyecta cada payload crudo guardado en `inbox_events` (`source='replay'`, `dedupe_key = "replay:" + test_run.id + ":" + payload_id`) para que el pipeline del paso 10 lo procese; registra un `test_runs` con `status`, `started_at`, `finished_at`, `summary` jsonb.

API (§5): `api/v1/wialon_integrations.py` (sin SQL; consultas en `domain/wialon_integrations.py`) expone `GET/POST/PATCH /wialon-integrations` (valida `secret_ref` y `webhook_secret_ref` con `^[A-Z][A-Z0-9_]{2,63}$`, `base_url` https), `POST /wialon-integrations/{id}/discovery` (ejecuta `discovery` + `sync_units`) y `PATCH /wialon-accounts/{id}` (`observed`→`confirmed`/`ignored`, vincular customer); solo rol `A`; el token nunca aparece en una respuesta.

`lockus wialon-spike --integration <id> [--fake]` ejecuta login + discovery y guarda cada respuesta en `wialon_raw_payloads` (sha256, tamaño, `payload` jsonb ya redactado, `kind` ∈ {`discovery`,`push`,`event`}). Con `--fake` usa `FakeWialonClient`, que sirve los datos sinteticos de `src/lockus/integrations/wialon/fake_data.json` (los usa tambien `seed-dev`; el codigo de produccion nunca lee `tests/`). `fake_data.json` y las fixtures de `tests/wialon/fixtures/` son SINTETICAS (llevan `"_synthetic": true`): su estructura es una suposicion razonable, no una captura; reemplazarlas por capturas reales es parte del HUMAN CHECK de Wialon (R1).

Archivos del paso (Files touched):
- `src/lockus/integrations/{__init__.py,wialon/**}` — nuevo: paquete `integrations` y `wialon/` con `client.py` (protocolo `WialonClient`, `HttpWialonClient`, `ReadOnlyViolation`), `fake.py`, `discovery.py`, `sync.py`, `redact.py`, `replay.py`
- `src/lockus/commands/wialon_spike.py` — nuevo: `lockus wialon-spike`
- `src/lockus/db/**` — editar: `models/capture.py` (`wialon_raw_payloads`, `test_numbers`, `test_runs`) + la revision que emite `uv run alembic revision --autogenerate -m "raw payloads and test mode"`
- `src/lockus/{api/v1/wialon_integrations.py,domain/wialon_integrations.py}` — nuevo: rutas `wialon-integrations` y `wialon-accounts` de §5 (CRUD, `POST .../discovery`) y las consultas CRUD en `domain/wialon_integrations.py` (el router no contiene SQL)
- `tests/wialon/**` — nuevo: `test_discovery_sync.py`, `test_http_client.py`, `test_replay_spike.py` y fixtures sinteticas en `tests/wialon/fixtures/`

**Done when**
- [ ] WHEN discovery runs against `FakeWialonClient` serving the fixture THE SYSTEM SHALL upsert `wialon_resources`, `units` and `wialon_accounts` with `status='observed'`, and a second run SHALL leave the row counts unchanged.
- [ ] WHEN `HttpWialonClient` runs against an injected fake transport returning the login fixture THE SYSTEM SHALL send `svc=token/login` with a `params` JSON field, read `eid` and `host`, and the captured log output SHALL NOT contain the token value.
- [ ] WHEN a search returns more items than one page THE SYSTEM SHALL request further pages until exhausted, and WHEN more than 270 seconds pass without a request THE SYSTEM SHALL log in again before the next call.
- [ ] WHEN any service outside `ALLOWED_SERVICES` is requested THE SYSTEM SHALL raise `ReadOnlyViolation` and perform no HTTP request.
- [ ] WHEN `lockus wialon-spike --fake` stores a response THE SYSTEM SHALL write a `wialon_raw_payloads` row with its sha256 and size and with every `token`, `eid`, `sid` and `at` value replaced by `[REDACTED]`.
- [ ] WHEN `replay_raw_payloads` runs for two stored payloads THE SYSTEM SHALL create two `inbox_events` rows with `source='replay'` and one `test_runs` row, and running it again with the same test run SHALL create no further inbox rows.

**Verify**
```bash
bash scripts/proxy_up.sh   # expect: exit 0
uv run alembic upgrade head   # expect: exit 0 (la segunda ejecucion tambien)
uv run alembic check   # expect: exit 0, sin deriva de esquema
uv run pytest tests/wialon   # expect: exit 0, 0 failed
uv run lockus wialon-spike --help | grep -q -- --fake   # expect: exit 0
uv run pytest   # expect: exit 0, 0 failed
uv run ruff check .   # expect: exit 0
uv run ruff format --check .   # expect: exit 0
uv run mypy src   # expect: exit 0
```

**Checkpoint**
```bash
git add -A && git commit -m "step 09: wialon-adapter"
git tag step-09-wialon-adapter
git ls-files --error-unmatch src/lockus/integrations/wialon/client.py   # expect: exit 0 — ya commiteado una linea arriba
# rollback si el paso 10 falla: git reset --hard step-09-wialon-adapter
```

---

#### Step 10 — Ingreso de eventos, gps_events, motor de reglas y outbox

**Do**
`tzdata` (zoneinfo no trae base de zonas horarias en Windows) ya viene declarado SIN version en `pyproject.toml` (§19.6; version SIN verificar → "verify before install", queda fijada en `uv.lock` por Bootstrap): este paso no toca manifiestos. El barrido `ensure-partitions` se registra en `src/lockus/db/sweeps.py` (dentro de `db/**`). Tablas de §4: `gps_events` y `outbound_messages` particionadas por mes (RANGE sobre `occurred_at` / `created_at`), `notification_rules`, `rule_recipients`, `message_templates` (la API llega en el paso 11). La revision de este paso se crea con `uv run alembic revision -m "events and rules"` (vacia) y se escribe a mano porque Alembic no autogenera particiones: tablas padre `PARTITION BY RANGE` + `ensure_partitions(session, months_ahead, tables)` y la constante `PARTITIONED_TABLES = ("gps_events", "outbound_messages")` en `db/partitions.py` (crea `<tabla>_YYYY_MM` con `CREATE TABLE IF NOT EXISTS ... PARTITION OF ... FOR VALUES FROM (...) TO (...)`, idempotente) invocada por la propia migracion para el mes actual −1 y +3. Una insercion fuera de las particiones existentes FALLA a proposito (visible, a DLQ). `/readyz` (edicion de `services/app_factory.py`) devuelve ademas 503 `partition_missing` si falta la particion del mes siguiente de alguna tabla de `PARTITIONED_TABLES` que ya existe; se prueba en `tests/events/test_readyz_partitions.py`. `lockus ensure-partitions --months-ahead 3` la ejecuta (segunda ejecucion sale 0).

Ingreso: `POST /webhooks/wialon/{integration_id}?k=<clave>` compara `k` en tiempo constante con la clave resuelta de `integration.webhook_secret_ref` (Wialon no documenta firma; decision: clave compartida en la URL, el spike la confirma). Clave incorrecta → 401 sin escribir nada. Correcta → guarda el cuerpo crudo (≤ 1 MB) en `wialon_raw_payloads` e inserta UNA fila en `inbox_events` (`source='wialon'`, `dedupe_key = sha256(integration_id || cuerpo canonico)`), publica a `PUBSUB_TOPIC_INBOUND` y responde 200 `{"ok":true}`. Si la BD falla: intenta publicar el cuerpo crudo a `PUBSUB_TOPIC_INBOUND_RAW` y responde 200 si eso funciona; si tambien falla, 503 (para que el emisor reintente).

`ingest.py`: `parse_wialon_push(integration, method, query, body, content_type) -> CanonicalEvent` aplica `integration.field_mapping` (jsonb: clave canonica → clave de origen; por defecto identidad) sobre GET (query), POST JSON o POST `application/x-www-form-urlencoded`; este ultimo se parsea con `urllib.parse.parse_qs` sobre el cuerpo crudo (sin `python-multipart`). Claves canonicas: `unit_id` | `unit_name`, `event_type`, `occurred_at` (ISO-8601 o epoch en segundos), `lat`, `lon`, `speed_kmh`, `address`, `event_id` (opcional). Unidad desconocida → el inbox se marca `ignored` con `last_error='unknown_unit'`.

`engine.py` (por cada `gps_event` nuevo, en una sola transaccion): unidad → customer vigente en `occurred_at` (`unit_customer_assignments`) → reglas activas del customer con `event_type` igual y (`unit_ids` NULL o contiene la unidad) → por cada destinatario activo vinculado al customer: (1) **consentimiento vigente = opt_in**, si no, no se encola nada (se cuenta en el log `rule.skipped_no_consent`); (2) cooldown: si existe un outbound de la misma (regla, contacto, unidad) en los ultimos `cooldown_seconds`, se omite; (3) `dedupe_key = sha256(f"{rule_id}:{contact_id}:{gps_event_id}")`; se inserta `outbox_events` (kind `send_message`) con `ON CONFLICT DO NOTHING` y, solo si se inserto, la fila `outbound_messages`; (4) **politica stale**: si `now() - occurred_at > stale_after_seconds` (default `STALE_ALERT_SECONDS_DEFAULT` = 1800, configurable por regla) la fila `outbound_messages` queda `expired` con `failure_code='stale'` y el outbox se inserta ya en `done` (sin envio). Tras encolar filas de outbox, el event-worker publica un mensaje a `PUBSUB_TOPIC_OUTBOUND` (con `FakePublisher` en pruebas); en `cloud` esa suscripcion push despierta al `messaging_worker` (`/internal/pubsub/push`, paso 8).

`render.py` rellena los parametros de la plantilla con las fuentes fijas `unit.name`, `event.type`, `event.occurred_at` (formato `dd/MM/yyyy HH:mm` en `America/Mexico_City`), `event.address`, `event.speed_kmh`, `customer.name`.

Archivos del paso (Files touched):
- `src/lockus/rules/**` — nuevo: `ingest.py` (parser Wialon → `CanonicalEvent`), `engine.py`, `stale.py`, `render.py`
- `src/lockus/services/**` — editar: `POST /webhooks/wialon/{integration_id}` en `ingress`; handler de `inbox_events` en `event_worker`; `services/app_factory.py` (`/readyz` devuelve `partition_missing`)
- `src/lockus/db/**` — editar: `sweeps.py` (barrido `ensure-partitions`), `models/events.py` (`gps_events`, `notification_rules`, `rule_recipients`, `message_templates`, `outbound_messages`), `partitions.py` + la revision vacia que emite `uv run alembic revision -m "events and rules"` en `migrations/versions/`, escrita a mano (particiones)
- `src/lockus/commands/ensure_partitions.py` — nuevo: `lockus ensure-partitions --months-ahead N`
- `tests/events/**` — nuevo: `test_ingress_wialon.py`, `test_event_worker.py`, `test_rules_engine.py`, `test_stale_dedupe.py`, `test_readyz_partitions.py`, fixtures en `tests/events/fixtures/`

**Done when**
- [ ] WHEN `POST /webhooks/wialon/{integration_id}` receives a wrong `k` THE SYSTEM SHALL return 401 and write no `inbox_events` and no `wialon_raw_payloads` row, and WHEN `k` is correct THE SYSTEM SHALL return 200 and keep exactly one `inbox_events` row even if the same payload is posted three times.
- [ ] WHEN the partition of the next month is missing for `gps_events` or `outbound_messages` THE SYSTEM SHALL answer `GET /readyz` with 503 and `code` `partition_missing`, and WHEN `ensure-partitions` has run it SHALL answer 200.
- [ ] WHEN the event worker drains the inbox with the push fixture THE SYSTEM SHALL insert one `gps_events` row with canonical `unit_id`, `event_type`, `occurred_at`, `lat` and `lon`, and mark the inbox row `processed`.
- [ ] WHEN a matching rule has a recipient whose current consent is `opt_in` THE SYSTEM SHALL create one `outbound_messages` row with status `queued` and one `outbox_events` row and publish one message to `PUBSUB_TOPIC_OUTBOUND` of the fake publisher, and WHEN the current consent is `opt_out` or absent THE SYSTEM SHALL create neither.
- [ ] WHEN the gps event is older than the rule's `stale_after_seconds` THE SYSTEM SHALL create the `outbound_messages` row with status `expired` and `failure_code='stale'` and no pending `outbox_events` row.
- [ ] WHEN the worker processes the same `gps_event` twice THE SYSTEM SHALL create exactly one `outbound_messages` row per `(rule, contact, gps_event)`, and WHEN `bash scripts/deploy.sh` and `bash scripts/smoke_cloud.sh` run THE SYSTEM SHALL exit 0 with the four deployed services answering `/healthz`.

**Verify**
```bash
bash scripts/proxy_up.sh   # expect: exit 0
uv run alembic upgrade head   # expect: exit 0 (la segunda ejecucion tambien)
uv run alembic check   # expect: exit 0, sin deriva de esquema
uv run lockus ensure-partitions --months-ahead 3   # expect: exit 0
uv run lockus ensure-partitions --months-ahead 3   # expect: exit 0
uv run pytest tests/events   # expect: exit 0, 0 failed
uv run pytest   # expect: exit 0, 0 failed
bash scripts/deploy.sh   # expect: exit 0
bash scripts/smoke_cloud.sh   # expect: exit 0
uv run ruff check .   # expect: exit 0
uv run ruff format --check .   # expect: exit 0
uv run mypy src   # expect: exit 0
```

**Checkpoint**
```bash
git add -A && git commit -m "step 10: events-rules"
git tag step-10-events-rules
git ls-files --error-unmatch src/lockus/rules/engine.py   # expect: exit 0 — ya commiteado una linea arriba
# rollback si el paso 11 falla: git reset --hard step-10-events-rules
```

---

#### Step 11 — Worker de mensajeria y WhatsApp (fake y Meta), plantillas, ventana 24 h, reintentos

**Do**
Proveedor detras de un protocolo: `WhatsAppProvider.send_template(to, template_name, language, params) -> SendResult(wamid)` y `send_text(to, body)`; errores tipados `TransientError` (reintentable), `PermanentError`, `WindowClosed`. `FakeWhatsAppProvider` registra los envios en memoria y devuelve `wamid.FAKE.<uuid>`; `MetaCloudProvider` usa `httpx2.Client` con transporte inyectable hacia `https://graph.facebook.com/{META_GRAPH_VERSION}/{META_PHONE_NUMBER_ID}/messages` con `Authorization: Bearer <META_ACCESS_TOKEN>` y el cuerpo estandar de la Cloud API (`messaging_product: "whatsapp"`, `to`, `type: "template"` | `"text"`); la forma exacta de la peticion esta escrita de la documentacion general de la Cloud API y se confirma en el HUMAN CHECK de Meta (§20.1). Las pruebas solo usan transporte falso.

Webhook de Meta (`ingress`): `GET /webhooks/meta` valida `hub.mode=subscribe` y `hub.verify_token` contra `META_WEBHOOK_VERIFY_TOKEN` y devuelve `hub.challenge` en texto plano (403 si no coincide). `POST /webhooks/meta` calcula HMAC-SHA256 hexadecimal del CUERPO CRUDO con `META_APP_SECRET` y lo compara en tiempo constante con `X-Hub-Signature-256` (`sha256=<hex>`); firma ausente o incorrecta → 401 sin escribir nada. Valida → inserta en `inbox_events` (`source='meta'`, una fila por `messages[].id`/`statuses[].id`+estado como `dedupe_key`; el tenant se resuelve por `entry[].changes[].value.metadata.phone_number_id` contra `tenants.meta_phone_number_id`) y responde 200 en cuanto persiste (Meta reintenta hasta 7 dias: la deduplicacion es obligatoria).

`messaging_worker`: reclama `outbox_events` (kind `send_message`) con `claim_batch`; orden fijo de decisiones: kill switch (antes de reclamar la fila) → consentimiento → ventana/plantilla → presupuesto → modo prueba → proveedor (el paso 12 agrega kill switch y presupuesto); por cada fila reclamada recarga el outbound y: (1) revalida el consentimiento vigente (opt_out → `failed`, `failure_code='consent_revoked'`, sin llamada al proveedor); (2) si el outbound es texto libre exige ventana abierta (`conversations.window_expires_at > now()`), si no → `failed` con `failure_code='window_closed'` sin reintento; las alertas usan SIEMPRE plantillas aprobadas (`message_templates.status='approved'`); (3) pone `status='sending'` y `sending_started_at`; (4) elige el proveedor con `resolve_provider(tenant, recipient)` (modo prueba, abajo) y envia; (5) `sent` + `wamid` + `sent_at`; `TransientError` → reprograma con `next_delay` (paso 8) y vuelve a `queued`; `PermanentError` → `failed` sin reintento; al agotar `OUTBOX_MAX_ATTEMPTS` → outbox `dead`, outbound `failed` y publicacion al DLQ. Barrido `requeue-stale-sending` (registrado en `src/lockus/messaging/sweeps.py`): outbound en `sending` mas de `SENDING_TIMEOUT_SECONDS` sin `wamid` vuelve a `queued` (riesgo documentado de duplicado si Meta recibio el envio; ver §20.2).

Estados (maquina en `statuses.py`, orden rango): `queued(0) < sending(1) < sent(2) < delivered(3) < read(4)`; `failed`, `expired` y `blocked_by_budget` son terminales alternativos. Un estado de entrega con rango menor al actual (p. ej. `delivered` despues de `read`) NO retrocede. Estados de Meta (`sent`/`delivered`/`read`/`failed` con `errors`) llegan por `statuses[]` y se aplican por `wamid`.

Modo prueba: `tenants.test_mode=true` → destinatarios que NO estan en `test_numbers` (activos) se envian con `FakeWhatsAppProvider` (wamid `wamid.FAKE.*`), los que si estan usan el proveedor configurado.

API (§5; los routers no contienen SQL: las consultas de reglas, plantillas, mensajes, conversaciones y numeros de prueba viven en `messaging/crud.py`): numeros de prueba (`/test-numbers`, permiso `can_use_test_mode` o super_admin), reglas (`/rules` CRUD; una regla solo puede apuntar a una plantilla `approved`, si no 422 `template_not_approved`; destinatarios de `rule_recipients` deben estar vinculados al customer de la regla), plantillas (`/templates` CRUD + `POST /templates/{id}/status` solo super_admin o admin del tenant para marcar `approved`/`rejected` tras la aprobacion de Meta), mensajes (`GET /messages`, cursor, enmascarado por rol) y conversaciones (`GET /conversations`, `GET /conversations/{id}/messages`). Para el rol `viewer` el log de mensajes omite `body_rendered` y enmascara el telefono (§8).

Archivos del paso (Files touched):
- `src/lockus/messaging/**` — nuevo: `provider.py` (protocolo `WhatsAppProvider`), `fake.py`, `meta.py`, `signature.py`, `worker.py`, `inbound.py`, `statuses.py`, `window.py`, `testmode.py`, `crud.py` (consultas de reglas, plantillas, mensajes, conversaciones y numeros de prueba), `sweeps.py`
- `src/lockus/services/**` — editar: `GET/POST /webhooks/meta` en `ingress`; handlers de `outbox_events` en `messaging_worker`
- `src/lockus/api/v1/**` — nuevo: `rules.py`, `templates.py`, `messages.py`, `conversations.py`, `test_numbers.py`
- `{src/lockus/db/models/events.py,src/lockus/db/models/messaging.py,migrations/versions/**}` — editar: `models/messaging.py` (`conversations`, `inbound_messages`) y `models/events.py` (FK `outbound_messages.conversation_id`) + la revision que emite `uv run alembic revision --autogenerate -m "conversations and inbound"` en `migrations/versions/`
- `tests/messaging/**` — nuevo: `test_meta_webhook.py`, `test_worker_send.py`, `test_status_machine.py`, `test_test_mode.py`, `test_api_rules_templates.py`

**Done when**
- [ ] WHEN `GET /webhooks/meta` carries `hub.mode=subscribe` and the configured `hub.verify_token` THE SYSTEM SHALL return 200 with the `hub.challenge` value as the body, and with a wrong token it SHALL return 403.
- [ ] WHEN `POST /webhooks/meta` has a missing or wrong `X-Hub-Signature-256` THE SYSTEM SHALL return 401 and write nothing, and WHEN the HMAC-SHA256 of the raw body with `META_APP_SECRET` matches THE SYSTEM SHALL return 200 and keep one `inbox_events` row per message id even if the same payload is posted twice.
- [ ] WHEN the messaging worker sends a queued outbound with the fake provider THE SYSTEM SHALL set `sent` with a `wamid` beginning `wamid.FAKE.`, and status updates SHALL move it to `delivered` and `read` without ever moving it backwards when `delivered` arrives after `read`.
- [ ] WHEN a free-form text is due with the 24-hour window closed, or the recipient's consent is `opt_out` at send time, THE SYSTEM SHALL mark the outbound `failed` with `failure_code` `window_closed` or `consent_revoked` and make no provider call, WHEN the provider raises a transient error twice then succeeds THE SYSTEM SHALL finish `sent` with `attempts` 3, and WHEN attempts reach `OUTBOX_MAX_ATTEMPTS` THE SYSTEM SHALL mark the outbox `dead` and publish to the DLQ.
- [ ] WHEN a tenant has `test_mode` true THE SYSTEM SHALL send to a recipient absent from `test_numbers` through the fake provider and to an active `test_numbers` recipient through the configured provider.
- [ ] WHEN an admin creates a rule that references a template whose status is not `approved` THE SYSTEM SHALL return 422 `template_not_approved`, and WHEN a viewer calls `POST /api/v1/rules` THE SYSTEM SHALL return 403 `forbidden`, and WHEN `bash scripts/deploy.sh` and `bash scripts/smoke_cloud.sh` run THE SYSTEM SHALL exit 0 with the four deployed services answering `/healthz`.

**Verify**
```bash
bash scripts/proxy_up.sh   # expect: exit 0
uv run alembic upgrade head   # expect: exit 0 (la segunda ejecucion tambien)
uv run alembic check   # expect: exit 0, sin deriva de esquema
uv run pytest tests/messaging   # expect: exit 0, 0 failed
uv run pytest   # expect: exit 0, 0 failed
bash scripts/deploy.sh   # expect: exit 0
bash scripts/smoke_cloud.sh   # expect: exit 0
uv run ruff check .   # expect: exit 0
uv run ruff format --check .   # expect: exit 0
uv run mypy src   # expect: exit 0
```

**Checkpoint**
```bash
git add -A && git commit -m "step 11: messaging-whatsapp"
git tag step-11-messaging-whatsapp
git ls-files --error-unmatch src/lockus/messaging/worker.py   # expect: exit 0 — ya commiteado una linea arriba
# rollback si el paso 12 falla: git reset --hard step-11-messaging-whatsapp
```

---

#### Step 12 — Consumo y FinOps: tarifas, usage_events, presupuestos, rollups y kill switch

**Do**
Tablas de §4: `rate_cards`, `usage_events` (append-only salvo purga: trigger `forbid_update_delete_unless_purge()`), `usage_daily_rollups`, `budgets`, `infra_cost_entries`. `finops/rate_cards.json` + `seed_rate_cards(session)` (idempotente por `(provider, key, country, component, effective_from)`) cargan, con `verified_at` `2026-10-27` y `source_url` `https://developers.openai.com/api/docs/pricing`, las tarifas OpenAI verificadas en USD por 1M de tokens (entrada / entrada en cache / salida): `gpt-6-luna` 0.10 / 0.01 / 0.50 (tool-calling NO confirmado), `gpt-6.1-terra` 1.00 / 0.05 / 5.00, `gpt-6.1-sol` 2.00 / 0.10 / 10.00, `gpt-5.4-mini` 0.75 / 0.075 / 4.50; y para `meta_whatsapp`, pais `MX`, las categorias `marketing`, `utility`, `authentication` y `service` con `price_usd` NULL y `status='pending_official_rate'` (las tarifas de Mexico NO estan verificadas: no se inventan; el super_admin las carga desde el CSV oficial de Meta, HUMAN CHECK). Los IDs de modelo viven en esos datos y en `OPENAI_MODEL`, nunca en codigo Python.

Costo: `record_message_usage(...)` tras cada `sent` inserta un `usage_events` (`kind='whatsapp_message'`, categoria de la plantilla o `service`, `direction='outbound'`, pais derivado del prefijo, `source_type='outbound_message'`, `source_id`; unico por `(source_type, source_id)` → idempotente). Si la tarifa vigente tiene precio: `cost_estimated_usd = quantity × price`, `cost_status='estimated'`; si esta pendiente: `cost_estimated_usd` NULL y `cost_status='pending_official_rate'`. `record_ai_usage(...)` calcula `(tokens_in × in + tokens_cached × cached + tokens_out × out) / 1_000_000` con la tarifa del modelo (`tokens_in` = tokens de entrada NO cacheados). Ejemplo fijo para prueba: gpt-6.1-terra con `tokens_in=1_000_000`, `tokens_cached=1_000_000`, `tokens_out=500_000` cuesta `3.55` USD (1.00 + 0.05 + 2.50).

Presupuestos (`budgets`): alcance (`platform`/`tenant`/`customer`), metrica (`messages`, `ai_calls`, `ai_cost_usd`, `estimated_cost_usd`), periodo (`day`/`month`), tope y accion (`alert`/`block`). Despues de consentimiento y ventana/plantilla y antes del modo prueba y del proveedor, el worker evalua el presupuesto del customer: `block` y consumo ≥ tope → outbound `blocked_by_budget`, sin llamada al proveedor, fila `audit_log` `budget.blocked` y marca `notified_period`; `alert` solo registra la alerta. `kill_switch` en `system_settings`: encendido → el worker NO reclama el outbox (las filas quedan `queued`): `drain_outbox()` devuelve `{"paused": True}` y la ruta `/internal/pubsub/push` sigue respondiendo 204. Rollups: el barrido `rollup-usage` (registrado en `src/lockus/finops/sweeps.py`, `POST /internal/sweeps/rollup-usage`) agrega por `(tenant, customer, fecha, kind, categoria, direction)` con upsert (idempotente). API (sin SQL en los routers; consultas en `finops/reports.py` para consumo por cliente y CSV, `finops/budgets.py`, `finops/rates.py` y `finops/killswitch.py`): `GET /api/v1/usage/customers` y `/usage/customers/{id}` (+ `export.csv`), `GET /api/v1/customers/{id}/summary` (en `api/v1/usage.py`: unidades y contactos via `domain.clients`, consumo del periodo via `finops/reports.py`), `budgets`, `platform-costs`, `rate-cards`, `settings/kill-switch` (`platform_costs.py` consulta `finops/reports.py`). **Lockus (admin/operator/viewer) nunca recibe campos `cost_*`**; solo cantidades. El CSV usa `csv.writer(lineterminator="\n")`, `Content-Type: text/csv; charset=utf-8`, sin BOM y exactamente esta primera linea: `date,kind,category,direction,quantity,cost_estimated_usd,cost_status` (la columna de costo se omite para roles de Lockus y el CSV de Lockus usa el encabezado `date,kind,category,direction,quantity`).

Archivos del paso (Files touched):
- `src/lockus/finops/**` — nuevo: `rates.py`, `usage.py`, `budgets.py`, `rollups.py`, `killswitch.py`, `reports.py` (consultas de consumo y costos), `sweeps.py`, `seed.py`, `seed/rate_cards.json`, `csvout.py`
- `src/lockus/messaging/**` — editar: el worker aplica el kill switch (antes de reclamar) y el presupuesto (despues de consentimiento y ventana/plantilla, antes del modo prueba) y registra `usage_events` tras `sent`
- `src/lockus/api/v1/**` — nuevo: `usage.py`, `budgets.py`, `platform_costs.py`, `rate_cards.py`, `settings.py`
- `{src/lockus/db/models/finops.py,migrations/versions/**}` — editar: `models/finops.py` + revision emitida por `uv run alembic revision --autogenerate -m "finops"` (trigger de `usage_events`)
- `tests/finops/**` — nuevo: `test_usage_cost.py`, `test_budgets_killswitch.py`, `test_rate_cards_api.py`, `test_rollups_csv.py`

**Done when**
- [ ] WHEN a message becomes `sent` THE SYSTEM SHALL insert exactly one `usage_events` row for it, a replay of the same send SHALL not add another, and while the WhatsApp rate is `pending_official_rate` that row SHALL have `cost_estimated_usd` NULL and `cost_status` `pending_official_rate`.
- [ ] WHEN `record_ai_usage` runs for model `gpt-6.1-terra` with 1000000 uncached input tokens, 1000000 cached input tokens and 500000 output tokens THE SYSTEM SHALL store `cost_estimated_usd` equal to 3.55.
- [ ] WHEN a customer's budget with action `block` has consumption at or above its limit THE SYSTEM SHALL mark the next outbound `blocked_by_budget`, make no provider call and write an `audit_log` row `budget.blocked`, and with action `alert` it SHALL still send.
- [ ] WHEN the `kill_switch` setting is enabled THE SYSTEM SHALL leave queued outbound rows untouched and report `paused`, and WHEN it is disabled THE SYSTEM SHALL send them.
- [ ] WHEN a Lockus `admin` calls any usage endpoint THE SYSTEM SHALL return quantities with no key starting `cost`, WHEN that admin calls `POST /api/v1/rate-cards` THE SYSTEM SHALL return 403, and WHEN a `super_admin` posts a new rate THE SYSTEM SHALL close the previous card's `effective_to` and keep earlier usage rows pointing at their original `rate_card_ids`.
- [ ] WHEN `POST /internal/sweeps/rollup-usage` runs twice THE SYSTEM SHALL leave `usage_daily_rollups` equal to the sums of `usage_events` per tenant, customer, date, kind, category and direction, and the CSV export SHALL start with the line `date,kind,category,direction,quantity` for Lockus roles.

**Verify**
```bash
bash scripts/proxy_up.sh   # expect: exit 0
uv run alembic upgrade head   # expect: exit 0 (la segunda ejecucion tambien)
uv run alembic check   # expect: exit 0, sin deriva de esquema
uv run pytest tests/finops   # expect: exit 0, 0 failed
uv run pytest   # expect: exit 0, 0 failed
status=0; grep -rnE 'gpt-[0-9]' src --include='*.py' || status=$?; test "$status" -eq 1   # expect: exit 0
uv run ruff check .   # expect: exit 0
uv run ruff format --check .   # expect: exit 0
uv run mypy src   # expect: exit 0
```

**Checkpoint**
```bash
git add -A && git commit -m "step 12: finops"
git tag step-12-finops
git ls-files --error-unmatch src/lockus/finops/rate_cards.json   # expect: exit 0 — ya commiteado una linea arriba
# rollback si el paso 13 falla: git reset --hard step-12-finops
```

---

#### Step 13 — Panel base: tokens de diseno, layout, login, guardia de rutas, tipos OpenAPI y prueba de contraste

**Do**
Instalar los paquetes que la investigacion no verifico (versiones: "verify before install"; quedan fijadas en `pnpm-lock.yaml` y se anotan en el mensaje del commit): `pnpm --filter lockus-web add -D jsdom @testing-library/dom @testing-library/jest-dom @types/react @types/react-dom @types/node` y `pnpm --filter lockus-web add @hookform/resolvers`.

Ya existen (emitidos en §19.6, ya presentes en la raiz del proyecto): `frontend/index.html`, `frontend/public/brand/README.md` (instrucciones del logo; el archivo `lockus-logo.png` lo pone el usuario), `frontend/src/styles/tokens.css` y `contrast-pairs.json` (valores finales en §7). `app.css` hace `@import "tailwindcss";` e `@import "./tokens.css";` y asigna `data-theme` desde `localStorage` (`light`|`dark`|ausente = sistema). `contrast.test.ts` lee `src/styles/tokens.css` con `node:fs` (`readFileSync`, sin `?raw`; `css: false` de vitest no lo afecta) y parsea (bloques `:root`, `:root[data-theme="dark"]` y el `@media (prefers-color-scheme: dark)`), calcula la razon de contraste WCAG 2.x (luminancia relativa con linealizacion sRGB) para cada par de `contrast-pairs.json` en los TRES bloques y exige ≥ `minimum.text` (4.5) para texto y ≥ `minimum.component` (3.0) para componentes; ademas exige que el bloque `@media` y el `[data-theme="dark"]` tengan exactamente los mismos valores (fuente unica).

`lockus smoke --service platform-api --get clientes --expect '<div id="root">'` (extension de `commands/smoke.py` del paso 2) arranca el servicio con `lockus serve`, espera `/healthz`, hace GET de `/` + RELPATH (el argumento va SIN barra inicial: Git Bash en Windows convierte un argumento que empieza con `/` en una ruta de Windows) y exige que el cuerpo contenga el texto; sale 0/1. No necesita BD (`/clientes` es estatico y `/healthz` no toca Postgres); usa el entorno de `.env` (`ENVIRONMENT=local`) y el `frontend/dist` real recien construido. Es lo que prueba que el panel construido SI se sirve desde este paso.

Cliente API: `lib/api/client.ts` envuelve `fetch` con `credentials: "same-origin"`, lee la cookie `lockus_csrf` y la envia en `X-CSRF-Token` en toda mutacion, y convierte errores problem+json en `ApiError`. Tipos: `uv run lockus export-openapi --out frontend/openapi.json` y `pnpm web:types` generan `frontend/src/lib/api/schema.d.ts` (se versiona). Router (`react-router`): rutas de §6; `RequireAuth` redirige a `/login?next=<ruta codificada>`; el login usa `react-hook-form` + `zod`; mensajes en es-MX. Logo: `Logo.tsx` intenta `/brand/lockus-logo.png`; si falla (`onError`) muestra el texto `LOCKUS` (fallback documentado). Plataforma: `platform_api` monta `STATIC_DIR` (default `frontend/dist`) SOLO si el directorio existe; `tests/test_static_mount.py` NO lee el `frontend/dist` real: crea su propio directorio en `tmp_path` (con `index.html` y `assets/app.js`) y lo asigna con `monkeypatch.setenv("STATIC_DIR", ...)` y `get_settings.cache_clear()`; sin directorio la app arranca sin montaje (si no existe arranca igual, sin montaje y sin excepcion) y lo sirve en `/` con fallback a `index.html` para rutas que no empiezan por `/api`, `/webhooks`, `/internal`, `/healthz`, `/readyz`; `GET /api/v1/ruta-inexistente` sigue siendo 404 problem+json.

Archivos del paso (Files touched):
- `frontend/src/**` — nuevo: `main.tsx`, `app/` (providers, `routes.tsx`, `AppLayout.tsx`, `guard.tsx`), `features/auth/` (login y la pantalla `/cambiar-contrasena`), `lib/` (cliente API con CSRF, tipos generados `lib/api/schema.d.ts`), `components/brand/Logo.tsx`, `styles/app.css`
- `frontend/tests/**` — nuevo: `contrast.test.ts`, `route-guard.test.tsx`, `logo-fallback.test.tsx`
- `src/lockus/services/**` — editar: `platform_api` monta `STATIC_DIR` con fallback SPA; ruta `/api/*` desconocida → 404 problem+json
- `src/lockus/commands/{export_openapi,smoke}.py` — `export_openapi.py` nuevo (`lockus export-openapi --out <ruta>`); `smoke.py` se edita para aceptar `--get RELPATH --expect TEXT`
- `tests/test_static_mount.py` — nuevo: prueba del montaje estatico y del fallback SPA

**Done when**
- [ ] WHEN `pnpm --filter lockus-web test` runs THE SYSTEM SHALL pass `tests/contrast.test.ts`, which asserts every pair in `contrast-pairs.json` reaches at least 4.5 for text and 3.0 for components in the light, dark and media-query token blocks.
- [ ] WHEN the `[data-theme="dark"]` block and the `@media (prefers-color-scheme: dark)` block of `tokens.css` differ in any token value THE SYSTEM SHALL fail `tests/contrast.test.ts`.
- [ ] WHEN an unauthenticated visitor opens `/clientes` THE SYSTEM SHALL navigate to `/login?next=%2Fclientes`, and WHEN `GET /api/v1/auth/me` answers 200 THE SYSTEM SHALL render the layout instead.
- [ ] WHEN `/brand/lockus-logo.png` fails to load THE SYSTEM SHALL render the text `LOCKUS` in its place.
- [ ] WHEN `STATIC_DIR` points to a directory containing `index.html` (the test builds its own temporary one) THE SYSTEM SHALL answer `GET /` and `GET /clientes` with 200 `text/html` and `GET /api/v1/ruta-inexistente` with 404 `application/problem+json`, and WHEN `uv run lockus smoke --service platform-api --get clientes --expect '<div id="root">'` runs against the built default `frontend/dist` THE SYSTEM SHALL exit 0.
- [ ] WHEN `pnpm --filter lockus-web typecheck` and `pnpm --filter lockus-web lint` run THE SYSTEM SHALL exit 0 with `src/lib/api/schema.d.ts` generated from the exported OpenAPI document, and WHEN `bash scripts/deploy.sh` and `bash scripts/smoke_cloud.sh panel` run THE SYSTEM SHALL exit 0 with the four deployed services answering `/healthz`.

**Verify**
```bash
pnpm install   # expect: exit 0
bash scripts/proxy_up.sh   # expect: exit 0
uv run lockus export-openapi --out frontend/openapi.json   # expect: exit 0
pnpm --filter lockus-web gen:api   # expect: exit 0
pnpm --filter lockus-web typecheck   # expect: exit 0
pnpm --filter lockus-web lint   # expect: exit 0
pnpm --filter lockus-web test   # expect: exit 0
pnpm --filter lockus-web build   # expect: exit 0
uv run lockus smoke --service platform-api --get clientes --expect '<div id="root">'   # expect: exit 0, imprime `smoke ok: <servicio>`
uv run pytest tests/test_static_mount.py   # expect: exit 0, 0 failed
uv run pytest   # expect: exit 0, 0 failed
bash scripts/deploy.sh   # expect: exit 0
bash scripts/smoke_cloud.sh panel   # expect: exit 0
uv run ruff check .   # expect: exit 0
uv run ruff format --check .   # expect: exit 0
uv run mypy src   # expect: exit 0
```

**Checkpoint**
```bash
git add -A && git commit -m "step 13: panel-base"
git tag step-13-panel-base
git ls-files --error-unmatch frontend/src/lib/api/schema.d.ts   # expect: exit 0 — ya commiteado una linea arriba
# rollback si el paso 14 falla: git reset --hard step-13-panel-base
```

---

#### Step 14 — Panel: pantallas operativas (clientes, unidades, contactos, reglas, plantillas, mensajes)

**Do**
Implementar las pantallas de §6 para clientes (lista + detalle con pestañas Unidades, Contactos, Consentimientos, Consumo), unidades, contactos, reglas, plantillas y mensajes/conversaciones, consumiendo SOLO los tipos generados de `lib/api/schema.d.ts`. Reglas transversales:

- Estado de datos con `@tanstack/react-query`; tablas con `@tanstack/react-table`; filtros y cursor en la URL (`?cursor=`, `?q=`); boton "Siguiente" usa `next_cursor`.
- Cada lista y cada superficie asincrona tiene los TRES estados: carga (`role="status"` con esqueleto), vacio (texto propio de la pantalla + accion) y error (`role="alert"` con boton "Reintentar").
- Formularios con `react-hook-form` + `zod`: telefono E.164 con el mensaje exacto `Teléfono inválido (formato E.164, ej. +5215512345678)`; errores como texto asociado al campo (`aria-describedby`), nunca solo color.
- `MaskedPhone` muestra `+52xxxxxxx5678` para el rol `viewer` (misma regla que `mask_phone` del backend: 3 primeros y 4 ultimos caracteres) y el numero completo para `admin`/`operator`.
- Teclado completo: tabla navegable, dialogos con foco atrapado y retorno de foco, enlace "Saltar al contenido"; objetivos tactiles ≥ 24×24 px; respeta `prefers-reduced-motion`.
- Pruebas con Testing Library y `fetch` simulado (`vi.stubGlobal`); sin red real.

Archivos del paso (Files touched):
- `frontend/src/features/**` — nuevo: `customers/`, `units/`, `contacts/`, `rules/`, `templates/`, `messages/`
- `frontend/src/components/**` — nuevo: `DataTable`, `FormField`, `EmptyState`, `ErrorState`, `Skeleton`, `MaskedPhone`, `ConfirmDialog`
- `frontend/src/app/routes.tsx` — editar: registra las rutas de §6 (el layout `app/AppLayout.tsx` lo crea el paso 13)
- `frontend/tests/**` — nuevo: `screens-states.test.tsx`, `forms-validation.test.tsx`, `masking.test.tsx`, `keyboard.test.tsx`

**Done when**
- [ ] WHEN each list screen renders with a pending request, an empty response and a 500 response THE SYSTEM SHALL show an element with `role="status"`, the screen's empty-state text, and an element with `role="alert"` containing a `Reintentar` button respectively.
- [ ] WHEN a contact form is submitted with the phone `5512345678` THE SYSTEM SHALL show `Teléfono inválido (formato E.164, ej. +5215512345678)` beside the field and send no request.
- [ ] WHEN a `viewer` opens the contacts list THE SYSTEM SHALL render phones as `+52xxxxxxx5678` for `+5215512345678`, and for `admin` it SHALL render the full number.
- [ ] WHEN the user presses `Siguiente` on a paginated list THE SYSTEM SHALL request the URL carrying the previous response's `next_cursor`.
- [ ] WHEN a dialog opens and closes via keyboard only THE SYSTEM SHALL move focus into the dialog and return it to the element that opened it.

**Verify**
```bash
uv run lockus export-openapi --out frontend/openapi.json   # expect: exit 0
pnpm --filter lockus-web gen:api   # expect: exit 0
pnpm --filter lockus-web typecheck   # expect: exit 0
pnpm --filter lockus-web lint   # expect: exit 0
pnpm --filter lockus-web test   # expect: exit 0
pnpm --filter lockus-web build   # expect: exit 0
```

**Checkpoint**
```bash
git add -A && git commit -m "step 14: panel-operations"
git tag step-14-panel-operations
git ls-files --error-unmatch frontend/src/components/DataTable.tsx   # expect: exit 0 — ya commiteado una linea arriba
# rollback si el paso 15 falla: git reset --hard step-14-panel-operations
```

---

#### Step 15 — Panel: consumo, presupuestos, usuarios, auditoria y consola super_admin

**Do**
Instalar la dependencia de accesibilidad no verificada ("verify before install"): `pnpm --filter lockus-web add -D @axe-core/playwright`.

Backend (los routers no contienen SQL: llaman a `finops/reports.py`, `ops/health.py` y `ops/test_console.py`; `simulate-inbound` llama a `queue.inbox.enqueue` desde `ops/test_console.py`; `runs/{id}` y `trace/{gps_event_id}` consultan en `ops/test_console.py`; todo super_admin salvo indicacion): `GET /api/v1/dashboard/summary` (admin/operator/viewer: mensajes de hoy, errores/`failed`/`dead`, presupuesto consumido, estado de salud, eventos de las ultimas 24 h); `GET /api/v1/platform/health` (colas pendientes/dead, ultimo evento por integracion, particion del mes siguiente presente, kill switch); consola de pruebas `POST /api/v1/test-console/replay` (reproduce `wialon_raw_payloads` almacenados como `test_runs`, devuelve `{test_run_id, inbox_created}`), `POST /api/v1/test-console/simulate-inbound` (crea un `inbox_events` Meta sintetico), `GET /api/v1/test-console/runs/{id}` (resultados: outbound creados por estado y `cost_estimated_usd` sumado de sus `usage_events`) y `GET /api/v1/test-console/trace/{gps_event_id}` (traza extremo a extremo); admin con `users.can_use_test_mode` puede usar replay solo contra numeros de `test_numbers`. `GET /api/v1/audit-log` (admin del tenant: su tenant; super_admin: plataforma).

`lockus seed-dev [--reset]` (solo si `ENVIRONMENT=local`; si no sale 1) crea el tenant `lockus` ("LOCKUS"), usuarios `super@example.com`, `admin@example.com`, `operator@example.com`, `viewer@example.com` con la contrasena `SEED_DEV_PASSWORD`, clientes y contactos de ejemplo (telefonos `+5215500000001` en adelante, ficticios), unidades de las fixtures, una regla, una plantilla `approved` y eventos de uso. `lockus seed-reference` ejecuta `seed_rate_cards` (idempotente).

Panel: Resumen, Consumo y reportes (grafica con `recharts`, filtros de periodo, descarga CSV), Presupuestos, Usuarios, Auditoria y, solo `super_admin`: Costos de plataforma, Tarifas (carga de nueva version), Salud, Consola de pruebas, Break-glass (solicitud con motivo; banner permanente y visible mientras haya un grant activo). Las rutas de super_admin tienen guardia en el router Y el backend responde 403 a otros roles. E2E (`frontend/tests/e2e/`, Playwright contra `lockus serve` en el puerto 8765, ver `playwright.config.ts`, que carga `../.env`; los specs leen `process.env.SEED_DEV_PASSWORD` y `webServer.env` se lo pasa al servidor): `consumo.spec.ts` (login admin → Clientes → Consumo → descarga CSV con el encabezado de §5) y `a11y.spec.ts` (`@axe-core/playwright` sobre Login, Clientes y Consumo: 0 violaciones).

Archivos del paso (Files touched):
- `frontend/src/{features,app}/**` — nuevo: `features/` `dashboard/`, `integrations/` (ruta `/integraciones`), `usage/`, `budgets/`, `users/`, `audit/`, `platform/` (costos, tarifas, salud), `test-console/`, `break-glass/`; editar `app/routes.tsx` y `app/AppLayout.tsx` (navegacion y banner de break-glass)
- `src/lockus/{api/v1/**,finops/reports.py,ops/__init__.py,ops/health.py,ops/test_console.py}` — nuevo: routers `dashboard.py` (`GET /dashboard/summary`), `platform_health.py`, `test_console.py`, `audit.py`; consultas de lectura en `finops/reports.py` (conteos del dashboard y consumo; el paso 12 la crea y este paso la extiende) `ops/__init__.py`, `ops/health.py` (salud de plataforma, estadisticas de colas y listado de auditoria) y `ops/test_console.py` (consola de pruebas); los routers solo las llaman
- `src/lockus/commands/seed.py` — nuevo: `lockus seed-reference` (tarifas) y `lockus seed-dev [--reset]` (solo `ENVIRONMENT=local`)
- `tests/web_api/**` — nuevo: `test_console_api.py`, `test_dashboard_api.py`, `test_audit_api.py`
- `frontend/tests/**` — nuevo: `superadmin-guard.test.tsx` y los e2e `e2e/consumo.spec.ts`, `e2e/a11y.spec.ts`

**Done when**
- [ ] WHEN a Lockus `admin` without `can_use_test_mode` calls a route under `/api/v1/test-console/`, or any Lockus role calls a route under `/api/v1/platform/`, THE SYSTEM SHALL return 403 `forbidden`, and WHEN a `super_admin` calls `POST /api/v1/test-console/replay` with two stored payloads THE SYSTEM SHALL return a `test_run_id` and `inbox_created` equal to 2.
- [ ] WHEN the replayed events have been processed THE SYSTEM SHALL return from `GET /api/v1/test-console/runs/{id}` the outbound counts by status and the summed estimated cost of their `usage_events`.
- [ ] WHEN `uv run lockus seed-dev --reset` runs with `ENVIRONMENT=local` THE SYSTEM SHALL exit 0 and leave the four seeded users able to log in, WHEN `uv run lockus seed-reference` runs twice THE SYSTEM SHALL exit 0 both times without duplicating rate cards, and `seed-dev` with `ENVIRONMENT` set to `cloud` SHALL exit 1 and change nothing.
- [ ] WHEN the Playwright suite runs against the built panel and `lockus serve` THE SYSTEM SHALL pass the admin consumption flow and download a CSV whose first line is `date,kind,category,direction,quantity`.
- [ ] WHEN `@axe-core/playwright` scans the Login, Clientes and Consumo screens THE SYSTEM SHALL report zero violations.
- [ ] WHEN a Lockus `admin` opens a `super_admin` route THE SYSTEM SHALL redirect to the dashboard, and WHILE a break-glass grant is active THE SYSTEM SHALL show the persistent banner naming its expiry.

**Verify**
```bash
bash scripts/proxy_up.sh   # expect: exit 0
uv run alembic upgrade head   # expect: exit 0 (la segunda ejecucion tambien)
uv run alembic check   # expect: exit 0, sin deriva de esquema
uv run pytest tests/web_api   # expect: exit 0, 0 failed
uv run lockus seed-reference   # expect: exit 0
uv run lockus seed-reference   # expect: exit 0
uv run lockus seed-dev --reset   # expect: exit 0
uv run lockus export-openapi --out frontend/openapi.json   # expect: exit 0
pnpm --filter lockus-web gen:api   # expect: exit 0
pnpm --filter lockus-web typecheck   # expect: exit 0
pnpm --filter lockus-web lint   # expect: exit 0
pnpm --filter lockus-web test   # expect: exit 0
pnpm --filter lockus-web build   # expect: exit 0
pnpm --filter lockus-web e2e   # expect: exit 0
uv run pytest   # expect: exit 0, 0 failed
uv run ruff check .   # expect: exit 0
uv run ruff format --check .   # expect: exit 0
uv run mypy src   # expect: exit 0
```

**Checkpoint**
```bash
git add -A && git commit -m "step 15: panel-consumption-admin"
git tag step-15-panel-consumption-admin
git ls-files --error-unmatch src/lockus/commands/seed.py   # expect: exit 0 — ya commiteado una linea arriba
# rollback si el paso 16 falla: git reset --hard step-15-panel-consumption-admin
```

---

#### Step 16 — Gateway de IA, agent loop, herramientas de solo lectura y autorizacion

**Do**
UN solo gateway (`ai/gateway.py::answer_inbound(session, inbound_message)`); ninguna otra parte del codigo importa `openai`. `OpenAIResponsesClient` usa la **Responses API** del SDK `openai` (los items `function_call` y `function_call_output` se emparejan por `call_id`; sin `store`), con `model=settings.OPENAI_MODEL` (el ID de modelo vive SOLO en configuracion), `instructions=` el contenido de `ai/prompts/system_v1.md` (versionado en el repo; sin RAG) y `timeout=AI_TIMEOUT_SECONDS`. Los nombres exactos de parametros de la Responses API no se verificaron en esta sesion: "verify before install" contra la documentacion del SDK pinneado y el HUMAN CHECK de OpenAI. Todo el flujo se prueba con `FakeAIClient` (script de respuestas/llamadas a herramientas), nunca con red.

Herramientas (solo lectura): `get_unit_status(unit_ref)`, `get_last_position(unit_ref)`, `get_recent_events(unit_ref, limit<=10)`, `list_my_units()`. TODAS pasan por `authorize_unit_access(contact, unit)`, **deny-by-default**: permite solo si el contacto esta activo, su consentimiento vigente es opt_in, existe un `unit_access_grants` sin revocar y vigente para (contacto, unidad), y la unidad esta asignada hoy a un customer vinculado al contacto. El modelo nunca recibe un `unit_id` interno: usa `unit_ref` (alias corto de la unidad dentro de `list_my_units`) que se resuelve SOLO dentro del conjunto autorizado. Cada llamada (autorizada o no) escribe `ai_tool_executions` (`authorized`, `args` jsonb, `result_summary`, `duration_ms`). Las herramientas corren en una transaccion `SET TRANSACTION READ ONLY`; el insert en `ai_tool_executions` se hace en una transaccion de lectura-escritura SEPARADA, despues de cerrar la transaccion read-only de la herramienta. Cada resultado incluye `data_age_seconds` y, si supera `AI_STALE_NOTICE_SECONDS`, `stale: true` y `notice` ("Dato con antigüedad de N min.").

Bucle: maximo `AI_MAX_TOOL_ITERATIONS` rondas; al excederlo → derivacion humana. Tope de gasto: antes de cada llamada se consulta el presupuesto del customer con metrica `ai_cost_usd` (default `AI_DAILY_USD_CAP_DEFAULT` por dia si no hay presupuesto propio); si esta excedido no se llama al modelo, `ai_runs.status='blocked_by_budget'` y se responde el texto de derivacion. Fallos (`TimeoutError`, error de API) → mensaje de cortesia exacto `En este momento no puedo consultar tu unidad. Te paso con una persona del equipo.`, `conversations.needs_human=true`. Cada ejecucion escribe `ai_runs` (modelo desde config, `tokens_in`, `tokens_cached`, `tokens_out`, `latency_ms`, `status`) y llama a `record_ai_usage` (paso 12). Estados de `ai_runs.status`: `ok`, `handoff`, `blocked_by_budget`, `error`. La busqueda de IDs de modelo (`gpt-` + digito) escanea solo archivos `.py`; los datos (`rate_cards.json`, `scenarios.json`) quedan fuera a proposito.

Archivos del paso (Files touched):
- `src/lockus/ai/**` — nuevo: `gateway.py`, `client.py` (protocolo `AIClient`, `FakeAIClient`, `OpenAIResponsesClient`), `loop.py`, `tools.py`, `authorize.py`, `handoff.py`, `prompts/system_v1.md`
- `src/lockus/messaging/**` — editar: `inbound.py` despacha texto entrante al gateway y envia la respuesta como texto libre en ventana
- `{src/lockus/db/models/ai.py,migrations/versions/**}` — editar: `models/ai.py` (`ai_runs`, `ai_tool_executions`) + el trigger `forbid_update_delete_unless_purge` sobre `ai_tool_executions` agregado A MANO en la revision (como en `usage_events`) + revision emitida por `uv run alembic revision --autogenerate -m "ai runs"`
- `tests/ai/**` — nuevo: `test_agent_loop.py`, `test_authorization_negative.py`, `test_budget_fallback.py`, `test_readonly_tools.py`

**Done when**
- [ ] WHEN an inbound text from a contact with an active grant on unit U is answered and `FakeAIClient` scripts a `get_last_position` call for U THE SYSTEM SHALL run the tool, return its output as a `function_call_output` with the same `call_id`, send a free-form reply inside the open window, and store one `ai_runs` row and one `ai_tool_executions` row with `authorized` true.
- [ ] WHEN the model requests a unit whose grant is missing, revoked, expired, belongs to another contact, another customer or another tenant THE SYSTEM SHALL record `authorized` false, return `not_authorized` to the model, and the reply SHALL not contain that unit's name or position (six parametrized cases).
- [ ] WHEN a tool result is older than `AI_STALE_NOTICE_SECONDS` THE SYSTEM SHALL include `stale` true, `data_age_seconds` and the `notice` text in the tool output.
- [ ] WHEN the customer's daily AI cap is reached THE SYSTEM SHALL make no call to the AI client, store `ai_runs.status='blocked_by_budget'` and reply with the handoff text.
- [ ] WHEN the AI client raises a timeout or an API error, or the loop exceeds `AI_MAX_TOOL_ITERATIONS`, THE SYSTEM SHALL send `En este momento no puedo consultar tu unidad. Te paso con una persona del equipo.` and set `conversations.needs_human` true.
- [ ] WHEN a tool attempts any write inside its transaction THE SYSTEM SHALL fail with a read-only error, and a search of the Python files under `src` for `gpt-` followed by a digit SHALL find nothing, and WHEN `bash scripts/deploy.sh` and `bash scripts/smoke_cloud.sh` run THE SYSTEM SHALL exit 0 with the four deployed services answering `/healthz`.

**Verify**
```bash
bash scripts/proxy_up.sh   # expect: exit 0
uv run alembic upgrade head   # expect: exit 0 (la segunda ejecucion tambien)
uv run alembic check   # expect: exit 0, sin deriva de esquema
uv run pytest tests/ai   # expect: exit 0, 0 failed
status=0; grep -rnE 'gpt-[0-9]' src --include='*.py' || status=$?; test "$status" -eq 1   # expect: exit 0
uv run pytest   # expect: exit 0, 0 failed
bash scripts/deploy.sh   # expect: exit 0
bash scripts/smoke_cloud.sh   # expect: exit 0
uv run ruff check .   # expect: exit 0
uv run ruff format --check .   # expect: exit 0
uv run mypy src   # expect: exit 0
```

**Checkpoint**
```bash
git add -A && git commit -m "step 16: ai-gateway"
git tag step-16-ai-gateway
git ls-files --error-unmatch src/lockus/ai/authorize.py   # expect: exit 0 — ya commiteado una linea arriba
# rollback si el paso 17 falla: git reset --hard step-16-ai-gateway
```

---

#### Step 17 — Endurecimiento del entorno unico: Scheduler, alertas, presupuesto y CI/CD

**Do**
**Hay UN SOLO entorno en GCP: este paso endurece ese mismo entorno, no crea otro.** Cuando se habilita un proveedor real (Meta, Wialon u OpenAI) el entorno unico pasa a contener datos reales; habilitar cada proveedor es un HUMAN CHECK con criterio observable (§20.1), no un paso de la construccion.

Terraform (mismo codigo y mismo estado; la variable `db_high_availability` ya existe con default `false` y puede activarse despues sin rediseño): **Cloud Scheduler** con un job por barrido (`requeue-stale-inbox`, `requeue-stale-outbox`, `requeue-stale-sending`, `rollup-usage`, `ensure-partitions`, `silence-check`, `retention`) que llama a `/internal/sweeps/<nombre>` con OIDC de una cuenta de servicio dedicada; alertas (ack del webhook, silencio de Wialon, DLQ no vacia, errores 5xx, uptime check de `/readyz`) y `google_billing_budget` con umbrales. Nunca valores secretos en `.tf`. Reversa de un mal despliegue: las revisiones de Cloud Run se revierten con `gcloud run services update-traffic lockus-<servicio> --to-revisions=<revision>=100` (documentado en `docs/RUNBOOKS.md`, paso 18).

`deploy.yml` (`workflow_dispatch`): un job de aprobacion manual (entorno protegido de GitHub), autenticacion con `google-github-actions/auth` por Workload Identity (sin `credentials_json`) y la ejecucion de `bash scripts/deploy.sh` (que usa `gcloud builds submit` y `gcloud run deploy`); las migraciones (`alembic upgrade head`) corren como paso previo del mismo job, nunca al arrancar el contenedor. `ci.yml` (paso 1) corre en cada push/PR exactamente: `uv sync --frozen`, `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src`, `uv run pytest --cov`, `pnpm install --frozen-lockfile`, `pnpm web:lint`, `pnpm web:typecheck` y `pnpm web:test`, con el servicio `postgres:18.6` del runner.

Archivos del paso (Files touched):
- `infra/terraform/**` — editar: `scheduler.tf`, `alerts.tf`, `budget.tf` (mismo entorno unico; sin variantes dev/prod)
- `.github/workflows/**` — `deploy.yml` nuevo: aprobacion manual + Workload Identity + `bash scripts/deploy.sh`; `ci.yml` (paso 1) solo se lee
- `tests/infra/**` — editar: `test_terraform_static.py` (Scheduler, alertas, presupuesto) y nuevo `test_workflows_static.py`

**Done when**
- [ ] WHEN `bash scripts/tf.sh fmt` and `bash scripts/tf.sh validate` run on the updated `infra/terraform` THE SYSTEM SHALL exit 0 on each.
- [ ] WHEN `tests/infra/test_terraform_static.py` scans `infra/terraform` with text and regex checks THE SYSTEM SHALL find one Cloud Scheduler job for each of the seven sweeps, alert policies for webhook latency and Wialon silence, a billing budget resource, and no secret literal.
- [ ] WHEN `tests/infra/test_workflows_static.py` scans `.github/workflows` with text and regex checks THE SYSTEM SHALL find a manual approval job and Workload Identity authentication with no `credentials_json` that run `bash scripts/deploy.sh` in `deploy.yml`, and `ci.yml` SHALL run, in order, `uv sync --frozen`, `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src`, `uv run pytest --cov`, `pnpm install --frozen-lockfile`, `pnpm web:lint`, `pnpm web:typecheck` and `pnpm web:test`.

**Verify**
```bash
bash scripts/proxy_up.sh   # expect: exit 0
bash scripts/tf.sh fmt   # expect: exit 0
bash scripts/tf.sh validate   # expect: exit 0
uv run pytest tests/infra   # expect: exit 0, 0 failed
uv run pytest   # expect: exit 0, 0 failed
uv run ruff check .   # expect: exit 0
uv run ruff format --check .   # expect: exit 0
uv run mypy src   # expect: exit 0
```

**Checkpoint**
```bash
git add -A && git commit -m "step 17: infra-cicd"
git tag step-17-infra-cicd
git ls-files --error-unmatch .github/workflows/deploy.yml   # expect: exit 0 — ya commiteado una linea arriba
# rollback si el paso 18 falla: git reset --hard step-17-infra-cicd
```

---

#### Step 18 — Resiliencia y cierre: carga, simulacros de caida, retencion, runbooks y modelo de costos

**Do**
Simulacros (pruebas con fallos inyectados, sin servicios reales): (1) **BD caida** — el engine del ingress falla: el webhook publica el cuerpo crudo a `PUBSUB_TOPIC_INBOUND_RAW` (FakePublisher) y responde 200; si el publicador tambien falla responde 503. (2) **Meta caido** — el proveedor lanza `TransientError` siempre: los outbox llegan a `dead`, se publica al DLQ y `GET /api/v1/dashboard/summary` muestra el conteo de `dead`. (3) **Wialon caido** — `HttpWialonClient` con transporte que falla: el descubrimiento termina con error registrado y sin escribir filas parciales. (4) **OpenAI caido** — ya cubierto en el paso 16; aqui se verifica el extremo a extremo con mensaje de cortesia + `needs_human`.

Barridos (registrados en `src/lockus/ops/sweeps.py`, sin edicion de `services/`: `load_all()` los descubre): `silence-check` (si una integracion activa no recibio `inbox_events` en `SILENCE_ALERT_MINUTES`, escribe `audit_log` `integration.silent` y marca la alerta en `system_settings` `silence_alerts`; idempotente por integracion y ventana) y `retention` (purga con `SET LOCAL lockus.allow_purge='on'`: `wialon_raw_payloads` y payloads de `inbox_events` > `RETENTION_RAW_DAYS`; particiones de `gps_events` mas antiguas que `RETENTION_GPS_MONTHS` y de `outbound_messages` mas antiguas que `RETENTION_MESSAGES_MONTHS` se separan y eliminan, y las filas de `inbound_messages` mas antiguas que `RETENTION_MESSAGES_MONTHS` se borran; `usage_events` > `RETENTION_USAGE_MONTHS`; NUNCA `audit_log`). Se prueban con reloj inyectado.

Carga: `lockus load-test --requests N --concurrency C` levanta `integration-ingress` (como `smoke`), ejecuta primero `alembic upgrade head` contra `TEST_DATABASE_URL` (via `child_env`; asi no depende de que pytest haya corrido antes) y despues fuerza `DATABASE_URL=$TEST_DATABASE_URL` en el subproceso (entorno armado con `child_env` de `core/config.py`) (y se niega si no termina en `_test`), crea su propio tenant, integracion y unidad de prueba y los borra al terminar, dispara N webhooks Wialon con la clave `LOADTEST_WEBHOOK_KEY` (se pasa al subproceso por `child_env` y se registra como `webhook_secret_ref` de la integracion de prueba), mide la latencia de cada respuesta e imprime JSON `{"requests","errors","p50_ms","p95_ms"}`; sale 1 si `errors > 0` o `p95_ms >= LOAD_P95_MS` (default 500). Modelo de costos: `lockus cost-model --scenario 0.1x|1x|10x` imprime, con los supuestos fijos de §16 (mensajes 112500 / 1125000 / 11250000 al mes; consultas IA 2000 / 20000 / 200000 al mes; por consulta 3000 tokens de entrada no cacheados, 1000 cacheados, 400 de salida; tarifa de `gpt-6.1-terra` de `rate_cards.json`; el ID del modelo del escenario vive en el archivo de datos `src/lockus/ops/scenarios.json`, no en codigo `.py`), el costo IA mensual estimado y la cantidad de mensajes por categoria con costo "pendiente (tarifa oficial MX)". Resultados esperados de la parte IA: `10.10`, `101.00` y `1010.00` USD. `docs/COSTOS.md` contiene los 3 escenarios con formulas, el costo de la instancia Cloud SQL unica (mientras este encendida; apagada sigue cobrando almacenamiento e IP; cifras UNVERIFIED hasta validar en la calculadora), supuestos marcados como ilustrativos, tarifas con fecha y URL (§11) y las cifras GCP marcadas "indicativo — validar en la calculadora"; `test_docs_costs.py` exige que cada numero de la tabla de IA coincida con la salida de `costmodel.py`. `RUNBOOKS.md` tiene un runbook por caida (BD, Meta, Wialon, OpenAI, DLQ no vacia, silencio de Wialon, kill switch, rotacion de secretos, restauracion PITR). `SALIDA_A_PRODUCCION.md` replica la lista manual de §20.1 y el procedimiento de rotacion si `credential_whatsapp.env` se compartio.

Archivos del paso (Files touched):
- `src/lockus/ops/**` — nuevo: `load_test.py`, `retention.py`, `silence.py`, `costmodel.py`, `sweeps.py`, `scenarios.json`
- `src/lockus/commands/**` — nuevo: `load_test.py` (`lockus load-test`), `cost_model.py` (`lockus cost-model --scenario`)
- `docs/**` — nuevo: `COSTOS.md`, `RUNBOOKS.md`, `SALIDA_A_PRODUCCION.md`
- `tests/resilience/**` — nuevo: `test_db_down_drill.py`, `test_provider_outage_drills.py`, `test_retention_silence.py`, `test_docs_costs.py`

**Done when**
- [ ] WHEN the ingress database engine is forced to fail THE SYSTEM SHALL answer 200 and publish the raw body to the raw-inbound topic, and WHEN the publisher also fails it SHALL answer 503.
- [ ] WHEN the WhatsApp provider raises a transient error on every attempt THE SYSTEM SHALL end with the outbox rows `dead`, one DLQ message per row, and the dashboard summary reporting their count.
- [ ] WHEN `silence-check` runs with no inbox events for an active integration inside `SILENCE_ALERT_MINUTES` THE SYSTEM SHALL write one `integration.silent` audit row, and running it again in the same window SHALL write no second row.
- [ ] WHEN `retention` runs with an injected clock THE SYSTEM SHALL remove raw payloads older than `RETENTION_RAW_DAYS` and expired partitions, and SHALL leave every `audit_log` row.
- [ ] WHEN `uv run lockus load-test --requests 300 --concurrency 20` runs THE SYSTEM SHALL exit 0 with zero errors and `p95_ms` below `LOAD_P95_MS`.
- [ ] WHEN `uv run lockus cost-model --scenario 0.1x`, `1x` and `10x` run THE SYSTEM SHALL print AI costs of 10.10, 101.00 and 1010.00 USD, and `docs/COSTOS.md` SHALL contain those figures.

**Verify**
```bash
bash scripts/proxy_up.sh   # expect: exit 0
uv run alembic upgrade head   # expect: exit 0 (la segunda ejecucion tambien)
uv run alembic check   # expect: exit 0, sin deriva de esquema
uv run pytest tests/resilience   # expect: exit 0, 0 failed
uv run lockus load-test --requests 300 --concurrency 20   # expect: exit 0
uv run lockus cost-model --scenario 0.1x   # expect: exit 0
uv run lockus cost-model --scenario 1x   # expect: exit 0
uv run lockus cost-model --scenario 10x   # expect: exit 0
uv run pytest   # expect: exit 0, 0 failed
uv run ruff check .   # expect: exit 0
uv run ruff format --check .   # expect: exit 0
uv run mypy src   # expect: exit 0
pnpm --filter lockus-web typecheck   # expect: exit 0
pnpm --filter lockus-web lint   # expect: exit 0
pnpm --filter lockus-web test   # expect: exit 0
```

**Checkpoint**
```bash
git add -A && git commit -m "step 18: resilience-closure"
git tag step-18-resilience-closure
git ls-files --error-unmatch docs/COSTOS.md   # expect: exit 0 — ya commiteado una linea arriba
# rollback si el paso — falla: git reset --hard step-18-resilience-closure
```

> **Pasos 19, 20 y 21 (agregados el 2026-11-06 por decision del usuario, despues de la validacion):** base de conocimiento (`E2-T10`, tag `step-19-knowledge-base`), autenticacion de contactos por WhatsApp (`E2-T11`, tag `step-20-whatsapp-auth`) y memoria del agente (`E2-T12`, tag `step-21-agent-memory`). El **paso 22** (`E2-T13`, tag `step-22-whatsapp-menu`, 2026-12-01) agrega el saludo y el menu numerado antes de pedir usuario y contrasena. Su especificacion completa esta en `epics/02-delivery-panel-ops.md` y en `tasks.json`; este archivo no la repite. Lo que quedo abierto al 2026-12-02 (gate del panel del paso 22, piloto Trasline, login con Wialon y repositorio) esta en `pendientes.md`.

---


### 9.1 Parity and cutover

NOT APPLICABLE — greenfield build, no system is being replaced.

---

## 10. Environment Setup

Todo se ejecuta desde la **raiz del proyecto** (`C:\Users\CAA4746\Documents\JOIN\Lockus`) en **Git Bash**, con este bundle en `blueprints/lockus-platform/`.

### Prerequisites
**Camino B: no hay Docker.** El builder corre en Windows 11 / Git Bash **sin admin**; lo instala una persona o `Bootstrap` ANTES de empezar.

| Tool | Version | Check |
|---|---|---|
| Git (con `user.name` y `user.email` configurados) | cualquiera reciente | `git config user.email` |
| Python del sistema (solo para instalar uv) | 3.11 | `python --version` |
| uv | 0.13.6 (Bootstrap: `python -m pip install uv==0.13.6`; Python 3.14 con `uv python install 3.14`) | `uv --version` |
| Node | ≥ 24.14.0 (recomendado 24.22.1, ver `.nvmrc`) | `node --version` |
| pnpm | 12.15.0 (Bootstrap: corepack; respaldo `npm install -g pnpm@12.15.0`) | `pnpm --version` |
| gcloud CLI | instalado (version no fijada: UNVERIFIED) | `gcloud --version` |
| terraform 1.17.0 y cloud-sql-proxy v2.26.3 | los descarga `scripts/tools_install.sh` a `./tools/bin` (checksum SHA256 para terraform) | `./tools/bin/terraform.exe version` · `./tools/bin/cloud-sql-proxy.exe --version` |

### HUMAN CHECK — prerrequisitos de GCP (antes del paso 3; el constructor NO los inventa)
| Prerrequisito | Como | Criterio observable |
|---|---|---|
| Proyecto GCP NUEVO y aislado, con facturacion (no `flora-471805`) | consola de GCP (los comandos de `gcloud` para crear proyecto/facturacion no se verificaron) | `gcloud config get-value project` imprime el id esperado y `gcloud billing projects describe <id>` muestra `billingEnabled: true` |
| Sesion de gcloud | `gcloud auth login` | `gcloud auth list` muestra la cuenta activa |
| Credenciales por defecto (las usa el proxy) | `gcloud auth application-default login` | `gcloud auth application-default print-access-token` sale 0 |
| APIs base que Terraform necesita | `gcloud services enable serviceusage.googleapis.com cloudresourcemanager.googleapis.com --project <id>` | `gcloud services list --enabled --project <id>` las incluye |
| `.env` con `GCP_PROJECT_ID` y `GCP_REGION` | Bootstrap crea `.env`; la persona completa esos dos valores | `bash scripts/tf.sh plan` (paso 3) corre sin pedir variables |
| Politicas de organizacion que no bloqueen IP publica en Cloud SQL ni la creacion de recursos | revisar con el administrador de la organizacion (nombres probables `constraints/sql.restrictPublicIp` y `constraints/iam.automaticIamGrantsForDefaultServiceAccounts`: UNVERIFIED) | `bash scripts/tf.sh apply` (paso 3) crea la instancia con IP publica |
| El proxy puede ejecutarse en el laptop corporativo (AppLocker) | probar temprano | `./tools/bin/cloud-sql-proxy.exe --version` sale 0 (paso 1) |
| Rol `roles/run.builder` para la cuenta de servicio de Compute por defecto (la que usa Cloud Build) | lo concede Terraform en el paso 3; tarda minutos en propagar | `bash scripts/deploy.sh` (paso 4) sale 0; si falla por permisos, reintenta tras unos minutos |
| Permisos de quien despliega: dueno del proyecto, o los roles `roles/run.sourceDeveloper`, `roles/serviceusage.serviceUsageConsumer`, `roles/iam.serviceAccountUser` y `roles/cloudsql.client` | consola de IAM | `bash scripts/smoke_cloud.sh` (paso 4) sale 0 |

### Accounts to create first
**Meta, Wialon y OpenAI NO son necesarias para construir** (todos los gates usan fakes); el proyecto GCP SI (tabla anterior). Estas cuentas se necesitan para habilitar cada proveedor real en el entorno unico y cada una se verifica con un criterio observable (HUMAN CHECK, §20.1). El constructor NO inventa credenciales ni las busca en el disco.

| Servicio | Que se necesita | Primer paso que lo usa en real | Criterio observable |
|---|---|---|---|
| Google Cloud (el proyecto del entorno unico) | Proyecto NUEVO y aislado, facturacion, APIs de Cloud Run, Cloud SQL, Pub/Sub, Scheduler, Secret Manager, Artifact Registry | 3 | `gcloud config get-value project` imprime el id esperado |
| Meta (WhatsApp Cloud API) | Cuenta de negocio verificada, WABA de JOIN, numero de telefono, app con App Secret, token de acceso, webhook verify token, plantillas enviadas a aprobacion | 9 (real) | El handshake `GET /webhooks/meta` de la URL publica devuelve el `hub.challenge`; una plantilla muestra estado `APPROVED` en el panel de Meta |
| Wialon Hosting | Token de solo lectura de la cuenta de Lockus y la accion de notificacion "push" apuntando a `/webhooks/wialon/{id}?k=...` | 7 y 8 (spike real) | `uv run lockus wialon-spike --integration <id>` (sin `--fake`) guarda filas en `wialon_raw_payloads` |
| OpenAI | Llave de API de un proyecto con limite de gasto; confirmar tool-calling del modelo elegido | 14 (real) | Una conversacion de prueba contra el numero de pruebas ejecuta una herramienta y responde |
| GitHub | Repositorio y Workload Identity Federation hacia el proyecto GCP | 17 | El workflow `deploy.yml` autentica sin `credentials_json` |
| Sentry (opcional) | DSN | 2 | Un error de prueba aparece en Sentry |

**ADVERTENCIA — `credential_whatsapp.env`.** Existe un archivo `credential_whatsapp.env` en la raiz del proyecto que puede contener credenciales de Meta. **El constructor NO debe leerlo, imprimirlo ni copiarlo** (esta en `.gitignore` y denegado en `.claude/settings.json`). Una persona debe pasar esos valores a Secret Manager o a un `.env` local no versionado, y **rotarlos** si alguna vez se compartieron fuera de la maquina.

### Environment variables

Los fakes son el modo por defecto: en `local`/`test` ningun secreto es obligatorio. La columna *Required by step* es el paso cuyo codigo empieza a leer la variable; las marcadas «solo real» se exigen unicamente cuando el proveedor real correspondiente esta activo en `cloud` (validador de `Settings`, paso 2). Todas estan en `.env.example`.

| Variable | Purpose | Where to get it | Required by step | Secret? |
|---|---|---|---|---|
| `ENVIRONMENT` | `local`/`test`/`cloud`; `cloud` = el UNICO entorno de GCP (fakes por defecto, proveedores reales por bandera, `COOKIE_SECURE=true`); activa validaciones | tu criterio (local) | 2 | no |
| `LOG_LEVEL` | nivel de log | `INFO` | 2 | no |
| `LOCKUS_SERVICE` | servicio que arranca `lockus serve` | uno de los 4 nombres | 2 | no |
| `PORT` | puerto HTTP (Cloud Run lo inyecta) | `8000` local / `8080` en la imagen | 2 | no |
| `PUBLIC_BASE_URL` | URL publica (para armar la URL del webhook en el panel) | dominio de Cloud Run | 2 | no |
| `SENTRY_DSN`, `SENTRY_ENVIRONMENT` | errores (opcional) | Sentry → Settings → Client Keys | 2 | DSN: si |
| `DATABASE_URL` | BD de la aplicacion (instancia Cloud SQL unica via proxy local) | `postgresql+psycopg://lockus_app:CHANGE_ME@127.0.0.1:54329/lockus`; `bash scripts/proxy_up.sh` reemplaza `CHANGE_ME` con el secreto `lockus-db-password` en TU `.env` local | 5 | si (solo en `.env` local y Secret Manager) |
| `TEST_DATABASE_URL` | BD de pruebas (siempre `*_test`; las pruebas se niegan a correr si no) | local: `...@127.0.0.1:54329/lockus_test`; CI: el servicio postgres del runner | 5 | si (solo en `.env` local) |
| `CLOUDSQL_INSTANCE_CONNECTION_NAME` | `proyecto:region:instancia` de Cloud SQL (lo usan el proxy y Cloud Run) | `bash scripts/tf.sh apply` lo escribe en `.env` | 3 | no |
| `GCP_REGION`, `DB_INSTANCE` | region (default `us-central1`) e id de la instancia unica (`lockus-db`) | `.env.example` | 3 | no |
| `DB_USER`, `DB_NAME`, `DB_PASSWORD` | Cloud Run arma la URL de BD con el socket de Cloud SQL y estas tres | `lockus_app`, `lockus`; la contrasena la inyecta `--set-secrets` desde Secret Manager | 5 | PASSWORD: si |
| `DB_POOL_SIZE_MAX`, `DB_POOL_TIMEOUT_SECONDS` | pool por instancia (debe coincidir con `infra/connection_budget.json`) | `6` y `5` por defecto | 5 | no |
| `COOKIE_SECURE` | cookie `Secure` | `false` solo en `http://localhost` | 6 | no |
| `SESSION_IDLE_MINUTES`, `SESSION_ABSOLUTE_HOURS` | vigencia de sesion | `480` y `12` | 6 | no |
| `LOGIN_MAX_FAILURES`, `LOGIN_WINDOW_SECONDS` | throttling de login | `5` y `900` | 6 | no |
| `BOOTSTRAP_SUPER_ADMIN_EMAIL`, `BOOTSTRAP_SUPER_ADMIN_PASSWORD` | alta del primer super_admin (solo en `cloud`) | Secret Manager | 6 (solo real) | PASSWORD: si |
| `INTERNAL_AUTH_MODE` | `shared_secret` (local/test) u `oidc` | — | 8 | no |
| `INTERNAL_DEV_TOKEN` | token compartido de llamadas internas locales | valor ficticio | 8 | no (solo local) |
| `INTERNAL_OIDC_AUDIENCE`, `INTERNAL_OIDC_SERVICE_ACCOUNT` | verificacion OIDC de Pub/Sub/Scheduler | URL del servicio y cuenta de servicio de Terraform | 8 (solo real) | no |
| `PUBSUB_MODE` | `fake` o `gcp` | — | 8 | no |
| `GCP_PROJECT_ID` | proyecto GCP del entorno unico (nuevo y aislado) | `gcloud config get-value project` | 3 | no |
| `PUBSUB_TOPIC_INBOUND`, `PUBSUB_TOPIC_OUTBOUND`, `PUBSUB_TOPIC_INBOUND_RAW`, `PUBSUB_TOPIC_DLQ` | nombres de los topics | los crea Terraform | 8 | no |
| `OUTBOX_MAX_ATTEMPTS`, `OUTBOX_LEASE_SECONDS`, `OUTBOX_BACKOFF_BASE_SECONDS`, `OUTBOX_BACKOFF_CAP_SECONDS` | reintentos y lease de la cola | `6`, `60`, `5`, `900` | 8 | no |
| `WIALON_MODE` | `fake` o `live` | — | 9 | no |
| `WIALON_BASE_URL` | host de Wialon Hosting (NO verificado) | cuenta de Wialon de Lockus | 9 (solo real) | no |
| `WIALON_TOKEN_MAIN` | token de solo lectura (nombre = `wialon_integrations.secret_ref`) | Wialon → Mi cuenta → Tokens | 9 (solo real) | **si** |
| `WIALON_WEBHOOK_KEY_MAIN` | clave `k` del webhook (nombre = `webhook_secret_ref`) | `openssl rand -hex 24` | 10 (solo real) | **si** |
| `STALE_ALERT_SECONDS_DEFAULT` | antiguedad maxima de una alerta (30 min) | `1800` | 10 | no |
| `WHATSAPP_PROVIDER` | `fake` o `meta` | — | 11 | no |
| `META_GRAPH_VERSION` | version de Graph API | `v26.0` | 11 | no |
| `META_PHONE_NUMBER_ID` | id del numero de WhatsApp | Meta → WhatsApp → API Setup | 11 (solo real) | no |
| `META_ACCESS_TOKEN` | token de acceso | Meta Business → usuario del sistema | 11 (solo real) | **si** |
| `META_APP_SECRET` | firma de webhooks | Meta → App → Settings → Basic | 11 (solo real) | **si** |
| `META_WEBHOOK_VERIFY_TOKEN` | handshake del webhook | `openssl rand -hex 24` | 11 (solo real) | **si** |
| `SENDING_TIMEOUT_SECONDS` | tiempo maximo en `sending` | `300` | 11 | no |
| `AI_PROVIDER` | `fake` o `openai` | — | 16 | no |
| `OPENAI_API_KEY` | llave de API | OpenAI → API keys | 16 (solo real) | **si** |
| `OPENAI_MODEL` | ID de modelo (solo configuracion) | sugerido `gpt-6.1-terra`; verificar tool-calling | 16 (solo real) | no |
| `AI_TIMEOUT_SECONDS`, `AI_MAX_TOOL_ITERATIONS`, `AI_STALE_NOTICE_SECONDS` | limites del agente | `20`, `4`, `600` | 16 | no |
| `AI_DAILY_USD_CAP_DEFAULT` | tope diario de IA por cliente sin presupuesto propio | `5.00` (editable) | 16 | no |
| `STATIC_DIR` | build del panel a servir | `frontend/dist` | 13 | no |
| `SEED_DEV_PASSWORD` | contrasena de usuarios de `seed-dev` | valor ficticio local | 15 | no (solo local) |
| `SILENCE_ALERT_MINUTES` | alerta si Wialon no envia eventos | `30` | 18 | no |
| `RETENTION_RAW_DAYS`, `RETENTION_GPS_MONTHS`, `RETENTION_MESSAGES_MONTHS`, `RETENTION_USAGE_MONTHS` | retencion | `90`, `24`, `12`, `24` | 18 | no |
| `LOAD_P95_MS` | umbral de la prueba de carga | `500` | 18 | no |

`.env.example` se commitea con todas las llaves y valores ficticios o vacios; `.env` y cualquier `*.env` estan ignorados. **Cargadores:** `alembic` y `lockus` leen `.env` via `Settings` (cargador dentro del propio codigo/`migrations/env.py`, §19.6); `pytest` lo evita forzando el entorno de pruebas en `tests/conftest.py`; Playwright pasa el entorno en `webServer.env`; en CI y Cloud Run el entorno viene del proceso.

### Files that must be committed

| File | Why it is committed | Ignore-file exception line |
|---|---|---|
| `.env.example` | documenta todas las variables | `!.env.example` al final de `.gitignore` (despues de `.env.*` y `*.env`) |
| `.gitignore`, `.gitattributes`, `.dockerignore` | gobiernan el primer commit, los fines de linea y la imagen | — not matched by any ignore pattern |
| `pyproject.toml`, `uv.lock` | manifiesto y lockfile Python | — not matched by any ignore pattern |
| `package.json`, `pnpm-workspace.yaml`, `pnpm-lock.yaml`, `frontend/package.json` | manifiestos y lockfile del panel | — not matched by any ignore pattern |
| `scripts/*.sh` | herramientas, proxy, Terraform y despliegue (el proyecto no funciona sin ellos) | — not matched by any ignore pattern |
| `infra/terraform/*.tf`, `infra/terraform/.terraform.lock.hcl`, `Dockerfile` | infraestructura y imagen (el lock lo crea `bash scripts/tf.sh init` en el paso 3; el directorio `.terraform/` si esta ignorado, el lock no) | — not matched by any ignore pattern |
| `alembic.ini`, `migrations/env.py`, `migrations/script.py.mako`, `migrations/versions/.gitkeep` | migraciones | — not matched by any ignore pattern |
| `infra/connection_budget.json` | fuente unica del presupuesto de conexiones | — not matched by any ignore pattern |
| `CLAUDE.md`, `AGENTS.md`, `.claude/settings.json`, `.claude/rules/database.md` | configuracion del agente | — not matched by any ignore pattern |
| `frontend/src/styles/tokens.css`, `frontend/src/lib/api/schema.d.ts`, `frontend/openapi.json` | tokens y tipos generados | — not matched by any ignore pattern (`dist/` solo ignora carpetas llamadas `dist`) |
| `.github/workflows/ci.yml` | CI | — not matched by any ignore pattern |

Todo lo demas ignorado a proposito: `.env`, cualquier `*.env` (incluido `credential_whatsapp.env`), `.venv/`, `node_modules/`, `dist/`, `tools/`, `.terraform/`, `*.tfstate*` y `blueprints/`.

### Bootstrap
```bash
# Raiz del proyecto, Git Bash, SIN admin y SIN Docker. No interactivo e idempotente: el segundo run sale 0 y no revierte nada.
set -e
# order matters: ignore file + exceptions → repo init → first commit → herramientas (uv, pnpm, terraform, proxy) → dependencias; la BD, las migraciones y los despliegues llegan con los pasos 3+

# 1) El esqueleto (scripts, configs, CLAUDE.md, .claude/, .env.example, ...) YA esta en la raiz del proyecto: no hay copia que hacer.

# 2) .env local (ignorado por git); nunca se pisa
test -f .env || cp .env.example .env

# 3) Repositorio y primer commit (los tags de cada paso necesitan un commit al que apuntar)
git rev-parse --git-dir >/dev/null 2>&1 || git init -b main      # idempotente
git config user.email >/dev/null                                  # falla visiblemente si git no tiene identidad
git add -A
git rev-parse --verify -q HEAD >/dev/null || git commit -m "chore: scaffold" --allow-empty   # solo la primera vez

# 4) uv (via pip del Python del sistema, sin admin) y Python 3.14
command -v uv >/dev/null 2>&1 || python -m pip install uv==0.13.6
uv python install 3.14
uv sync                                                           # crea .venv, genera uv.lock si falta e instala `lockus` editable

# 5) pnpm (corepack; respaldo npm) y dependencias del panel
command -v pnpm >/dev/null 2>&1 || corepack enable >/dev/null 2>&1 || true
command -v pnpm >/dev/null 2>&1 || npm install -g pnpm@12.15.0
pnpm install                                                      # genera pnpm-lock.yaml
pnpm --filter lockus-web exec playwright install chromium         # navegador de E2E (idempotente)

# 6) terraform 1.17.0 (zip oficial + SHA256) y cloud-sql-proxy v2.26.3 en ./tools/bin (ignorado por git)
bash scripts/tools_install.sh
./tools/bin/terraform.exe version
./tools/bin/cloud-sql-proxy.exe --version
```
Notas del Bootstrap: (a) corre ANTES del paso 1; el esqueleto de la raiz ya aporta `pyproject.toml`, `src/lockus/__init__.py`, `.gitignore`, `.env.example`, `scripts/*.sh` y `frontend/package.json`; (b) NO crea ni toca nada en GCP: el proyecto, `gcloud auth ...` y el proxy son prerrequisitos HUMAN CHECK; las migraciones, los seeds y los despliegues llegan con los pasos 3+; (c) el primer commit contiene `.gitignore` (con `blueprints/`, `tools/`, `*.env` y `credential_whatsapp.env` ignorados) porque se copia antes de `git add -A`; (d) los permisos de `.claude/settings.json` empiezan a regir despues de esta copia, asi que los comandos de este bloque los aprueba la persona que lanza la construccion; (e) para recuperarse de un fallo se vuelve a ejecutar el bloque completo (segundo run: sale 0, `scripts/tools_install.sh` no descarga de nuevo); (f) si `uv` queda fuera del PATH tras `pip install`, agrega la carpeta `Scripts` de tu Python al PATH (criterio: `uv --version` imprime `0.13.6`).

BD unica — **up / down** (tambien en §19.1): `bash scripts/proxy_up.sh` (arranca el proxy en 127.0.0.1:54329 y sincroniza la contrasena en tu `.env`) · `bash scripts/proxy_down.sh` · `bash scripts/db_stop.sh` / `bash scripts/db_start.sh` (apaga/enciende el computo de la instancia). **ADVERTENCIA: es la UNICA base de datos; apagarla tumba TODO el sistema (API, webhooks y workers). Usar solo antes del lanzamiento.** El almacenamiento y la IP publica siguen cobrando.

---

## 11. Dependencies

Esta seccion es la tabla de proveniencia de versiones y el **unico lugar de la prosa** donde aparece un numero de version (las excepciones son los archivos ejecutables de §19, que llevan el valor real). Todos los pines vienen del reporte `stack-researcher` de esta sesion (2026-10-27): PyPI (`https://pypi.org/pypi/<paquete>/json`), npm (`https://registry.npmjs.org/<paquete>`), endoflife.date, nodejs.org, GitHub releases y la documentacion oficial de cada plataforma. Lo no resuelto aparece como **UNVERIFIED — verify before install** y se instala SIN version en el paso indicado (la version queda fijada en el lockfile y se anota en el mensaje del commit). `PRERELEASE`: ningun major que solo exista como prerelease esta fijado (TypeScript se queda en 5.9.3 porque `typescript-eslint` exige `<6.1.0` y `openapi-typescript` exige `^5`; `openapi-typescript` usa la estable, no `next`).

### Runtime
| Package | Version | Source (registry URL or track file) | Checked | Installed by | Purpose |
|---|---|---|---|---|---|
| CPython | 3.14.10 (linea 3.14; NO 3.15) | https://endoflife.date/api/python.json | 2026-10-27 | §10 Bootstrap (`uv sync` descarga 3.14 por `.python-version`) | runtime del backend |
| fastapi | 0.162.0 | https://pypi.org/pypi/fastapi/json | 2026-10-27 | §10 Bootstrap (`uv sync` lee `pyproject.toml` de §19.6) | framework HTTP de los 4 servicios |
| starlette | 1.10.0 | https://pypi.org/pypi/starlette/json | 2026-10-27 | transitiva de fastapi (§10 Bootstrap) | ASGI; solo documenta la version resuelta |
| uvicorn | 0.54.0 | https://pypi.org/pypi/uvicorn/json | 2026-10-27 | §10 Bootstrap (`uv sync`) | servidor ASGI (sin gunicorn) |
| pydantic | 2.14.1 | https://pypi.org/pypi/pydantic/json | 2026-10-27 | §10 Bootstrap (`uv sync`) | validacion y esquemas |
| pydantic-settings | 2.16.1 | https://pypi.org/pypi/pydantic-settings/json | 2026-10-27 | §10 Bootstrap (`uv sync`) | `Settings` tipado desde el entorno |
| sqlalchemy | 2.1.6 | https://pypi.org/pypi/sqlalchemy/json | 2026-10-27 | §10 Bootstrap (`uv sync`) | ORM sincrono; sin extra `asyncio` |
| alembic | 1.20.1 | https://pypi.org/pypi/alembic/json | 2026-10-27 | §10 Bootstrap (`uv sync`) | migraciones (unica fuente del esquema) |
| psycopg (extra `binary`) | 3.3.6 | https://pypi.org/pypi/psycopg/json | 2026-10-27 | §10 Bootstrap (`uv sync`) | driver PostgreSQL 3 |
| argon2-cffi | 25.1.0 | https://pypi.org/pypi/argon2-cffi/json | 2026-10-27 | §10 Bootstrap (`uv sync`) | hash de contrasenas (argon2id) |
| httpx2 | 2.16.0 | https://pypi.org/pypi/httpx2/json | 2026-10-27 | §10 Bootstrap (`uv sync`) | UN solo cliente HTTP (lo exige `openai`); transporte inyectable en pruebas |
| tenacity | 9.2.1 | https://pypi.org/pypi/tenacity/json | 2026-10-27 | §10 Bootstrap (`uv sync`) | reintentos cortos de lecturas idempotentes (paso 9) |
| structlog | 26.1.0 | https://pypi.org/pypi/structlog/json | 2026-10-27 | §10 Bootstrap (`uv sync`) | logs JSON |
| sentry-sdk | 2.73.0 | https://pypi.org/pypi/sentry-sdk/json | 2026-10-27 | §10 Bootstrap (`uv sync`) | errores (opcional por DSN); NO se fija 3.x |
| openai | 3.40.0 (exacto; requiere httpx2 `>=2.12,<3`) | https://pypi.org/pypi/openai/json | 2026-10-27 | §10 Bootstrap (`uv sync`) | cliente de la Responses API (paso 16) |
| google-cloud-pubsub | 2.43.0 | https://pypi.org/pypi/google-cloud-pubsub/json | 2026-10-27 | §10 Bootstrap (`uv sync`) | publicador real (`GcpPublisher`) |
| google-auth | 2.62.0 | https://pypi.org/pypi/google-auth/json | 2026-10-27 | §10 Bootstrap (`uv sync`) | verificacion del ID token OIDC de llamadas internas |
| cryptography | 50.0.2 | https://pypi.org/pypi/cryptography/json | 2026-10-27 | §10 Bootstrap (`uv sync`) | RS256 para `google.auth.jwt.decode` |
| tzdata | UNVERIFIED — verify before install | https://pypi.org/project/tzdata/ (no consultado) | — | §10 Bootstrap (`uv sync`; declarado sin version en `pyproject.toml` de §19.6) | base de zonas horarias para `zoneinfo` en Windows (`America/Mexico_City`) |
| uv_build | `>=0.13.6,<0.14.0` (mismo ciclo de releases que uv; UNVERIFIED — verify before install) | https://pypi.org/project/uv-build/ (no consultado) | — | §10 Bootstrap (`uv sync`, via `[build-system]` de §19.6) | backend de build del paquete `lockus` |
| Node | 24.22.1 LTS | https://nodejs.org/dist/index.json | 2026-10-27 | prerrequisito (§10); `.nvmrc` | runtime del panel |
| pnpm | 12.15.0 | https://registry.npmjs.org/pnpm | 2026-10-27 | prerrequisito (§10); campo `packageManager` | gestor del panel |
| react | 19.3.1 | https://registry.npmjs.org/react | 2026-10-27 | §10 Bootstrap (`pnpm install`) | UI |
| react-dom | 19.3.1 (verify before install: igualar a react) | https://registry.npmjs.org/react-dom | 2026-10-27 | §10 Bootstrap (`pnpm install`) | render |
| react-router | 8.5.1 (peer react ≥ 19.2.7, node ≥ 22.22.0) | https://registry.npmjs.org/react-router | 2026-10-27 | §10 Bootstrap (`pnpm install`) | ruteo |
| @tanstack/react-query | 5.105.0 | https://registry.npmjs.org/@tanstack/react-query | 2026-10-27 | §10 Bootstrap (`pnpm install`) | estado de servidor |
| @tanstack/react-table | 9.3.1 | https://registry.npmjs.org/@tanstack/react-table | 2026-10-27 | §10 Bootstrap (`pnpm install`) | tablas densas |
| zod | 4.6.7 | https://registry.npmjs.org/zod | 2026-10-27 | §10 Bootstrap (`pnpm install`) | validacion de formularios |
| react-hook-form | 7.91.0 | https://registry.npmjs.org/react-hook-form | 2026-10-27 | §10 Bootstrap (`pnpm install`) | formularios |
| @hookform/resolvers | UNVERIFIED — verify before install | https://registry.npmjs.org/@hookform/resolvers (no consultado) | — | paso 13 (`pnpm --filter lockus-web add @hookform/resolvers`) | conecta zod con react-hook-form |
| recharts | 3.10.1 | https://registry.npmjs.org/recharts | 2026-10-27 | §10 Bootstrap (`pnpm install`) | graficas de consumo |
| tailwindcss + @tailwindcss/vite | 4.3.3 (ambos) | https://registry.npmjs.org/tailwindcss | 2026-10-27 | §10 Bootstrap (`pnpm install`) | utilidades CSS |
| PostgreSQL (Cloud SQL unica y servicio de CI) | 18.6 | https://docs.cloud.google.com/sql/docs/postgres/db-versions | 2026-10-27 | Terraform (`infra/terraform/sql.tf`, paso 3) · servicio `postgres:18.6` de `ci.yml` (paso 1, contenedor del runner de GitHub, NO Docker local) | base de datos |
| Graph API de Meta | v26.0 | https://developers.facebook.com/docs/graph-api/changelog/versions | 2026-10-27 | variable `META_GRAPH_VERSION` (paso 11) | version de la Cloud API |
| OpenAI (tarifas por 1M de tokens) | ver `finops/rate_cards.json` | https://developers.openai.com/api/docs/pricing | 2026-10-27 | paso 12 (`seed_rate_cards`) | `gpt-6-luna` 0.10/0.01/0.50 (tool-calling NO confirmado) · `gpt-6.1-terra` 1.00/0.05/5.00 · `gpt-6.1-sol` 2.00/0.10/10.00 · `gpt-5.4-mini` 0.75/0.075/4.50 (entrada/cache/salida) |

### Development
| Package | Version | Source (registry URL or track file) | Checked | Installed by | Purpose |
|---|---|---|---|---|---|
| uv | 0.13.6 | https://api.github.com/repos/astral-sh/uv/releases/latest | 2026-10-27 | prerrequisito (§10: `pip install uv==0.13.6`); `[tool.uv] required-version` | gestor Python |
| pytest | 9.2.0 | https://pypi.org/pypi/pytest/json | 2026-10-27 | §10 Bootstrap (`uv sync`) | pruebas |
| pytest-asyncio | 1.4.1 | https://pypi.org/pypi/pytest-asyncio/json | 2026-10-27 | §10 Bootstrap (`uv sync`) | pruebas asincronas del cliente de pruebas (`asyncio_mode = "auto"`) |
| pytest-cov | 7.1.0 | https://pypi.org/pypi/pytest-cov/json | 2026-10-27 | §10 Bootstrap (`uv sync`) | cobertura informativa en CI (`pytest --cov`) |
| ruff | 0.17.3 | https://pypi.org/pypi/ruff/json | 2026-10-27 | §10 Bootstrap (`uv sync`) | lint + format |
| mypy | 2.4.0 | https://pypi.org/pypi/mypy/json | 2026-10-27 | §10 Bootstrap (`uv sync`) | tipos estrictos |
| vite | 8.3.5 | https://registry.npmjs.org/vite | 2026-10-27 | §10 Bootstrap (`pnpm install`) | build y dev server del panel |
| @vitejs/plugin-react | 6.1.2 | https://registry.npmjs.org/@vitejs/plugin-react | 2026-10-27 | §10 Bootstrap (`pnpm install`) | React en Vite |
| typescript | 5.9.3 (NO 7.0.2) | https://registry.npmjs.org/typescript | 2026-10-27 | §10 Bootstrap (`pnpm install`) | tipos |
| vitest | 5.0.5 | https://registry.npmjs.org/vitest | 2026-10-27 | §10 Bootstrap (`pnpm install`) | pruebas del panel |
| @testing-library/react | 16.3.3 | https://registry.npmjs.org/@testing-library/react | 2026-10-27 | §10 Bootstrap (`pnpm install`) | pruebas de componentes |
| @testing-library/dom, @testing-library/jest-dom, jsdom, @types/react, @types/react-dom, @types/node | UNVERIFIED — verify before install (`@testing-library/dom` debe cumplir el peer `^10` de testing-library/react) | registry.npmjs.org (no consultados) | — | paso 13 (`pnpm --filter lockus-web add -D jsdom @testing-library/dom @testing-library/jest-dom @types/react @types/react-dom @types/node`) | entorno de pruebas y tipos de React |
| @playwright/test | 1.64.1 | https://registry.npmjs.org/@playwright/test | 2026-10-27 | §10 Bootstrap (`pnpm install`; navegador con `playwright install chromium`) | E2E |
| @axe-core/playwright | UNVERIFIED — verify before install | https://registry.npmjs.org/@axe-core/playwright (no consultado) | — | paso 15 (`pnpm --filter lockus-web add -D @axe-core/playwright`) | accesibilidad automatizada |
| eslint | 10.13.0 | https://registry.npmjs.org/eslint | 2026-10-27 | §10 Bootstrap (`pnpm install`) | lint del panel |
| typescript-eslint | 8.72.1 | https://registry.npmjs.org/typescript-eslint | 2026-10-27 | §10 Bootstrap (`pnpm install`) | reglas TS |
| openapi-typescript | 7.13.0 (estable; `next` es prerelease) | https://registry.npmjs.org/openapi-typescript | 2026-10-27 | §10 Bootstrap (`pnpm install`) | tipos TS desde OpenAPI |
| Terraform | 1.17.0 | https://releases.hashicorp.com/terraform/ (reporte del researcher) | 2026-10-27 | `scripts/tools_install.sh` (§10 Bootstrap, zip oficial + SHA256 `terraform_1.17.0_SHA256SUMS`); `required_version` en `versions.tf` (paso 3) | IaC |
| hashicorp/google (provider) | 8.9.0 | https://registry.terraform.io/providers/hashicorp/google | 2026-10-27 | paso 3 (`bash scripts/tf.sh init`) | recursos GCP |
| cloud-sql-proxy | v2.26.3 (2026-10-22) | https://api.github.com/repos/GoogleCloudPlatform/cloud-sql-proxy/releases/latest · descarga `https://storage.googleapis.com/cloud-sql-connectors/cloud-sql-proxy/v2.26.3/cloud-sql-proxy.x64.exe` | 2026-10-28 | `scripts/tools_install.sh` (§10 Bootstrap) → `./tools/bin/cloud-sql-proxy.exe` | acceso de desarrollo a Cloud SQL con ADC (`gcloud auth application-default login`) y `roles/cloudsql.client`; flags `--address`, `--port`; checksum del proxy: UNVERIFIED — verify before install |
| hashicorp/random (provider) | UNVERIFIED — verify before install | https://registry.terraform.io/providers/hashicorp/random (no consultado) | — | paso 3 (`terraform init`) | contrasena de la BD (`random_password`) |
| gcloud CLI | ya instalado; version no fijada — UNVERIFIED | https://cloud.google.com/sdk/docs/release-notes (no consultado) | — | prerrequisito (§10) | `gcloud builds submit`, `gcloud run deploy`, `gcloud sql instances patch`; la sintaxis exacta de flags es UNVERIFIED — verify before install (`--help`) |
| Cloud Build / Artifact Registry / Cloud Run (servicios) | sin version | https://docs.cloud.google.com/run/docs/deploying-source-code | 2026-10-28 | scripts `deploy.sh` (paso 4) | construccion de la imagen sin Docker local; capa gratuita y precios UNVERIFIED — validar en la calculadora |
| imagenes `python:3.14-slim-trixie`, `node:24-slim` | tags indicados | https://hub.docker.com (reporte del researcher) | 2026-10-27 | paso 4 (`Dockerfile`) | imagen unica de los 4 servicios |
| `ghcr.io/astral-sh/uv:0.13.6` (imagen) | tag UNVERIFIED — verify before install | https://github.com/astral-sh/uv/pkgs/container/uv (no consultado) | — | paso 4 (`Dockerfile`) | copiar `uv` a la etapa de build |
| actions/checkout · astral-sh/setup-uv · actions/setup-node · pnpm/action-setup · hashicorp/setup-terraform | v7.0.1 · v10.3.2 · v7.1.0 · v6.1.0 · v4.0.1 | https://api.github.com/repos/<owner>/<repo>/releases/latest | 2026-10-27 | paso 1 (`ci.yml`) y paso 17 (`deploy.yml`) | CI/CD |
| google-github-actions/auth · google-github-actions/deploy-cloudrun | v3 · v3 (sin release en > 12 meses; UNVERIFIED — verify before install) | https://github.com/google-github-actions | 2026-10-27 | paso 17 (`deploy.yml`) | Workload Identity y despliegue |

### Deliberately not used
| Rejected | Instead | Why |
|---|---|---|
| `httpx` 0.28.1 | `httpx2` | sin releases desde 2024-12 (STALE); `openai` ya exige `httpx2`. Respaldo SOLO si `httpx2` no expone `ASGITransport`: instalar `httpx==0.28.1` como dependencia de desarrollo y usar `starlette.testclient`, anotandolo en el commit |
| `respx` | transporte falso inyectado (`FakeTransport`) | solo mockea `httpx` |
| `fastapi[standard]` | `fastapi` + `uvicorn` | el extra arrastra `httpx` obsoleto y herramientas que no usamos |
| `psycopg-pool` | pool de SQLAlchemy (`QueuePool`, `max_overflow=0`) | un solo pool por instancia, contado en el presupuesto de conexiones |
| `testcontainers` / Docker local / `docker compose` | instancia Cloud SQL unica (`lockus_test`) via proxy, y servicio `postgres:18.6` del runner en CI | el usuario no puede instalar Docker; Cloud SQL real evita diferencias con produccion |
| `gunicorn` | `uvicorn` directo | una instancia = un proceso; Cloud Run escala por instancias |
| `google-cloud-secret-manager` | secretos montados como variables de entorno en Cloud Run | afirmacion de montaje UNVERIFIED — verify before install; evita una dependencia mas |
| Celery + Redis | cola en Postgres + Pub/Sub push + Scheduler | no hay procesos de larga vida en Cloud Run; Celery no corre en Windows |
| Pooling gestionado de Cloud SQL | presupuesto de conexiones + pool por instancia | requiere Enterprise Plus |
| TypeScript 7.x | 5.9.3 | `typescript-eslint` exige `<6.1.0` y `openapi-typescript` `^5` |
| `python-multipart` | `urllib.parse.parse_qs` sobre el cuerpo crudo | el push de Wialon en formulario se parsea con la libreria estandar, sin dependencia nueva |
| Biome / Prettier | ESLint + reglas de tsc | evita el choque Biome-Tailwind de stack-compatibility; el formato del panel lo cubre la revision y `consistent-type-imports` |
| `itsdangerous` | CSRF y sesiones propios (`secrets`, `hashlib`) | no hace falta firmar cookies |
| Clerk / Auth0 / JWT sin estado | sesiones de servidor propias | revocacion inmediata y reglas de super_admin/break-glass |

---

## 12. Deployment Strategy

### Hosting
- **Cloud Run (4 servicios, una imagen):** `lockus-platform-api`, `lockus-integration-ingress`, `lockus-event-worker`, `lockus-messaging-worker`; el servicio lo elige `LOCKUS_SERVICE`. Escala por servicio con `max_instance_count` y concurrencia **explicitos** (los lee de `infra/connection_budget.json`; el default de un servicio nuevo es UNVERIFIED y nunca se deja implicito). Region: variable `region` con default `us-central1`; `northamerica-south1` (Mexico) solo tras comparar latencia y costo con la calculadora oficial (la clasificacion de precios de esa region es UNVERIFIED).
- **Cloud SQL PostgreSQL 18, edicion Enterprise: UNA sola instancia `lockus-db`** en el proyecto GCP nuevo y aislado, tier `db_tier` (default `db-g1-small`, 50 conexiones; respaldo al custom mas pequeno si PG18 no lo admite en shared-core, `db-custom-1-3840` = 100 conexiones: en ese caso se actualiza `infra/connection_budget.json`), IP publica con redes autorizadas VACIAS (acceso solo por Cloud SQL Auth Proxy con IAM), `deletion_protection = true`, backups automaticos + PITR, HA (`REGIONAL`) solo si `db_high_availability = true` (default `false`, activable sin rediseño), bases `lockus` y `lockus_test`. **Presupuesto de conexiones:** permitido `floor(0.7 × max_connections) − reserva = floor(0.7 × 50) − 10 = 25`; total `Σ max_instances × pool_size_max = 2×3 + 2×3 + 1×3 + 1×3 = 18` ≤ 25; `tests/db/test_connection_budget.py` afirma la propiedad `total ≤ allowed`. `deploy.sh` fija `DB_POOL_SIZE_MAX` de cada servicio con su `pool_size_max`. Conexion de Cloud Run por socket `/cloudsql/<instancia>`; conexion local por el proxy. Apagar la instancia (`db_stop.sh`) tumba todo el sistema.
- **Pub/Sub** (push con OIDC) despierta a los workers; **Cloud Scheduler** invoca los barridos; **Secret Manager** guarda los secretos; **Artifact Registry** la imagen.
- Build: `Dockerfile` multi-etapa (node → panel; python → runtime) construido por **Cloud Build** (`gcloud builds submit --tag`), nunca por Docker local.

### Environments
| Environment | Branch | URL | Database | Third-party mode |
|---|---|---|---|---|
| Local | — | `http://localhost:8000` (API) y `:5173` (panel) | Cloud SQL unica (`lockus`/`lockus_test`) via proxy en 127.0.0.1:54329 | todos los `fake` |
| Cloud (entorno unico) | `main` (lo despliega `scripts/deploy.sh` o el job manual de `deploy.yml`) | `lockus-*` en Cloud Run privado (identity token); dominio propio cuando JOIN/Lockus lo definan | Cloud SQL unica (`lockus`) | `fake` por defecto; Meta/Wialon/OpenAI reales por bandera tras su HUMAN CHECK |
| CI | cualquier PR | n/a | servicio `postgres:18.6` del runner de GitHub (`lockus_test`; contenedor del runner, no Docker local) | todos los `fake` |
| (no existen staging ni produccion) | — | — | — | — |


### CI/CD
`ci.yml` (en cada push/PR; usa el servicio `postgres:18.6` del runner, no Docker local; el Verify local contra la Cloud SQL unica y el CI contra ese servicio son dos fuentes equivalentes de `lockus_test`; `DATABASE_URL`/`TEST_DATABASE_URL` se parametrizan por contexto): checkout → `setup-uv` → `uv sync --frozen` → `uv run ruff check .` → `uv run ruff format --check .` → `uv run mypy src` → `uv run pytest --cov` → `pnpm install --frozen-lockfile` → `pnpm web:lint` → `pnpm web:typecheck` → `pnpm web:test`. Los pasos del panel solo corren si existe `frontend/src/main.tsx` (condicion a nivel de paso). `deploy.yml` (`workflow_dispatch` con aprobacion manual en un entorno protegido de GitHub): Workload Identity (`google-github-actions/auth`, sin llaves JSON) → `bash scripts/deploy.sh` (`gcloud builds submit` + `gcloud run deploy` por servicio) → humo `GET /readyz`; las migraciones corren antes en el mismo job. El despliegue tambien puede hacerse desde el equipo del desarrollador con `scripts/deploy.sh`.

### Release and rollback
Cada despliegue crea una revision de Cloud Run; el rollback es mover el 100 % del trafico a la revision anterior (segundos). Las migraciones se ejecutan como paso de release **antes** del trafico nuevo y siguen expand-then-contract (jamas destructivas junto con el codigo que las necesita). Datos: PITR de Cloud SQL. El kill switch (`PUT /settings/kill-switch`) pausa los envios sin desplegar.

### Domain, DNS, TLS
Cloud Run provee TLS gestionado. Dominio propio: mapeo de dominio de Cloud Run (CNAME a `ghs.googlehosted.com`) cuando JOIN/Lockus definan el subdominio; la URL publica de los webhooks (`/webhooks/wialon/{id}` y `/webhooks/meta`) sale de `PUBLIC_BASE_URL`. Hasta entonces se usa la URL `*.run.app`.

---

## 13. Testing Strategy

| Layer | Framework | What it covers | Where | Runs |
|---|---|---|---|---|
| Unit | pytest | funciones puras: backoff, maquina de estados, mascara de telefono, calculo de costo, autorizacion, parser de eventos | `tests/**` | cada commit |
| Integration | pytest + Postgres real (`lockus_test`) | rutas API con `httpx2.ASGITransport`, cola `SKIP LOCKED`, constraints (CHECK/EXCLUDE/FK/triggers), aislamiento por tenant, motor de reglas, worker de mensajeria con fakes | `tests/db`, `auth`, `clients`, `queue`, `wialon`, `events`, `messaging`, `finops`, `ai`, `web_api`, `resilience`, `infra` | cada commit |
| Panel unit | Vitest + Testing Library (jsdom) | contraste de tokens, guardia de rutas, tres estados, formularios, enmascarado | `frontend/tests/**` | cada commit |
| E2E | Playwright + `@axe-core/playwright` | flujos criticos y accesibilidad sobre `lockus serve` con fakes | `frontend/tests/e2e/**` | pre-despliegue y gate §20.1 (no en CI) |
| Carga / resiliencia | `lockus load-test` y simulacros con fallos inyectados | ack del webhook p95 < 500 ms, caidas de BD/Meta/Wialon/OpenAI | `tests/resilience`, `src/lockus/ops/` | paso 18 y antes de habilitar proveedores reales |

**CI.** `ci.yml` ejecuta exactamente la lista de §12 (`uv sync --frozen` → ruff check → ruff format --check → mypy → `pytest --cov` → `pnpm install --frozen-lockfile` → `web:lint` → `web:typecheck` → `web:test`); migraciones, E2E, humo en Cloud Run y carga son del gate de §20.1.

### Critical flows to cover E2E
1. Login de `admin` → Clientes → Consumo → descarga de CSV (sin costos).
2. Un evento de Wialon (fixture) → regla → mensaje `queued`→`sent` con el proveedor fake, visible en `/mensajes` (cubierto a nivel de integracion en `tests/events` y `tests/messaging`).
3. Un contacto sin grant pregunta por una unidad ajena → respuesta de negacion y `ai_tool_executions.authorized = false` (pruebas negativas del paso 16).

### Test data
`tests/conftest.py` fuerza el entorno de pruebas (fakes, `lockus_test`) y ofrece `migrated_database` (recrea el esquema `public` de `lockus_test` y aplica `alembic upgrade head` una vez por sesion; se niega si el nombre no termina en `_test`) y `clean_db` (TRUNCATE de todas las tablas salvo `alembic_version` antes de cada prueba). Las fixtures de factorias viven en `tests/support/`. Las pruebas no comparten estado mutable ni dependen del orden. Servicio provisionado: la instancia Cloud SQL unica (Terraform, paso 3) via `bash scripts/proxy_up.sh` con `TEST_DATABASE_URL` en `.env`, o el servicio postgres de CI; las pruebas NUNCA usan la base `lockus` (datos de la aplicacion) ni la BD antigua del borrador: solo `lockus_test`.

### What is deliberately not tested
Llamadas reales a Meta, Wialon u OpenAI (HUMAN CHECK en §20.1: no hay credenciales en CI); `terraform validate/plan` y despliegues reales a GCP (gate manual); rendimiento visual/pixeles del panel; correccion de las fixtures de Wialon frente a la API real (son sinteticas hasta el spike); carga sostenida de 10× (solo el modelo de costos).

---

## 14. Security & Secrets

| Concern | Control | Implemented in |
|---|---|---|
| Secret storage | Secret Manager (montado como variables de entorno); `.env` local ignorado; ningun secreto en repo, logs ni BD (`secret_ref` es el NOMBRE de una variable) | `core/config.py`, Terraform, `.gitignore` |
| Secret rotation | Procedimiento en `docs/RUNBOOKS.md`: nueva version en Secret Manager → redeploy; rotar de inmediato `META_*`, `WIALON_*` y `OPENAI_API_KEY` si `credential_whatsapp.env` o un `.env` se compartio; cadencia minima trimestral | `docs/RUNBOOKS.md` (paso 18) |
| Input validation | Pydantic v2 en cada ruta; `zod` en formularios; telefono E.164; tamaño maximo de webhook 1 MB | `api/v1/*`, `frontend/src/features/**` |
| Output encoding / XSS | React escapa por defecto; sin `dangerouslySetInnerHTML`; CSP estricta | `frontend/`, cabeceras en `services/app_factory.py` |
| SQL injection | solo consultas parametrizadas (SQLAlchemy/psycopg); sin SQL por concatenacion | `db/`, `queue/claim.py` |
| AuthN / AuthZ | §8: servidor en cada peticion, RBAC por dependencia, aislamiento por tenant en 3 capas | `security/`, `api/deps.py` |
| CSRF | doble envio (`lockus_csrf` + `X-CSRF-Token`) verificado contra `csrf_hash` de la sesion; `SameSite=Lax` | `security/csrf.py` |
| Rate limiting / abuse | throttling de login (5 fallos/15 min por email; 20 por IP) → 429; `max_instance_count` y concurrencia acotadas | `security/throttle.py`, Terraform |
| Webhook verification | Meta: HMAC-SHA256 del cuerpo crudo + `compare_digest` + dedupe por `wamid`; Wialon: clave compartida en tiempo constante + dedupe por hash; internos: OIDC | `messaging/signature.py`, `services/ingress.py`, `queue/internal_auth.py` |
| Dependency audit | `uv lock --check` / `pnpm install --frozen-lockfile` en CI; alertas de Dependabot activadas en el repositorio y `pnpm audit` revisado antes de habilitar proveedores reales (HUMAN CHECK) | CI, §20.1 |
| Security headers | `Content-Security-Policy: default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'` · `Strict-Transport-Security: max-age=31536000; includeSubDomains` · `X-Content-Type-Options: nosniff` · `Referrer-Policy: same-origin` | middleware en `services/app_factory.py` (paso 2; HSTS solo si `ENVIRONMENT=cloud`) |
| PII handling | Se guardan telefonos E.164, nombres y cuerpos de mensajes (12 meses) y payloads crudos (90 dias); gps_events 24 meses; `viewer` ve telefonos enmascarados; `super_admin` sin contenido salvo break-glass; borrado por retencion | `db/`, `ops/retention.py` |
| Logging hygiene | logs JSON sin secretos ni cuerpos; telefonos con `mask_phone` (`+52xxxxxxx5678`); `redact_secrets` para `token`/`secret`/`password`/`authorization`/`api_key` | `core/logging.py` |

**Hard rules**
- Ningun secreto se commitea, se imprime en un log, se envia a Sentry o se embebe en el bundle del panel. `credential_whatsapp.env` es intocable para el constructor.
- Toda autorizacion corre antes del trabajo, no despues. El tenant jamas viene del cliente.
- Los webhooks se verifican (firma o clave) ANTES de parsear su cuerpo como confiable.
- La IA es de solo lectura, deny-by-default, y cada llamada a herramienta queda auditada.

**Regimen.** Datos personales de contacto (telefonos, nombres) y ubicacion de vehiculos de clientes: aplica la Ley Federal de Proteccion de Datos Personales en Posesion de los Particulares (Mexico). Obligaciones para esta construccion: consentimiento previo y demostrable para escribir por WhatsApp (`consent_records`), derecho de oposicion atendido con `opt_out` inmediato, acceso a ubicacion solo para quien el cliente autorizo (`unit_access_grants`), retencion acotada y aviso de privacidad (documento legal fuera del alcance del build, listado en §20.1). No hay datos de salud, financieros ni de menores.

---

## 15. Accessibility

**Target: WCAG 2.2 Level AA**, en los criterios de aceptacion de los pasos 13–15 y no en un backlog.

### Baseline requirements
| Requirement | Rule |
|---|---|
| Semantic HTML | `header`/`nav`/`main`; un `h1` por pagina; `table` real para tablas; `lang="es-MX"` |
| Keyboard | todo operable por teclado; orden logico; sin trampas; enlace "Saltar al contenido" |
| Focus visible | `:focus-visible` 2 px con offset 2 usando `--focus-ring` (`--focus-ring-on-navy` en la barra navy), ≥ 3:1 |
| Contrast | texto 4.5:1 y limites de componente 3:1: validado por `tests/contrast.test.ts` (§7) |
| Forms | etiqueta programatica por input; errores como texto asociado (`aria-describedby`); no solo color |
| Images | el logo tiene `alt="LOCKUS"`; decorativas `alt=""` |
| Motion | `prefers-reduced-motion: reduce` anula transiciones (tokens) |
| Zoom / reflow | utilizable a 200 % y a 360 px sin scroll horizontal de pagina |
| Live regions | estados de carga `role="status"`, errores `role="alert"` |

### WCAG 2.2 additions — the ones most often missed
| SC | Requirement |
|---|---|
| 2.4.11 Focus Not Obscured | el encabezado fijo no tapa el elemento enfocado (`scroll-padding-top`) |
| 2.5.7 Dragging Movements | no hay arrastre; las tablas se reordenan con botones |
| 2.5.8 Target Size | objetivos ≥ 24×24 px |
| 3.3.7 Redundant Entry | formularios multi-paso conservan lo ya ingresado |
| 3.3.8 Accessible Authentication | el login admite gestores de contrasenas y pegar; sin pruebas cognitivas |

### Verification
```bash
pnpm --filter lockus-web e2e    # expect: exit 0 — incluye tests/e2e/a11y.spec.ts con @axe-core/playwright: 0 violaciones en Login, Clientes y Consumo
```
La automatizacion detecta ~1/3 de los problemas: antes de habilitar proveedores reales se hace (HUMAN CHECK) un recorrido solo con teclado de los flujos criticos, una pasada con lector de pantalla del flujo de clientes y una de zoom al 200 % a 360 px.

---

## 16. Observability & Cost

### Instrumentation
| Signal | Tool | What it captures | Who looks at it |
|---|---|---|---|
| Errors | Sentry (opcional por `SENTRY_DSN`) | excepciones no controladas con `release` y `request_id`, sin PII | JOIN DATA |
| Logs | structlog JSON → Cloud Logging | una linea por evento con `request_id`, `service`, `tenant_id`; metricas basadas en logs | JOIN DATA |
| Metrics | metricas basadas en logs + panel Salud | latencia de ack del webhook, edad de la cola, `dead`/DLQ, mensajes por estado | JOIN DATA (alertas), Lockus (Resumen) |
| Uptime | Cloud Monitoring uptime check a `/readyz` de `platform-api` e `integration-ingress` cada 1 min | disponibilidad | JOIN DATA |

### The metrics that matter for this project
| Metric | Target | Alert at |
|---|---|---|
| Ack del webhook (p95) | < 500 ms | > 500 ms durante 5 min |
| Evento → enviado (p95) | < 30 s | > 60 s durante 10 min |
| Filas `dead` en outbox/inbox o mensajes en DLQ | 0 | ≥ 1 |
| Silencio de Wialon (sin eventos de una integracion activa) | < `SILENCE_ALERT_MINUTES` (30) | ≥ 30 min |
| Tasa de 5xx por servicio | < 1 % | > 2 % durante 5 min |
| Consumo contra presupuesto (customer/tenant/plataforma) | < 80 % del tope | ≥ 80 % (alerta) y 100 % (bloqueo) |

### Health check
`/healthz` (liveness): proceso vivo, sin tocar BD. `/readyz`: `select 1` en Postgres con timeout de 2 s (paso 2), `alembic_version` igual al head del codigo (paso 5) y existencia de la particion del mes siguiente de las tablas particionadas (paso 10, `partition_missing`); responde 503 problem+json con el motivo. Lo consultan los uptime checks y el healthcheck de Cloud Run.

### Cost model
Todo GCP es **indicativo — validar en la calculadora oficial**; las tarifas de WhatsApp Mexico estan **pendientes** (no se inventan; el super_admin carga el CSV oficial de Meta). Escenarios del borrador: 0,1× = 112500, 1× = 1125000, 10× = 11250000 mensajes al mes (estimado ilustrativo). Supuestos de IA (ilustrativos, a validar con datos reales): 2000 / 20000 / 200000 consultas al mes; por consulta 3000 tokens de entrada no cacheados, 1000 cacheados y 400 de salida, con `gpt-6.1-terra` (1.00 / 0.05 / 5.00 USD por 1M): `(3000×1.00 + 1000×0.05 + 400×5.00) / 1 000 000 = 0.00505` USD por consulta.

| Service | Free tier | Cost at 1× (v1) | Cost at 10× | Cliff to watch |
|---|---|---|---|---|
| WhatsApp (Meta) | 1000 mensajes de servicio gratis/mes por numero; desde 2026-10-01 los de servicio sobre el free tier se cobran | 1125000 mensajes × tarifa por categoria MX — **pendiente (tarifa oficial MX)** | 11250000 × tarifa — **pendiente** | Meta cambia tarifas solo 1-ene/1-abr/1-jul/1-oct; el cobro es por mensaje entregado; la categoria `marketing` es la mas cara |
| OpenAI | n/a | **101.00 USD** (20000 consultas × 0.00505) | **1010.00 USD** | modelo elegido (`gpt-6.1-sol` duplica el precio); tokens de salida (5.00 por 1M en terra) |
| Cloud SQL unica (`db_tier` = `db-g1-small` por defecto, sin HA) | n/a | UNVERIFIED — validar en la calculadora (cobra computo mientras esta encendida; apagada sigue cobrando almacenamiento e IP publica; una sola linea de costo, no hay linea de produccion) | no escala con el volumen | olvidarla encendida antes del lanzamiento: `bash scripts/db_stop.sh` (tumba todo el sistema) |
| Cloud Run (request-based, us-central1) | 180k vCPU-s, 360k GiB-s, 2M peticiones/mes (UNVERIFIED) | dentro o cerca del free tier — indicativo | validar con la calculadora | instancias minimas > 0 y concurrencia baja |
| Pub/Sub, Scheduler, Secret Manager, Logging | sin cifras verificadas | validar en la calculadora | validar | volumen de logs (retencion de 30 dias por defecto) |

**Estimated monthly cost at launch: no hay total honesto todavia.** La partida dominante (WhatsApp) depende de la tarifa oficial de Mexico que debe cargarse (HUMAN CHECK); las otras dos medibles son OpenAI ≈ 101 USD (supuestos arriba) y Cloud SQL ≈ 49 USD indicativo. La palanca mas barata sobre la partida variable es el modelo de IA (`gpt-6-luna` cuesta una decima parte, sujeto a confirmar tool-calling) y, en WhatsApp, evitar plantillas `marketing`. Escalan superlinealmente: nada (todo es lineal en mensajes/consultas), pero el costo de WhatsApp puede dominar rapidamente y por eso existen presupuestos con bloqueo por cliente y el kill switch. `docs/COSTOS.md` (paso 18) contiene el modelo completo con formulas; sus cifras de IA salen de `lockus cost-model`.

---

## 17. Model Routing

El proyecto llama a un LLM en tiempo de ejecucion: un agente de OpenAI de solo lectura. Los IDs de modelo viven EXCLUSIVAMENTE en configuracion (`OPENAI_MODEL`) y en datos (`rate_cards`); esta tabla los nombra solo como valores sugeridos, verificados el 2026-10-27 (tarifas en §11). Como el proveedor es OpenAI, no aplica la skill `claude-api`; los parametros de la Responses API se confirman contra la documentacion del SDK pinneado antes de escribir `OpenAIResponsesClient`.

### Routing table
| Task in this product | Model tier | Why this tier | Fallback |
|---|---|---|---|
| Responder consultas de unidades con herramientas de solo lectura | `gpt-6.1-terra` (valor por defecto sugerido en `.env.example`) | equilibrio costo/capacidad con tool-calling; 5.00 USD por 1M de salida | `gpt-6.1-sol` si la calidad no alcanza; derivacion humana ante fallos |
| Alternativa economica | `gpt-6-luna` | una decima parte del costo, pero **tool-calling NO confirmado**: usar solo tras una prueba | `gpt-6.1-terra` |
| Respaldo estable | `gpt-5.4-mini` | modelo conocido de menor costo | `gpt-6.1-terra` |

El cambio de modelo es un cambio de variable de entorno y de `rate_cards`, sin despliegue de codigo.

### Prompt and context strategy
El prompt del sistema vive en `src/lockus/ai/prompts/system_v1.md` (versionado; cambios = nuevo archivo `system_v2.md` y variable de version). Define: idioma es-MX, tono breve, SOLO usar herramientas, nunca inventar posiciones, siempre mencionar la antiguedad del dato cuando `stale`, negarse a datos de otras unidades y derivar a un humano cuando no pueda. Sin RAG. Cada turno es independiente (sin `store`): se envia el mensaje entrante y los ultimos 6 mensajes de la conversacion. El prefijo estable (instrucciones + definiciones de herramientas) va primero para aprovechar el cache de entrada del proveedor (mecanismo exacto UNVERIFIED).

### Cost controls
Tope diario por cliente (`budgets` con metrica `ai_cost_usd`, o `AI_DAILY_USD_CAP_DEFAULT`); al alcanzarlo no se llama al modelo y se responde la derivacion humana (`ai_runs.status='blocked_by_budget'`). Tope de iteraciones (`AI_MAX_TOOL_ITERATIONS`=4), timeout (`AI_TIMEOUT_SECONDS`=20) y `usage_events` por llamada con costo desde `rate_cards`. El gasto IA por cliente aparece en el panel de super_admin (Costos de plataforma) y se cubre en §16.

### Failure handling
Timeout, error de API o exceso de iteraciones → mensaje fijo `En este momento no puedo consultar tu unidad. Te paso con una persona del equipo.` y `conversations.needs_human = true`; sin reintentos dentro de la peticion del usuario (un reintento solo si el error es transitorio y queda tiempo, maximo uno). Una respuesta truncada o vacia se trata como fallo. Un rechazo del modelo se registra y se deriva.

### Evaluation
`tests/ai/test_agent_loop.py` y `tests/ai/test_authorization_negative.py` ejecutan un conjunto fijo de escenarios con `FakeAIClient` (consulta autorizada, seis casos negados, dato antiguo, tope de gasto, timeout, exceso de iteraciones) antes de cualquier cambio de prompt o modelo; el HUMAN CHECK de OpenAI repite los escenarios autorizado/negado contra el modelo real con el numero de pruebas.

---

## 18. Skills to Use During Build

Ninguna es dependencia dura: si falta una, el constructor sigue con la guia de este blueprint, anota el respaldo en una linea y continua. Las que se activan solas se nombran en prosa (sin barra).

| Skill | Build steps | Why | Install |
|---|---|---|---|
| ui-ux-pro-max (se activa sola) | 13, 14, 15 | Verifica paleta, escala tipografica y estilo de componentes contra los tokens de §7 | `/plugin marketplace add nextlevelbuilder/ui-ux-pro-max-skill` luego `/plugin install ui-ux-pro-max@ui-ux-pro-max-skill` |
| frontend-design (se activa sola) | 13, 14, 15 | UI de produccion coherente con el estilo utilitario/denso | `/plugin marketplace add anthropics/skills` luego `/plugin install example-skills@anthropic-agent-skills` |
| playwright-cli (se activa sola) | 15 | Escribir y depurar los E2E y la prueba de accesibilidad | `npm install -g @playwright/cli@latest` luego `playwright-cli install --skills` |
| emil-design-eng (se activa sola) | 13, 14 | Transiciones ≤ 150 ms y respeto de `prefers-reduced-motion` | `npx skills@latest add emilkowalski/skills` |

---

## 19. Agent Workspace

El proyecto destino se entrega con su propia configuracion de agente. **El esqueleto ya esta en la raiz del proyecto** (no hay carpeta `workspace/` ni copia que hacer): cada artefacto de esta seccion es un archivo real de la raiz, y los bloques de abajo son el contenido de esos archivos tal como estan.

```
<raiz del proyecto>/
├── CLAUDE.md                    # §19.1
├── AGENTS.md                    # §19.2
├── <configs que los gates necesitan>   # §19.6 — ver la tabla de esa subseccion
└── .claude/
    ├── settings.json            # §19.3
    ├── skills/<name>/SKILL.md   # §19.4
    └── rules/<name>.md          # §19.5
```

**Los archivos de la raiz no se sobrescriben desde el bundle.** El bundle (`blueprints/lockus-platform/`) solo guarda `blueprint.md`, `tasks.json` y `epics/`; `pyproject.toml`, `package.json`, `uv.lock`, `pnpm-lock.yaml` y cualquier archivo que un paso ya haya editado son del proyecto. Los archivos de esta seccion cumplen los gates del propio proyecto: Python formateado con ruff (comillas dobles, 100 columnas), JSON/TOML/YAML con 2 espacios; ningun archivo usa `.claude/commands/` (nunca se emite: un constructor autonomo no teclea comandos; los flujos repetibles son skills).

### 19.1 `CLAUDE.md`

El archivo `CLAUDE.md` de la raiz es identico al bloque siguiente (menos de 200 lineas).

````markdown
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
| Smoke de un servicio | `uv run lockus smoke --service platform-api` |
| Typecheck | `uv run mypy src` · `pnpm web:typecheck` |
| Lint / format | `uv run ruff check .` · `uv run ruff format --check .` (arreglar: `uv run ruff format .`) · `pnpm web:lint` |
| Unit/integration | `uv run pytest` · un archivo: `uv run pytest tests/path/test_x.py` · panel: `pnpm web:test` |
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

**Request path (conversacion).** Meta → `/webhooks/meta` → `inbox_events` → `messaging/inbound.py` → `ai/gateway.py` → herramientas de solo lectura tras `ai/authorize.py` (deny-by-default) → respuesta en ventana de 24 h.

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

- Tipografia: `system-ui, -apple-system, "Segoe UI", Roboto, sans-serif`; mono `ui-monospace, "SFMono-Regular", Consolas, monospace` para IDs y telefonos. Escala 12/14/16/20/24/32; 14 px en tablas, 16 px en formularios.
- Espaciado base 4 px (4, 8, 12, 16, 24, 32); radios 4 y 8 px; sombras minimas; movimiento ≤ 150 ms y respeta `prefers-reduced-motion`.
- Accesibilidad WCAG 2.2 AA: foco visible 2 px con offset 2, teclado completo, objetivos ≥ 24 px, estados de carga/vacio/error en cada lista.
- Idioma de la UI: es-MX.

## Environment

Todas las variables estan en `.env.example` (se copia a `.env`, ignorado por git). **No hay Docker**: todo se construye en Windows/Git Bash sin admin y se prueba y despliega contra un proyecto GCP NUEVO y aislado, que es el UNICO entorno (BD Cloud SQL via Auth Proxy en 127.0.0.1:54329, bases `lockus` y `lockus_test`; `tools/` y `.env` estan ignorados; la contrasena de la BD solo vive en Secret Manager y en tu `.env`). Argumentos de programas nativos SIN `/` inicial (Git Bash los reescribe). Local y pruebas usan SIEMPRE fakes (`WHATSAPP_PROVIDER=fake`, `AI_PROVIDER=fake`, `WIALON_MODE=fake`, `PUBSUB_MODE=fake`). Los secretos reales (Meta, Wialon, OpenAI) solo existen en Secret Manager.

**`credential_whatsapp.env`** esta en la raiz y puede contener credenciales de Meta: **no lo leas, no lo imprimas, no lo copies** (esta ignorado por git y denegado en `.claude/settings.json`). Una persona debe pasar esos valores a Secret Manager o a un `.env` local no versionado, y rotarlos si alguna vez se compartieron.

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
2. Nunca encolar un mensaje sin consentimiento `opt_in` vigente, y nunca enviar a un numero real en modo prueba si no esta en `test_numbers`.
3. `authorize_unit_access` es deny-by-default y toda herramienta de IA es de solo lectura; ninguna herramienta escribe en Wialon ni en BD de negocio.
4. Nunca editar una migracion ya aplicada ni crear tablas fuera de Alembic; `audit_log` es append-only.
5. Nunca poner un ID de modelo de IA ni una tarifa en codigo: vienen de configuracion y `rate_cards`.
6. Nunca marcar una tarea como hecha con un comando de verificacion fallando; no editar comandos `verify`.
7. Las pruebas solo corren contra bases `*_test` y nunca se ejecuta nada destructivo contra `lockus`; apagar la BD (`bash scripts/db_stop.sh`) tumba todo el sistema: solo antes del lanzamiento; nunca ejecutes scripts destructivos contra la base `lockus`.
8. Lo que esta en Non-Goals (CFDI, 2FA/SSO, temas por cliente, escrituras a Wialon, app movil) no se construye. La base de conocimiento (busqueda full-text, sin embeddings) se reabrio por decision del usuario y se construye en el paso 19.
````

### 19.2 `AGENTS.md`

````markdown
# Lockus Platform — instrucciones para agentes

Plataforma multi-tenant (JOIN DATA SOLUTIONS → LOCKUS): Wialon → reglas → WhatsApp → agente IA de solo lectura, con panel web.

## Commands

| Task | Command |
|---|---|
| Install | `uv sync` · `pnpm install` |
| BD unica (Cloud SQL via proxy) | `bash scripts/proxy_up.sh` |
| Desplegar y probar (entorno unico) | `bash scripts/deploy.sh` · `bash scripts/smoke_cloud.sh` |
| API dev | `uv run lockus serve --service platform-api --port 8000` |
| Panel dev | `pnpm web:dev` |
| Typecheck | `uv run mypy src` · `pnpm web:typecheck` |
| Lint | `uv run ruff check .` · `uv run ruff format --check .` · `pnpm web:lint` |
| Tests | `uv run pytest` · `pnpm web:test` · E2E `pnpm web:e2e` |
| Migrar | `uv run alembic upgrade head` · `uv run alembic check` |

Gate: ruff + mypy + `uv run pytest` y, desde el paso 13, `pnpm web:lint && pnpm web:typecheck && pnpm web:test` (la mitad del panel aplica desde el paso 13).

## Non-negotiable

1. Nunca commitear ni leer secretos: `.env` y `credential_whatsapp.env` estan prohibidos.
2. Sin consentimiento `opt_in` vigente no se encola ningun mensaje.
3. La IA solo lee; `authorize_unit_access` es deny-by-default; no se escribe en Wialon.
4. El esquema solo cambia con migraciones Alembic nuevas; `audit_log` es append-only.
5. Ningun ID de modelo ni tarifa en codigo (configuracion y `rate_cards`).
6. No marcar nada como hecho con un comando de verificacion fallando.

Arquitectura completa, capas, tokens de diseno y reglas por area: ver `CLAUDE.md` en este directorio.
````

### 19.3 `.claude/settings.json`

Pre-aprueba cada comando exacto de los bloques `Verify` de §9 y del gate de §20.1. **Una regla coincide con cada subcomando por separado**: cada linea se partio por `&&`, `||`, `;`, `|` y dentro de `$( )`; cada subcomando tiene su entrada exacta `Bash(...)`, salvo los de solo lectura integrados (`grep`, `git ls-files`, `git rev-parse`…) y `test` (cubierto por `Bash(test:*)`; las asignaciones `status=0` no son comandos). No hay interpretes desnudos, herramientas de red ni `sh -c`. Los `deny` desalientan, no imponen: `credential_whatsapp.env` queda ademas fuera de cualquier comando del proyecto (el aislamiento real es el sandbox).

````json
{
  "permissions": {
    "allow": [
      "Bash(uv run lockus --version)",
      "Bash(uv run pytest tests/test_toolchain.py)",
      "Bash(uv run ruff check .)",
      "Bash(uv run ruff format --check .)",
      "Bash(uv run mypy src)",
      "Bash(pnpm --filter lockus-web exec tsc --version)",
      "Bash(./tools/bin/terraform.exe version)",
      "Bash(./tools/bin/cloud-sql-proxy.exe --version)",
      "Bash(uv run lockus smoke --service platform-api)",
      "Bash(uv run lockus smoke --service integration-ingress)",
      "Bash(uv run lockus smoke --service event-worker)",
      "Bash(uv run lockus smoke --service messaging-worker)",
      "Bash(uv run pytest tests/test_app_factory.py)",
      "Bash(bash scripts/tf.sh init)",
      "Bash(bash scripts/tf.sh fmt)",
      "Bash(bash scripts/tf.sh validate)",
      "Bash(uv run pytest tests/infra/test_terraform_static.py)",
      "Bash(uv run pytest tests/infra/test_scripts_static.py)",
      "Bash(bash scripts/tf.sh apply)",
      "Bash(bash scripts/tf.sh output)",
      "Bash(bash scripts/proxy_up.sh)",
      "Bash(uv run pytest tests/infra/test_db_reachable.py)",
      "Bash(uv run pytest tests/infra/test_dockerfile_static.py)",
      "Bash(bash scripts/deploy.sh)",
      "Bash(bash scripts/smoke_cloud.sh)",
      "Bash(uv run alembic upgrade head)",
      "Bash(uv run alembic check)",
      "Bash(uv run pytest tests/db)",
      "Bash(uv run pytest tests/auth)",
      "Bash(uv run lockus --help)",
      "Bash(uv run pytest)",
      "Bash(uv run pytest tests/clients)",
      "Bash(uv run pytest tests/queue)",
      "Bash(uv run pytest tests/wialon)",
      "Bash(uv run lockus wialon-spike --help)",
      "Bash(uv run lockus ensure-partitions --months-ahead 3)",
      "Bash(uv run pytest tests/events)",
      "Bash(uv run pytest tests/messaging)",
      "Bash(uv run pytest tests/finops)",
      "Bash(pnpm install)",
      "Bash(uv run lockus export-openapi --out frontend/openapi.json)",
      "Bash(pnpm --filter lockus-web gen:api)",
      "Bash(pnpm --filter lockus-web typecheck)",
      "Bash(pnpm --filter lockus-web lint)",
      "Bash(pnpm --filter lockus-web test)",
      "Bash(pnpm --filter lockus-web build)",
      "Bash(uv run lockus smoke --service platform-api --get clientes --expect '<div id=\"root\">')",
      "Bash(uv run pytest tests/test_static_mount.py)",
      "Bash(bash scripts/smoke_cloud.sh panel)",
      "Bash(uv run pytest tests/web_api)",
      "Bash(uv run lockus seed-reference)",
      "Bash(uv run lockus seed-dev --reset)",
      "Bash(pnpm --filter lockus-web e2e)",
      "Bash(uv run pytest tests/ai)",
      "Bash(uv run pytest tests/infra)",
      "Bash(uv run pytest tests/resilience)",
      "Bash(uv run lockus load-test --requests 300 --concurrency 20)",
      "Bash(uv run lockus cost-model --scenario 0.1x)",
      "Bash(uv run lockus cost-model --scenario 1x)",
      "Bash(uv run lockus cost-model --scenario 10x)",
      "Bash(cp .env.example .env)",
      "Bash(uv sync --frozen)",
      "Bash(pnpm install --frozen-lockfile)",
      "Bash(test:*)",
      "Bash(git add:*)",
      "Bash(git commit:*)",
      "Bash(git tag:*)",
      "Bash(uv run pytest:*)",
      "Bash(uv run ruff check:*)",
      "Bash(uv run ruff format:*)",
      "Bash(uv run mypy:*)",
      "Bash(pnpm web:lint)",
      "Bash(pnpm web:typecheck)",
      "Bash(pnpm web:test)",
      "Bash(pnpm web:build)",
      "Bash(pnpm web:e2e)",
      "Bash(pnpm web:types)",
      "Bash(uv run alembic revision:*)",
      "Bash(uv run alembic upgrade:*)",
      "Bash(uv run lockus serve:*)",
      "Bash(uv run lockus smoke:*)",
      "Bash(git grep:*)",
      "Bash(bash scripts/tools_install.sh)",
      "Bash(bash scripts/proxy_down.sh)",
      "Bash(bash scripts/db_start.sh)",
      "Bash(bash scripts/db_stop.sh)",
      "Bash(bash scripts/tf.sh plan)",
      "Bash(gcloud builds submit:*)",
      "Bash(gcloud run deploy:*)",
      "Bash(gcloud run services describe:*)",
      "Bash(gcloud sql instances patch:*)",
      "Bash(gcloud auth print-identity-token)",
      "Bash(gcloud config get-value:*)",
      "Bash(gcloud auth application-default print-access-token)",
      "Bash(pnpm --filter lockus-web dev)",
      "Bash(pnpm --filter lockus-web add -D jsdom @testing-library/dom @testing-library/jest-dom @types/react @types/react-dom @types/node)",
      "Bash(pnpm --filter lockus-web add @hookform/resolvers)",
      "Bash(pnpm --filter lockus-web add -D @axe-core/playwright)"
    ],
    "deny": [
      "Read(./.env)",
      "Read(./.env.local)",
      "Read(./.env.production)",
      "Read(./credential_whatsapp.env)",
      "Read(./**/*.env)",
      "Bash(git push:*)",
      "Bash(rm -rf:*)",
      "Bash(./tools/bin/terraform.exe -chdir=infra/terraform destroy:*)",
      "Bash(gcloud projects delete:*)",
      "Bash(gcloud sql instances delete:*)",
      "Bash(gcloud run services delete:*)",
      "Bash(gcloud secrets versions destroy:*)"
    ]
  }
}
````

### 19.4 Project skills — `.claude/skills/<name>/SKILL.md`

| Skill | Triggers on | What it automates |
|---|---|---|
| `add-migration` | "agregar una tabla", "nueva migracion", cambio en `db/models` | modelo → `alembic revision --autogenerate` → ajustes en la revision nueva → `upgrade` ×2 → `alembic check` |
| `add-alembic-partition` | "particionar", "falta la particion del mes" | revision a mano de tablas particionadas + `ensure_partitions` |
| `run-checks` | "corre las pruebas", "verifica", "gate" | el gate completo de backend, panel y migraciones |

````markdown
---
name: add-migration
description: Crea una migracion Alembic nueva para un cambio de esquema de Lockus (tabla, columna, indice, trigger). Usar cuando el usuario pida "agregar una tabla", "cambiar el esquema", "nueva migracion" o cuando un modelo en src/lockus/db/models cambie.
---

# Agregar una migracion

## When to use
Cada cambio de esquema. Alembic es la unica fuente del esquema: nunca `create_all`, nunca SQL suelto contra la BD.

## Steps
1. Edita o crea el modelo en `src/lockus/db/models/` (tipos `Mapped[...]`, `tenant_id` en tablas de negocio, FK compuestas `(tenant_id, id)`, CHECKs con nombre).
2. Levanta el proxy a la BD: `bash scripts/proxy_up.sh`.
3. Genera la revision con la herramienta (ella pone el nombre del archivo; no lo inventes): `uv run alembic revision --autogenerate -m "describe el cambio"`.
4. Edita SOLO la revision recien creada: triggers, extensiones, particiones, EXCLUDE y partial indexes que el autogenerate no emite. El hook de `alembic.ini` la pasa por ruff.
5. Aplica dos veces: `uv run alembic upgrade head` (la segunda no debe cambiar nada).
6. Comprueba que no hay deriva: `uv run alembic check`.
7. Añade o actualiza la prueba de esquema en `tests/db/` o en la carpeta del dominio.

## Verify
```bash
uv run alembic upgrade head   # expect: exit 0
uv run alembic check          # expect: exit 0 (sin deriva)
uv run pytest                 # expect: exit 0
```

## Do not
- No edites una revision ya aplicada o commiteada: crea otra.
- No pongas datos de negocio en migraciones (las tarifas se siembran con `lockus seed-reference`).
- No olvides los triggers append-only en tablas inmutables (`audit_log`, `consent_records`, `usage_events`, `ai_tool_executions`); se agregan a mano en la revision.
````

````markdown
---
name: add-alembic-partition
description: Agrega o revisa tablas particionadas por mes (`gps_events`, `outbound_messages`) y las particiones futuras en Lockus. Usar cuando se pida "particionar una tabla", "crear particiones", "falta la particion del mes" o cuando una insercion falle por no tener particion.
---

# Particiones mensuales

## When to use
Tablas de alto volumen con retencion por mes. Alembic NO autogenera particiones: se escriben a mano.

## Steps
1. Crea la revision vacia: `uv run alembic revision -m "partition <tabla>"` (la herramienta nombra el archivo).
2. En ESA revision: `CREATE TABLE <tabla> (...) PARTITION BY RANGE (<columna_fecha>)`. La PK y todo UNIQUE deben incluir la columna de particion.
3. Llama a `ensure_partitions(session, months_ahead=3, tables=PARTITIONED_TABLES)` de `lockus.db.partitions` desde la revision para el mes actual −1 y +3.
4. Las referencias HACIA una tabla particionada son columnas `uuid` sin FK (documentado en §4); las FK que SALEN de la particionada hacia tablas normales si se declaran.
5. Registra la tabla en `lockus.db.partitions.PARTITIONED_TABLES` para que `lockus ensure-partitions` y la retencion la conozcan.
6. Actualiza `include_object` de `migrations/env.py` si la nueva tabla necesita excepciones.

## Verify
```bash
uv run alembic upgrade head                              # expect: exit 0
uv run lockus ensure-partitions --months-ahead 3         # expect: exit 0, y una segunda ejecucion tambien
uv run alembic check                                     # expect: exit 0
```

## Do not
- No crees una particion DEFAULT: una fila fuera de rango debe fallar a la vista (DLQ), no esconderse.
- No uses fechas fijas en pruebas sin llamar antes a `ensure_partitions` para ese mes.
````

````markdown
---
name: run-checks
description: Ejecuta el gate completo de Lockus (backend, panel y migraciones) y diagnostica la primera falla. Usar cuando el usuario diga "corre las pruebas", "verifica", "gate", "antes de commitear" o al terminar una tarea.
---

# Ejecutar el gate

## When to use
Antes de marcar cualquier tarea como hecha y antes de cada checkpoint.

## Steps
1. `bash scripts/proxy_up.sh` (las pruebas usan la base `lockus_test` de la instancia Cloud SQL unica via proxy).
2. Ejecuta en orden y detente en la primera falla: ruff, format, mypy, pytest, lint del panel, typecheck del panel, pruebas del panel.
3. Si falla `ruff format --check`: `uv run ruff format .` y repite.
4. Si falla por `ModuleNotFoundError: lockus`: ejecuta `uv sync` (el paquete se instala editable).
5. Si falla una prueba de BD: revisa `tools/run/proxy.log` y `gcloud auth application-default print-access-token`; la base es `lockus_test`, nunca `lockus` (datos reales de la aplicacion).

## Verify
```bash
uv run ruff check . && uv run ruff format --check . && uv run mypy src   # expect: exit 0
uv run pytest                                                             # expect: exit 0, 0 failed
pnpm web:lint && pnpm web:typecheck && pnpm web:test                      # expect: exit 0 (la mitad del panel aplica desde el paso 13)
```

## Do not
- No edites los comandos `verify` de `tasks.json` para que pasen.
- No uses `--no-verify`, `pytest -k` ni marcas `skip`/`xfail` para esquivar una falla.
````

### 19.5 `.claude/rules/*.md`

| File | `paths` globs | Covers |
|---|---|---|
| `.claude/rules/database.md` | `src/lockus/db/**`, `migrations/**` | esquema, tenant_id, triggers append-only, particiones, pool |
| `.claude/rules/security-privacy.md` | `src/lockus/security/**`, `src/lockus/api/**`, `src/lockus/domain/**`, `src/lockus/ai/**` | autorizacion, break-glass, PII, herramientas de IA |
| `.claude/rules/integrations.md` | `src/lockus/integrations/**`, `src/lockus/messaging/**`, `src/lockus/queue/**`, `src/lockus/rules/**` | protocolos con fake, Wialon solo lectura, consentimiento, reintentos |
| `.claude/rules/frontend.md` | `frontend/**` | tokens, tres estados, enmascarado, accesibilidad |
| `.claude/rules/tests.md` | `tests/**`, `frontend/tests/**` | fakes obligatorios, particiones, sin skips |

````markdown
---
description: Convenciones de esquema, migraciones y acceso a datos
paths:
  - "src/lockus/db/**"
  - "migrations/**"
---

# Base de datos

- Alembic es la unica fuente del esquema. Nada de `create_all`. Nunca edites una revision ya aplicada: crea otra.
- Toda tabla de negocio tiene `tenant_id uuid NOT NULL` y `UNIQUE (tenant_id, id)`; las relaciones usan FK compuestas `(tenant_id, id)`.
- Tablas inmutables (`audit_log`, `consent_records`, `usage_events`, `ai_tool_executions`): trigger agregado A MANO en la revision (el autogenerate no emite triggers) que bloquea UPDATE/DELETE (SQLSTATE 23001). La purga solo con `SET LOCAL lockus.allow_purge = 'on'` y nunca sobre `audit_log`.
- Ids: `uuid` generado en Python con `uuid.uuid7()`; el default del servidor es `uuidv7()`.
- Fechas: `timestamptz` siempre, en UTC. Dinero: `numeric(14,6)` en USD; nunca `float`.
- Tablas particionadas (`gps_events`, `outbound_messages`): la PK incluye la columna de particion; las referencias hacia ellas son `uuid` sin FK. Usa el skill `add-alembic-partition`.
- Capas: `db/` solo importa `core` (excepcion: el decorador `@sweep` de `queue.sweeps` en `db/sweeps.py`).
- Cola: `FOR UPDATE SKIP LOCKED` con `locked_until`; nunca mantener una transaccion abierta durante una llamada de red.
- Pool: `pool_size = DB_POOL_SIZE_MAX`, `max_overflow = 0`. Cambiar `max_instances`/`pool_size_max` solo editando `infra/connection_budget.json` y pasando `tests/db/test_connection_budget.py`.
- Constraints con nombre (convencion de nombres en `db/base.py`). Listados grandes con paginacion por cursor `(created_at, id)`.
````

````markdown
---
description: Seguridad, privacidad y autorizacion
paths:
  - "src/lockus/security/**"
  - "src/lockus/api/**"
  - "src/lockus/domain/**"
  - "src/lockus/ai/**"
---

# Seguridad y privacidad

- La autorizacion se comprueba SIEMPRE en el servidor mediante dependencias (`require_role`, `tenant_context`); ocultar un boton no es un permiso.
- El tenant sale de la sesion o del grant break-glass vigente; se ignora cualquier `tenant_id` del cliente. Un id de otro tenant responde 404.
- `super_admin` no tiene `tenant_id` y no lee conversaciones ni telefonos sin `break_glass_grants` activo (motivo ≥ 10 caracteres, ≤ 60 minutos, auditado).
- Contrasenas: argon2id; sesiones: token aleatorio, solo el sha256 en BD; cookies `HttpOnly`, `Secure`, `SameSite=Lax`; CSRF por doble envio (`X-CSRF-Token`).
- Logs: JSON, sin secretos ni cuerpos de mensaje; telefonos siempre con `mask_phone` (`+52xxxxxxx5678`).
- Webhooks: verificar firma/clave ANTES de parsear el cuerpo; comparar en tiempo constante (`hmac.compare_digest`).
- Herramientas de IA: solo lectura (`SET TRANSACTION READ ONLY`), todas detras de `authorize_unit_access` (deny-by-default), todas auditadas en `ai_tool_executions`. El modelo recibe alias `unit_ref`, nunca ids internos.
- Nada de lectura/impresion de `.env` ni `credential_whatsapp.env`. Los secretos se resuelven con `resolve_secret(ref)` desde variables de entorno.
- Sin dependencias nuevas sin motivo en el commit; los errores devuelven `application/problem+json` sin trazas.
````

````markdown
---
description: Integraciones (Wialon, Meta, Pub/Sub), cola y motor de reglas
paths:
  - "src/lockus/integrations/**"
  - "src/lockus/messaging/**"
  - "src/lockus/queue/**"
  - "src/lockus/rules/**"
---

# Integraciones, cola y reglas

- Capas: `integrations/wialon/{client,fake,redact}.py` solo importan `core`; `{discovery,sync,replay}.py` importan `core`, `db`, `queue` y `domain.clients`; `messaging`→`finops`,`ai` y `ai`→`finops` estan permitidos; solo `queue/internal_auth.py` importa `fastapi`.
- Cada servicio externo va detras de un protocolo con fake: `WialonClient`, `WhatsAppProvider`, `AIClient`, `Publisher`. El codigo de negocio depende del protocolo; las pruebas y el modo local usan el fake.
- HTTP: solo `httpx2` con `transport` inyectable. Prohibido `httpx`, `requests` y `respx`. Las pruebas jamas tocan la red.
- Wialon es SOLO LECTURA: `ALLOWED_SERVICES` es una lista blanca; no hay escrituras ni comandos hacia Wialon.
- Meta: firma `X-Hub-Signature-256` sobre el cuerpo crudo; el `wamid` es la clave de idempotencia; fuera de la ventana de 24 h solo plantillas `approved`.
- Antes de encolar: consentimiento `opt_in` vigente. Orden de decisiones al enviar: kill switch (antes de reclamar la fila) → consentimiento → ventana/plantilla → presupuesto → modo prueba → proveedor.
- Politica stale: un evento mas antiguo que `stale_after_seconds` (default 1800) queda `expired` y no se envia.
- Reintentos: full jitter (`random.uniform(0, min(cap, base * 2**attempt))`), maximo `OUTBOX_MAX_ATTEMPTS`, luego `dead` y DLQ. Nada de colas en memoria ni hilos de larga vida: la cola es Postgres.
- Todo mensaje o llamada de IA genera un `usage_events` idempotente por `(source_type, source_id)`.
- El token de Wialon y las llaves de Meta/OpenAI nunca se guardan en BD ni en logs: `secret_ref` es el nombre de una variable de entorno.
````

````markdown
---
description: Panel React, tokens de diseno y accesibilidad
paths:
  - "frontend/**"
---

# Panel (React + Vite + TypeScript)

- Idioma de la UI: es-MX. Una sola paleta de marca; cero temas por cliente.
- Colores y espacios solo desde `src/styles/tokens.css` (variables CSS). Ningun hex ni px arbitrario en componentes. Cambiar un hex exige pasar `tests/contrast.test.ts`.
- Alias `@/` → `src/`. Tipos del API unicamente desde `src/lib/api/schema.d.ts` (generado); si falta un campo se corrige el backend y se regenera.
- Estado del servidor con `@tanstack/react-query`; formularios con `react-hook-form` + `zod`; sin store global salvo la sesion.
- Cada lista y superficie asincrona implementa los tres estados: carga (`role="status"`), vacio y error (`role="alert"` + "Reintentar").
- Mutaciones: header `X-CSRF-Token` tomado de la cookie `lockus_csrf` (lo hace `lib/api/client.ts`); nunca guardar tokens en `localStorage`.
- Telefonos con `MaskedPhone` (viewer ve `+52xxxxxxx5678`). Los costos reales de JOIN solo se renderizan para `super_admin`.
- Accesibilidad WCAG 2.2 AA: teclado completo, foco visible (`--focus-ring`), objetivos ≥ 24 px, errores como texto asociado al campo, `prefers-reduced-motion`.
- Prohibido `any`; `consistent-type-imports`; un componente por archivo, ≤ 200 lineas.
````

````markdown
---
description: Convenciones de pruebas
paths:
  - "tests/**"
  - "frontend/tests/**"
---

# Pruebas

- Backend: pytest. Las pruebas de BD usan la base `lockus_test` de la instancia Cloud SQL unica (proxy local, `bash scripts/proxy_up.sh`) o el servicio postgres de CI; se niegan a correr si el nombre no termina en `_test` mediante `clean_db` (`tests/conftest.py`, no se edita; fixtures nuevas van en `tests/<area>/conftest.py` o `tests/support/`).
- Los helpers compartidos se importan como `from tests.support.factories import ...` (`pytest` tiene `pythonpath = ["."]`; `tests/` es paquete de espacio de nombres y `tests/support/__init__.py` existe). Los nombres de archivo de prueba son unicos en todo `tests/`.
- El entorno de pruebas fuerza fakes (`WHATSAPP_PROVIDER=fake`, `AI_PROVIDER=fake`, `WIALON_MODE=fake`, `PUBSUB_MODE=fake`). Ninguna prueba necesita un secreto real ni red.
- Clientes HTTP de prueba: `httpx2.AsyncClient` con `ASGITransport` y `base_url="https://test"` (cookies `Secure`). Servicios externos: transporte falso inyectado (clase `FakeTransport`), nunca `respx`.
- Particiones: si una prueba usa fechas fijas, llamar antes a `ensure_partitions` para ese mes; preferir fechas relativas a `now()`.
- Sin `pytest.mark.skip`/`xfail`, `.only` ni pruebas que dependan del orden. Cada prueba prepara y limpia su estado.
- Fixtures de Wialon son SINTETICAS (`"_synthetic": true`); no se hacen pasar por capturas reales.
- Panel: Vitest + Testing Library con `fetch` simulado (`vi.stubGlobal`); E2E con Playwright contra `lockus serve` (puerto 8765) y `seed-dev`; accesibilidad con `@axe-core/playwright` (0 violaciones).
- Los numeros que una prueba afirma se derivan del codigo o de los datos del propio test, nunca de un conteo supuesto.
````

### 19.6 Verify-critical config and local infrastructure

Cada archivo de la tabla es un archivo REAL con contenido completo en la raiz del proyecto, en la ruta que ocupa. Ningun paso de §9 los autora: ya estan en la raiz. **El manifiesto lo autora el blueprint** (no hay scaffolder): `pyproject.toml` y `package.json` (mas `frontend/package.json`) se emiten aqui y Bootstrap instala desde ellos; los lockfiles (`uv.lock`, `pnpm-lock.yaml`) NO se emiten, los genera `uv sync` y `pnpm install`.

| File | Path in the project | Which `Verify` commands need it | Resolution/env handling it carries | Bundle-path exclusion |
|---|---|---|---|---|
| Manifiesto Python + ruff/mypy/pytest | `pyproject.toml` | todos los de `uv run` (pasos 1–18) | `tzdata` sin version (verify before install); `[build-system] uv_build` instala `lockus` editable (resuelve `import lockus` en app, pruebas, scripts y migraciones); `[project.scripts] lockus = "lockus.cli:main"`; `asyncio_mode = "auto"`; sin variables de entorno propias (las carga `Settings`) | `ruff extend-exclude = ["blueprints", …]`, `mypy files = ["src"]` + `exclude = ["^blueprints/", …]`, `pytest testpaths = ["tests"]` + `norecursedirs = ["blueprints", …]` |
| Version de Python / Node | `.python-version`, `.nvmrc` | 1–18 | `uv` descarga 3.14; `nvm`/Node 24.x | n/a — no recorre el arbol |
| Manifiesto del monorepo del panel | `package.json`, `pnpm-workspace.yaml` | 1, 13–15 | `packages: [frontend]` (solo esa carpeta es miembro) y scripts `web:*` | `pnpm-workspace.yaml` lista solo `frontend`, asi `blueprints/**` nunca es miembro |
| Manifiesto del panel | `frontend/package.json` | 1, 13–15 | `gen:api` escribe `src/lib/api/schema.d.ts`; `openapi-typescript` ESM | n/a — no recorre el arbol |
| TypeScript | `frontend/tsconfig.json` | 13–15 | `"paths": {"@/*": ["./src/*"]}`, `moduleResolution: "bundler"`, `types: ["vite/client", "node"]` (por `node:fs`/`node:url` en pruebas y configs), `noUncheckedIndexedAccess` | `"exclude": ["node_modules", "dist", "../blueprints"]` |
| Vite | `frontend/vite.config.ts` | 13–15 | `resolve.alias "@"` → `src`; proxy `/api` → `127.0.0.1:8000`; salida `dist` | `server.watch.ignored: ["**/blueprints/**"]` |
| Vitest | `frontend/vitest.config.ts` | 13–15 | `resolve.alias "@"` → `src`; `jsdom`; `setupFiles ./src/test/setup.ts` | `test.exclude` incluye `"../blueprints/**"` |
| Playwright | `frontend/playwright.config.ts` | 15 | `webServer` lanza `uv run lockus serve --service platform-api --port 8765` con `cwd ".."` y `env` de fakes (`COOKIE_SECURE=false`); `testDir ./tests/e2e` | `testIgnore: ["**/node_modules/**", "../blueprints/**"]` |
| ESLint | `frontend/eslint.config.js` | 13–15 | `typescript-eslint` recomendado + `no-explicit-any`, `consistent-type-imports` | `ignores` incluye `"../blueprints"` |
| Entrada del panel | `frontend/index.html` | 13 | `lang="es-MX"`, `/src/main.tsx` | n/a |
| Tokens y pares de contraste | `frontend/src/styles/tokens.css`, `frontend/src/styles/contrast-pairs.json` | 13 | fuente unica de colores (claro, oscuro y `@media`) | n/a |
| Preparacion de pruebas del panel | `frontend/src/test/setup.ts` | 13–15 | registra `@testing-library/jest-dom/vitest` y `cleanup` | n/a |
| Logo (instrucciones) | `frontend/public/brand/README.md` | 13 | documenta `lockus-logo.png` y el texto alternativo `LOCKUS` | n/a |
| Normalizacion de fin de linea | `.gitattributes` | 1, 3, 4 (`*.sh` con LF para `bash scripts/*.sh`) | `*.sh`, `*.py`, `*.json`, `*.toml`, `*.yml`, `*.yaml`, `*.sql` con `text eol=lf` | n/a |
| Scripts de herramientas, proxy, Terraform y despliegue | `scripts/tools_install.sh`, `proxy_up.sh`, `proxy_down.sh`, `db_start.sh`, `db_stop.sh`, `tf.sh`, `deploy.sh`, `smoke_cloud.sh` | 1, 3–18 y §20.1 | `proxy_up.sh` carga `.env` (`set -a; . ./.env`), arranca `./tools/bin/cloud-sql-proxy.exe` en 127.0.0.1:54329 y sustituye `CHANGE_ME` con el secreto `lockus-db-password`; `tf.sh`, `deploy.sh` y `smoke_cloud.sh` cargan `.env` igual; ningun argumento de programa nativo empieza con `/` | `tools/` ignorado por git; `scripts` y `tools` en `.dockerignore` |
| Variables de entorno | `.env.example` | 1–18 | todas las llaves de §10 con valores ficticios; Bootstrap la copia a `.env` | `.gitignore` ignora `.env`, `.env.*`, `*.env`, `credential_whatsapp.env` y conserva `!.env.example` |
| Ignore de git | `.gitignore` | 1 (prueba `git check-ignore`), §20.1 | `blueprints/`, `.venv/`, `node_modules/`, `dist/`, `.terraform/`, secretos | `blueprints/` literal |
| Ignore de la imagen (Cloud Build) | `.dockerignore` | 4 | excluye `blueprints`, `tools`, `scripts`, `tests`, `infra`, secretos | `blueprints` y `tools` literales |
| Alembic | `alembic.ini`, `migrations/script.py.mako`, `migrations/versions/.gitkeep` | 5–12, 15, 16, 18 | `script_location = %(here)s/migrations`; hooks `ruff check --fix` + `ruff format` sobre cada revision; **`env.py` (paso 5) carga `Settings` → `.env`** | `prepend_sys_path = .` y `script_location` limitado a `migrations/` (no recorre el arbol) |
| Paquete de helpers de pruebas | `tests/support/__init__.py` | 4–16 (`from tests.support.factories import …`) | docstring; ya esta en la raiz (no lo crea el paso 6); `tests/` es paquete de espacio de nombres | n/a |
| Arranque de pytest | `tests/conftest.py` | 1–18 | fuerza `ENVIRONMENT=test`, todos los proveedores `fake` y secretos de prueba; `DATABASE_URL = TEST_DATABASE_URL`, que lee del entorno (CI) o de `.env` (local, tras `bash scripts/proxy_up.sh`); `migrated_database`/`clean_db` se niegan si el nombre no termina en `_test` o el host no es local | `testpaths = ["tests"]` limita la recoleccion |
| Infraestructura como codigo | `infra/terraform/*.tf` (paso 3, ampliado en 17), `Dockerfile` (paso 4) | 3, 4, 17 | `versions.tf` fija `required_version` de terraform y el proveedor `hashicorp/google` 8.9.0; `run.tf` lee `infra/connection_budget.json`; el estado local (`terraform.tfstate`) esta ignorado | `.gitignore` ignora `.terraform/` y `*.tfstate*`; `infra/terraform` no esta bajo ninguna herramienta de lint de Python |
| Presupuesto de conexiones | `infra/connection_budget.json` | 3, 4, 5, 17 | JSON unico leido por `db/connection_budget.py` y por Terraform (`jsondecode(file(...))`) | n/a |
| Paquete | `src/lockus/__init__.py` | 1–18 | `__version__ = "0.1.0"`; necesario para que `uv sync` construya el paquete antes del paso 1 | n/a |

**Servicios que un gate necesita (provision en cuatro partes; sin Docker).** (1) *Lo que lo arranca:* Terraform crea la instancia Cloud SQL unica (paso 3, `infra/terraform/sql.tf`) y `bash scripts/proxy_up.sh` arranca el Cloud SQL Auth Proxy en 127.0.0.1:54329 y retorna solo cuando el puerto acepta conexiones. En CI, el servicio `postgres:18.6` del runner de GitHub (version justificada en §11). (2) *La variable que lo apunta:* `DATABASE_URL` y `TEST_DATABASE_URL` en §10 y `.env.example` (con `CHANGE_ME` que `proxy_up.sh` sustituye en TU `.env`); las pruebas usan SOLO `lockus_test`. (3) *Los comandos:* up/down/ahorro en §10 (Bootstrap) y §19.1. (4) *El permiso:* esos mismos scripts y los comandos `gcloud`/`terraform` exactos estan en `permissions.allow`. Los prerrequisitos de GCP son HUMAN CHECK (§10).

**Cargador de entorno por herramienta (obligatorio).** Frameworks cargan `.env`; las herramientas sueltas no. Mecanismo elegido para TODAS: un cargador **dentro de la propia herramienta**, escrito una sola vez y valido desde cualquier shell: `lockus.core.config.get_settings()` (pydantic-settings con `env_file=".env"`) lo usan el CLI `lockus` (todos los subcomandos), `migrations/env.py` (alembic: `upgrade`, `check`, `revision`) y la aplicacion. `pytest` no lee `.env`: `tests/conftest.py` fija el entorno. `playwright` pasa el entorno en `webServer.env`. `vite`/`vitest` no leen variables del backend. CI y Cloud Run entregan el entorno por proceso. No hay ninguna invocacion de herramienta que dependa de un `export` previo.

#### Resolution convention matrix

**The convention, stated once:** Python: imports absolutos `from lockus.<modulo> import …` en todo contexto (sin imports relativos, sin prefijo `src.`); el paquete `lockus` esta instalado editable por `uv sync`. Panel (TypeScript): alias `@/<ruta>` → `frontend/src/<ruta>`, imports sin extension.

| Context | Command that exercises it | Convention as it appears there | Config + literal setting that makes it work |
|---|---|---|---|
| Codigo de la aplicacion (Python) | `uv run lockus smoke --service platform-api` | `from lockus.services.app_factory import create_app` | `pyproject.toml` — `[build-system] requires = ["uv_build>=0.13.6,<0.14.0"]` + `[project] name = "lockus"` (uv_build instala `src/lockus` editable) |
| Pruebas (Python) | `uv run pytest tests/db` | `from lockus.db.connection_budget import evaluate` | mismo editable de `uv_build`; `pyproject.toml` — `[tool.pytest.ini_options] testpaths = ["tests"]` |
| Scripts autonomos y CLI | `uv run lockus export-openapi --out frontend/openapi.json` | `lockus.cli:main` descubre `lockus.commands.*` | `pyproject.toml` — `[project.scripts] lockus = "lockus.cli:main"` |
| Migraciones | `uv run alembic upgrade head` | `migrations/env.py` hace `from lockus.core.config import get_settings` y `from lockus.db.models import Base` | `alembic.ini` — `prepend_sys_path = .` + paquete editable |
| Pruebas: helpers compartidos | `uv run pytest tests/auth` | `from tests.support.factories import make_user` | `pyproject.toml` — `[tool.pytest.ini_options] pythonpath = ["."]` y `tests/support/__init__.py` (`tests/` es paquete de espacio de nombres; ruff `known-first-party` incluye `tests`) |
| Imagen / build Python (Cloud Build) | `bash scripts/deploy.sh` | `lockus serve` dentro del contenedor de Cloud Run | `Dockerfile` (paso 4) — `COPY pyproject.toml uv.lock` → `uv sync --frozen --no-dev --no-install-project` → `COPY src/` → `uv sync --frozen --no-dev --no-editable` instalan el paquete en `/app/.venv` (etapa final `python:3.14-slim-trixie`); `ENV PATH=/app/.venv/bin:$PATH` |
| Panel: codigo y build | `pnpm --filter lockus-web build` | `import { api } from "@/lib/api/client"` | `frontend/tsconfig.json` — `"paths": {"@/*": ["./src/*"]}`; `frontend/vite.config.ts` — `resolve.alias: { "@": … "./src" }` |
| Panel: pruebas | `pnpm --filter lockus-web test` | `@/…` | `frontend/vitest.config.ts` — `resolve.alias: { "@": … "./src" }` |
| Panel: lint | `pnpm --filter lockus-web lint` | `@/…` (sin plugin de imports; el lint no resuelve) | `frontend/eslint.config.js` — sin regla de resolucion; los tipos los resuelve `tsc` en `typecheck` |
| Panel: E2E | `pnpm --filter lockus-web e2e` | los specs no importan de `src` | `frontend/playwright.config.ts` — `testDir ./tests/e2e` |

#### Cross-artifact value reconciliation

| Shared value | Single source — the file that decides it | Literal value | Every other place it appears | Compared |
|---|---|---|---|---|
| Nombre del paquete / raiz del modulo Python | `pyproject.toml` — `[project] name` y `src/lockus/` (uv_build) | `lockus` · `src/lockus` | ruff `src`/mypy `files = ["src"]` · `known-first-party = ["lockus", "tests"]` · coverage `source = ["src/lockus"]` · §3 · `Dockerfile` · `CLAUDE.md` · pasos 1–18 | yes |
| Script de consola | `pyproject.toml` — `[project.scripts]` | `lockus = "lockus.cli:main"` | `Dockerfile` `ENTRYPOINT ["lockus","serve","--host","0.0.0.0"]` · `CLAUDE.md` · `AGENTS.md` · `settings.json` · Verify de los pasos 1–18 y §20.1 | yes |
| Version del paquete | `src/lockus/__init__.py` — `__version__` | `0.1.0` | `pyproject.toml` `version` · salida de `lockus --version` (`lockus 0.1.0`) · paso 1, paso 17 | yes |
| Modulos de los 4 servicios | `src/lockus/services/app_factory.py` — `SERVICES` (paso 2) | `lockus.services.platform_api:app` · `lockus.services.ingress:app` · `lockus.services.event_worker:app` · `lockus.services.messaging_worker:app` | nombres kebab `platform-api`, `integration-ingress`, `event-worker`, `messaging-worker` en `.env.example` (`LOCKUS_SERVICE`) · Terraform · `Dockerfile` · paso 2 | yes |
| Cloud SQL unica via proxy | `.env.example` | `127.0.0.1:54329` · usuario `lockus_app` · bases `lockus` y `lockus_test` · instancia `lockus-db` · secreto `lockus-db-password` | `scripts/proxy_up.sh` · `infra/terraform/sql.tf` y `secrets.tf` · `tests/conftest.py` (lee `TEST_DATABASE_URL` de `.env`) · `scripts/db_stop.sh` y `db_start.sh` (`DB_INSTANCE`) · §10 · §11 | yes |
| Presupuesto de conexiones | `infra/connection_budget.json` | tier `db-custom-1-3840`, `max_connections` 100, `ratio` 0.7, `reserve` 10; servicios con `max_instances`/`pool_size_max`/`concurrency` | `.env.example` `DB_POOL_SIZE_MAX=6` (default del servicio de mayor pool) · Terraform (paso 17, lee el JSON) · `db/connection_budget.py` · §12 | yes |
| Nombre y filtro del panel | `frontend/package.json` — `name` | `lockus-web` | `package.json` raiz (`pnpm --filter lockus-web …`) · `CLAUDE.md` · `settings.json` · Verify de los pasos 1, 13–15 | yes |
| Carpeta del panel / salida del build | `frontend/vite.config.ts` — `build.outDir` | `dist` (→ `frontend/dist`) | `.env.example` `STATIC_DIR=frontend/dist` · `.gitignore` (`frontend/dist/`) · `.dockerignore` · `Dockerfile` (copia a `/app/static`) · paso 13 | yes |
| Puertos | `.env.example`/`vite.config.ts`/`playwright.config.ts` | API local `8000` · Vite `5173` · E2E `8765` · imagen de Cloud Run `8080` · proxy local `54329` | `vite.config.ts` proxy `/api` → `127.0.0.1:8000` · `CLAUDE.md` · `Dockerfile` `PORT=8080` · `scripts/docker_smoke.sh` | yes |
| Tokens de color | `frontend/src/styles/tokens.css` | los hex de §7 | `contrast-pairs.json` (nombres de token) · `CLAUDE.md` (tabla) · §7 | yes |
| TypeScript | `frontend/package.json` — `devDependencies.typescript` | `5.9.3` | §11 · Verify del paso 1 (`tsc --version` → `Version 5.9.3`) · `frontend/tsconfig.json` (solo opciones, sin version) | yes |
| Python | `.python-version` | `3.14` | `pyproject.toml` `requires-python = ">=3.14,<3.15"` · `tool.mypy.python_version = "3.14"` · `tool.ruff.target-version = "py314"` · `Dockerfile` `python:3.14-slim-trixie` · `tests/test_toolchain.py` · §11 | yes |
| Node | `.nvmrc` | `24.22.1` | `package.json` `engines.node` `>=24.14.0` (piso deliberadamente menor: la maquina del desarrollador trae 24.14.0) · `Dockerfile` `node:24-slim` · `ci.yml` `node-version-file: .nvmrc` · §10 · §11 | yes |
| uv | `pyproject.toml` — `[tool.uv] required-version` | `>=0.13.6,<0.14` | `[build-system] requires` `uv_build>=0.13.6,<0.14.0` · `ci.yml` `setup-uv` `version: 0.13.6` · `Dockerfile` `ghcr.io/astral-sh/uv:0.13.6` · prerrequisito `pip install uv==0.13.6` (§10) · §11 | yes |
| pnpm | `package.json` — `packageManager` | `pnpm@12.15.0` | `Dockerfile` etapa `web` (`RUN corepack enable` lo usa) · prerrequisito `npm install -g pnpm@12.15.0` (§10) · `pnpm/action-setup` (lee `packageManager`) · §11 | yes |
| Nombres de topics Pub/Sub | `.env.example` — `PUBSUB_TOPIC_*` | `lockus-inbound-events` · `lockus-outbound-events` · `lockus-inbound-raw` · `lockus-dlq` | `infra/terraform/` (paso 17, `google_pubsub_topic`) · defaults de `Settings` (paso 2) · `docs/RUNBOOKS.md` | yes |
| OpenAPI exportado y tipos generados | `frontend/package.json` — script `gen:api` | `openapi.json` → `src/lib/api/schema.d.ts` (rutas `frontend/openapi.json`, `frontend/src/lib/api/schema.d.ts`; `frontend/eslint.config.js` lo excluye del lint en `ignores`) | `uv run lockus export-openapi --out frontend/openapi.json` (pasos 13–15, §20.1) · `.claude/rules/frontend.md` · `CLAUDE.md` · §10 *Files that must be committed* | yes |
| Credencial de Meta del borrador | `.gitignore` — patron `*.env` y linea literal | `credential_whatsapp.env` | `.dockerignore` · `.claude/settings.json` deny · `tests/test_toolchain.py` · `CLAUDE.md` · `AGENTS.md` · §10 · §14 · §20.1 · R8 | yes |
| Carpeta de specs E2E | `frontend/playwright.config.ts` — `testDir` | `./tests/e2e` | `frontend/vitest.config.ts` `test.exclude` `tests/e2e/**` · §3 (`tests/e2e/`) · `frontend/tsconfig.json` `include` `tests` · paso 15 | yes |
| Imagen de Cloud Build y servicios Cloud Run | `scripts/deploy.sh` — `IMAGE` y nombres de servicio | `<region>-docker.pkg.dev/<proyecto>/lockus/lockus:latest` · `lockus-<servicio>` | `infra/terraform/artifact.tf` (repositorio `lockus`) y `run.tf` (servicios) · `scripts/smoke_cloud.sh` · `.claude/settings.json` · §20.1 | yes |
| terraform y cloud-sql-proxy | `scripts/tools_install.sh` | `1.17.0` · `v2.26.3` | `infra/terraform/versions.tf` (`required_version`) · §11 · Verify del paso 1 (`terraform version`, `cloud-sql-proxy --version`) | yes |
| Carpeta de herramientas | `.gitignore` — `tools/` | `tools/` | `pyproject.toml` ruff `extend-exclude`, mypy `exclude`, pytest `norecursedirs` · `.dockerignore` · `scripts/tools_install.sh` (`tools/bin`) · `scripts/proxy_up.sh` (`tools/run`) | yes |
| Carpeta de migraciones | `alembic.ini` — `script_location` | `%(here)s/migrations` (→ `migrations/`) | `pyproject.toml` (`mypy exclude ^migrations/`, `pytest norecursedirs` `migrations`, ruff `per-file-ignores` `migrations/versions/*.py`) · `Dockerfile` (`COPY migrations/`, `COPY alembic.ini`) · §3 · `.claude/rules/database.md` · `migrations/versions/.gitkeep` | yes |
| Ruta del bundle | `.gitignore` y todas las configs | `blueprints/` | `pyproject.toml` ruff/mypy/pytest · `tsconfig.json` · `vite.config.ts` · `vitest.config.ts` · `playwright.config.ts` · `eslint.config.js` · `.dockerignore` | yes |
| Alias de importacion del panel | `frontend/tsconfig.json` — `paths` | `@/*` → `./src/*` | `vite.config.ts` · `vitest.config.ts` · `CLAUDE.md` · `.claude/rules/frontend.md` | yes |

#### Byte-exact artifact reconciliation

El bundle no commitea archivos dorados ni snapshots, pero SI redacta literales que una prueba compara caracter por caracter. Cada fila se leyo contra las reglas del blueprint y contra la llamada que lo produce.

| Byte-exact artifact | Authored by | First diffed at | Blueprint rules that constrain it | Runtime call that produces it, on the §11 pin | Both confirmed |
|---|---|---|---|---|---|
| Encabezado CSV de roles de Lockus `date,kind,category,direction,quantity` + `\n` | paso 12 (`finops/csvout.py` y `test_rollups_csv.py`) | paso 12 | §5 endpoint critico 5 (columnas, sin costos, `\n`); §4 `usage_events.kind` ∈ `whatsapp_message`/`openai_call` y `direction` ∈ `outbound`/`inbound` | `csv.writer(buf, lineterminator="\n").writerow(["date","kind","category","direction","quantity"])` → `'date,kind,category,direction,quantity\n'` (los campos no llevan comas ni comillas: sin entrecomillado) | yes — determinista (stdlib / aritmetica Decimal / funcion del proyecto); la comprobacion en CPython 3.14 de §20.1 es confirmacion, no bloqueo |
| Encabezado CSV de super_admin (+ `cost_estimated_usd,cost_status`) | paso 12 | paso 12 | §5 endpoint critico 5; §4 `usage_events.cost_status` | mismo `csv.writer` | yes — determinista (stdlib / aritmetica Decimal / funcion del proyecto); la comprobacion en CPython 3.14 de §20.1 es confirmacion, no bloqueo |
| `mask_phone("+5215512345678") == "+52xxxxxxx5678"` | paso 2 (`test_app_factory.py`) | paso 2, 14 | §2/§14: conserva 3 primeros y 4 ultimos caracteres, resto `x`; el telefono de 14 caracteres deja 7 `x` | funcion pura de Python (`s[:3] + "x" * (len(s) - 7) + s[-4:]`) | yes |
| Costo `3.55` USD (1000000 no cacheados + 1000000 cacheados + 500000 salida, `gpt-6.1-terra`) | paso 12 (`test_usage_cost.py`) | paso 12 | §11 tarifas 1.00 / 0.05 / 5.00 por 1M; §4 `tokens_in` es entrada NO cacheada; `numeric(14,6)` | `(Decimal(1000000)*Decimal("1.00") + Decimal(1000000)*Decimal("0.05") + Decimal(500000)*Decimal("5.00")) / Decimal(1000000)` = `3.55` (aritmetica `Decimal`, sin flotantes) | yes — determinista (stdlib / aritmetica Decimal / funcion del proyecto); la comprobacion en CPython 3.14 de §20.1 es confirmacion, no bloqueo |
| Costos de IA del modelo: `10.10`, `101.00`, `1010.00` USD | paso 18 (`ops/costmodel.py`, `docs/COSTOS.md`, `test_docs_costs.py`) | paso 18 | §16 supuestos (2000/20000/200000 consultas; 3000/1000/400 tokens) y tarifas de §11 | `Decimal`: por consulta `0.00505`; × 2000 = `10.10000`, × 20000 = `101.00000`, × 200000 = `1010.00000`; se formatean a 2 decimales | yes — determinista (stdlib / aritmetica Decimal / funcion del proyecto); la comprobacion en CPython 3.14 de §20.1 es confirmacion, no bloqueo |
| Mensaje de derivacion `En este momento no puedo consultar tu unidad. Te paso con una persona del equipo.` | paso 16 (`ai/handoff.py`, tests) | paso 16, 18 | §17 failure handling | cadena literal (sin formato dependiente del runtime) | yes |
| Salida de `lockus --version`: `lockus 0.1.0` | paso 1 (`cli.py`) | paso 1, 17 | `src/lockus/__init__.py` `__version__` y `pyproject.toml` `version` | `sys.stdout.reconfigure(newline="\n")` y escritura de `lockus 0.1.0\n` (sin `\r` tambien en Windows) | yes |

---

## 20. Acceptance Gate, Risks & Decision Log

### 20.1 Global acceptance gate

El proyecto esta **terminado** cuando todos los comandos siguientes salen 0, y no antes. **Precondicion:** se ejecutan en el arbol de trabajo despues del Bootstrap de §10 y con los prerrequisitos HUMAN CHECK de GCP cumplidos (proyecto GCP nuevo, `gcloud` autenticado, ADC, politicas de organizacion); en un clon nuevo, primero `test -f .env || cp .env.example .env` (primera linea del bloque) y el bundle `blueprints/lockus-platform/` se copia a mano si se quiere correr el gate con el bundle presente (no viaja en git: esta ignorado). CI corre exactamente la lista de §12 (`uv sync --frozen`, ruff check, ruff format --check, mypy, `pytest --cov`, `pnpm install --frozen-lockfile`, `web:lint`, `web:typecheck` y `web:test`, con el servicio postgres del runner); este gate agrega el proxy a la Cloud SQL, migraciones, E2E, validacion de Terraform, despliegue, humo en Cloud Run y carga. Todas las lineas salen 0 con un build correcto; las que prueban una ausencia afirman el codigo especifico (`1` = sin coincidencias, `2` = error de `grep`).

```bash
test -f .env || cp .env.example .env   # expect: exit 0 (solo en un clon nuevo; nunca pisa un .env existente)
uv sync --frozen   # expect: exit 0 (uv.lock coincide con pyproject.toml)
pnpm install --frozen-lockfile   # expect: exit 0 (pnpm-lock.yaml al dia)
bash scripts/proxy_up.sh   # expect: exit 0: proxy a Cloud SQL dev escuchando en 127.0.0.1:54329
uv run alembic upgrade head   # expect: exit 0
uv run alembic check   # expect: exit 0
uv run ruff check .   # expect: exit 0, sin errores ni advertencias
uv run ruff format --check .   # expect: exit 0
uv run mypy src   # expect: exit 0, sin errores
uv run pytest   # expect: exit 0, 0 failed
status=0; grep -rnE 'pytest\.mark\.(skip|xfail)|pytest\.skip\(' tests || status=$?; test "$status" -eq 1   # expect: exit 0
status=0; grep -rnE 'gpt-[0-9]' src --include='*.py' || status=$?; test "$status" -eq 1   # expect: exit 0
status=0; git grep -nE '^(META_ACCESS_TOKEN|META_APP_SECRET|META_WEBHOOK_VERIFY_TOKEN|OPENAI_API_KEY|WIALON_TOKEN_MAIN|WIALON_WEBHOOK_KEY_MAIN|BOOTSTRAP_SUPER_ADMIN_PASSWORD)=.+' || status=$?; test "$status" -eq 1   # expect: exit 0
pnpm --filter lockus-web lint   # expect: exit 0
pnpm --filter lockus-web typecheck   # expect: exit 0
pnpm --filter lockus-web test   # expect: exit 0
pnpm --filter lockus-web build   # expect: exit 0
uv run lockus seed-dev --reset   # expect: exit 0 (solo ENVIRONMENT=local; prepara el E2E)
pnpm --filter lockus-web e2e   # expect: exit 0, 0 failed, 0 violaciones de accesibilidad
uv run lockus smoke --service platform-api   # expect: exit 0
uv run lockus smoke --service integration-ingress   # expect: exit 0
uv run lockus smoke --service event-worker   # expect: exit 0
uv run lockus smoke --service messaging-worker   # expect: exit 0
uv run lockus load-test --requests 300 --concurrency 20   # expect: exit 0: 0 errores y p95 < LOAD_P95_MS
bash scripts/tf.sh fmt   # expect: exit 0
bash scripts/tf.sh validate   # expect: exit 0
bash scripts/deploy.sh   # expect: exit 0: Cloud Build + Cloud Run (proyecto dev)
bash scripts/smoke_cloud.sh panel   # expect: exit 0: /healthz de los 4 servicios y /clientes sirve el panel
```

Cada expectativa es una **propiedad**, no un conteo: `exit 0` y los tests aprobados (`0 failed`), tablas de §4 presentes por nombre en cada paso, rutas con su estado documentado. Ningun gate afirma un numero que el blueprint no haya contado. Ninguna linea trata «sale distinto de cero» como condicion de exito: las ausencias usan `status=0; cmd || status=$?; test "$status" -eq 1`.

Ademas, estos gates **manuales** (lista de lanzamiento posterior a la construccion), cada uno se revisa una vez antes de habilitar proveedores reales:

- [ ] Cada paso de §9 tiene su tag de checkpoint (`step-01-toolchain` … `step-21-agent-memory`) en git; el repositorio lo crea el Bootstrap de §10, no un scaffolder:
      `missing=0; for t in step-01-toolchain step-02-app-factory step-03-infra step-04-first-deploy step-05-db-core step-06-auth-rbac step-07-clients-domain step-08-queue-pubsub step-09-wialon-adapter step-10-events-rules step-11-messaging-whatsapp step-12-finops step-13-panel-base step-14-panel-operations step-15-panel-consumption-admin step-16-ai-gateway step-17-infra-cicd step-18-resilience-closure step-19-knowledge-base step-20-whatsapp-auth step-21-agent-memory; do git rev-parse -q --verify "refs/tags/$t" >/dev/null || { echo "missing $t"; missing=1; }; done; test "$missing" -eq 0` sale 0.
- [ ] Cada archivo de la tabla «Files that must be committed» de §10 esta rastreado en un checkout limpio: `git ls-files --error-unmatch <ruta>` sale 0 (**una ruta por invocacion**) y, por ruta, el companero `status=0; git check-ignore -q <ruta> || status=$?; test "$status" -eq 1` (1 = no ignorado; 128 = uso incorrecto y eso ahora falla). Nunca `! git check-ignore -q a b`.
- [ ] `.gitignore` estuvo en el primer commit: `test "$(git log --diff-filter=A --format=%H -- .gitignore | tail -n 1)" = "$(git rev-list --max-parents=0 HEAD)"` sale 0. Y `status=0; git check-ignore -q credential_whatsapp.env || status=$?; test "$status" -eq 0` (ignorado) y `git ls-files credential_whatsapp.env` no imprime nada.
- [ ] Cada fila de la tabla *Byte-exact artifact reconciliation* de §19.6 dice `Both confirmed: yes` tras ejecutar sus llamadas productoras en CPython 3.14 (encabezados CSV con `csv.writer`, aritmetica `Decimal`). (confirmacion posterior, no bloquea el build).
- [ ] El bloque de Bootstrap de §10 se ejecuto una segunda vez sobre un arbol ya inicializado, **salio 0**, y `pyproject.toml` conserva todas sus dependencias y `uv run lockus --version` sigue funcionando (prueba que la copia sin pisar y sus guards no fallan en el camino que protegen).
- [ ] Cada fila de *Cross-artifact value reconciliation* de §19.6 dice `Compared: yes` y los gates de lint/format/typecheck de arriba se ejecutaron en un arbol donde el bundle esta presente en `blueprints/lockus-platform/` (copiado a mano en un clon nuevo).
- [ ] Regenerar los tipos no cambia nada: `uv run lockus export-openapi --out frontend/openapi.json`, `pnpm --filter lockus-web gen:api` y luego `git diff --quiet -- frontend/openapi.json frontend/src/lib/api/schema.d.ts` sale 0 (legal aqui: todo esta commiteado).
- [ ] Cada Non-Goal de §1 sigue sin construirse.
- [ ] Cada variable de §10 con *Secret?* = si esta definida en Secret Manager y ausente del repositorio (el gate `git grep -nE '^(META_ACCESS_TOKEN|…)=.+'` de arriba sale 1 = sin coincidencias y la linea sale 0).

**HUMAN CHECK — cuentas externas reales** (el constructor NO inventa credenciales; cada item tiene criterio observable):

- [ ] **Habilitar Meta (R9).** Bandera `WHATSAPP_PROVIDER=meta` solo tras este criterio. La cuenta de negocio y el numero estan verificados; el handshake `GET <PUBLIC_BASE_URL>/webhooks/meta?hub.mode=subscribe&hub.verify_token=<token>&hub.challenge=abc` responde `abc`; al menos una plantilla de utilidad aparece `APPROVED` en Meta y en `/plantillas`; el envio de una alerta al numero de pruebas queda `delivered` en `/mensajes`. Se confirma contra el sandbox la forma exacta de la peticion de envio y de los webhooks (documentada de memoria de la Cloud API).
- [ ] **Tarifas WhatsApp MX.** El super_admin cargo desde `/plataforma/tarifas` el CSV oficial de Meta (https://developers.facebook.com/docs/whatsapp/pricing); `GET /api/v1/rate-cards` ya no contiene filas `pending_official_rate` para `MX`.
- [ ] **GCP (entorno unico).** `gcloud config get-value project` imprime el id del proyecto nuevo y aislado (distinto de `flora-471805`) y `gcloud billing projects describe <PROJECT_ID>` muestra `billingEnabled: true`; `gcloud auth list` muestra la cuenta y `gcloud auth application-default print-access-token` sale 0; `gcloud services list --enabled --project <PROJECT_ID>` incluye `serviceusage` y `cloudresourcemanager`; la politica de organizacion no bloquea la IP publica de Cloud SQL (`bash scripts/tf.sh apply` crea la instancia); `./tools/bin/cloud-sql-proxy.exe --version` sale 0 en el laptop corporativo (AppLocker); `bash scripts/proxy_up.sh` sale 0 con el puerto 54329 abierto; `bash scripts/deploy.sh` sale 0 (si falla por permisos, falta `roles/run.builder` en la cuenta de servicio de Compute por defecto: Terraform lo concede y tarda minutos en propagar); `bash scripts/smoke_cloud.sh panel` sale 0.
- [ ] **Endurecimiento del entorno unico.** `bash scripts/tf.sh fmt` y `bash scripts/tf.sh validate` salen 0; `terraform plan` revisado por una persona; el presupuesto GCP tiene alertas y los jobs del Scheduler existen; la Cloud SQL tiene backups y PITR activos y `deletion_protection` (HA solo si `db_high_availability` se activo); `deploy.yml` autentica sin `credentials_json` y exige aprobacion manual. **No ejecutes `bash scripts/db_stop.sh` salvo antes del lanzamiento: apagar la unica base de datos tumba todo el sistema.**
- [ ] **Wialon (R1).** Con el token real de solo lectura, `uv run lockus wialon-spike --integration <id>` (sin `--fake`) deja filas en `wialon_raw_payloads`; se confirma la jerarquia real de cuentas/recursos, el host (`WIALON_BASE_URL`), el formato del push (macros y `field_mapping`) y los parametros de `avl_evts`; las fixtures sinteticas se sustituyen por capturas redactadas; una notificacion real llega al webhook y produce un `gps_events`.
- [ ] **OpenAI.** Con una llave de proyecto con limite de gasto y el numero de pruebas, la consulta autorizada ejecuta una herramienta y responde con la antiguedad del dato, y la consulta a una unidad sin grant se niega y queda `authorized = false`; se confirma que el modelo elegido soporta tool-calling y los parametros de la Responses API del SDK pinneado.
- [ ] **Secretos (R8).** Los valores de `credential_whatsapp.env` y de cualquier `.env` con tokens reales (Wialon del borrador incluido) se cargaron como secretos de Secret Manager que Cloud Run consume como variables de entorno, y se rotaron si alguna vez se compartieron; el archivo `credential_whatsapp.env` no se commiteo ni se copio ni lo leyo el constructor.
- [ ] **Privacidad.** El aviso de privacidad y los textos de consentimiento (opt-in) los reviso el area legal de Lockus/JOIN antes de enviar el primer mensaje real.
- [ ] **Despliegue y reversa.** Un rollback a la revision anterior de Cloud Run (`gcloud run services update-traffic lockus-platform-api --to-revisions=<revision>=100`) se hizo una vez a proposito; las alertas de DLQ no vacia, silencio de Wialon y ack > 500 ms se dispararon una vez con datos de prueba; un error de prueba llega a Sentry; recorrido solo con teclado y una pasada con lector de pantalla de los flujos criticos (§15); `docs/SALIDA_A_PRODUCCION.md` (lista de lanzamiento) firmado.
- [ ] Los flujos E2E criticos de §13 pasan contra la URL de Cloud Run (identity token) con fakes y, tras su HUMAN CHECK, contra el numero de pruebas con proveedores reales.

**No se ignora ninguna advertencia.** Una advertencia tolerada se vuelve permanente y la siguiente real se esconde en ella.

### 20.2 Risk register

| Risk | Likelihood | Impact | Early signal | Mitigation |
|---|---|---|---|---|
| R1 — La jerarquia/payload real de Wialon no coincide con el supuesto (token del borrador ve 13 cuentas, 1 recurso, 821 unidades; formato del push y `avl_evts` sin leer) | H | H | Spike real devuelve campos distintos; `inbox_events` en `ignored: unknown_unit` | Paso 9: cliente solo lectura, entidad `wialon_accounts` *observed*, payloads crudos redactados, `field_mapping` configurable y replay; HUMAN CHECK de Wialon antes de habilitar `WIALON_MODE=live`. Dueno: JOIN DATA |
| R2 — Costo y politica de WhatsApp (plantillas, categorias, volumen; tarifas MX sin verificar; desde 2026-10-01 los mensajes de servicio sobre el free tier se cobran) | H | H | Mensajes `marketing` o consumo por encima de lo previsto; `cost_status = pending_official_rate` | Consentimiento ANTES de encolar, presupuestos por cliente con `block`, kill switch, modelo de costos 0,1×/1×/10× (paso 18), carga del CSV oficial como HUMAN CHECK, alertas de gasto. Dueno: super_admin |
| R3 — Fuga de ubicacion a la persona equivocada via IA | M | H | `ai_tool_executions.authorized = false` frecuentes; quejas | `authorize_unit_access` deny-by-default con grants del admin, alias `unit_ref` (nunca ids), auditoria de cada llamada, aviso de antiguedad, 6 pruebas negativas obligatorias (un caso por causa de denegacion) (paso 16), herramientas read-only. Dueno: JOIN DATA |
| R4 — Agotamiento de conexiones de Cloud SQL con autoescalado de Cloud Run | M | H | Errores `pool timeout`; `/readyz` 503 | Presupuesto de conexiones (`infra/connection_budget.json` + prueba que falla si se excede), `max_overflow=0`, `max_instance_count` explicito en Terraform (prueba estatica), pooling gestionado NO disponible (Enterprise Plus). Dueno: JOIN DATA |
| R5 — Alertas duplicadas o atrasadas | M | M | Mismo `gps_event` con varios `outbound_messages`; alertas > 30 min | `dedupe_key` idempotente en inbox y outbox, politica stale (default 30 min → `expired`), cooldown por regla. Riesgo residual documentado: el barrido de `sending` puede duplicar un envio si Meta lo recibio y no se guardo el `wamid` |
| R6 — Caida de Meta, Wialon u OpenAI | M | M | Filas `dead`, DLQ, silencio de Wialon, `ai_runs.status = error` | Backoff exponencial con jitter, DLQ tras N intentos, estado visible en Resumen/Salud, mensaje de cortesia y `needs_human`, runbooks (paso 18), simulacros automatizados |
| R7 — Deriva de costo de IA | M | M | `ai_cost_usd` diario sube; cambios de modelo | Topes por cliente/dia, `rate_cards` versionadas, modelo solo por configuracion, `usage_events` por llamada |
| R8 — Exposicion o rotacion de secretos (tokens reales de Wialon en el `.env` del borrador; `credential_whatsapp.env` en la raiz) | M | H | Secretos en `git status`/logs | `.gitignore` y `deny` de lectura; prohibido leer/copiar esos archivos; Secret Manager (secretos expuestos a Cloud Run como variables de entorno); rotacion si se compartieron (HUMAN CHECK); `redact_secrets` en logs |
| R9 — Cuenta o numero de Meta no verificado/aprobado a tiempo | M | H | Plantillas en `PENDING`/`REJECTED`; numero sin verificar | Tarea humana previa a habilitar el proveedor con criterio observable (§20.1); todo el desarrollo y los gates usan `FakeWhatsAppProvider`; modo prueba con `test_numbers` |
| R10 — Alcance: scope creep hacia CFDI, 2FA, temas por cliente o escrituras a Wialon | M | M | PRs con tablas/rutas fuera de §4/§5 | Tabla de Non-Goals de §1 con «el constructor no debe implementar»; paso a paso con `Files` acotados |
| R11 — Dependencias sin verificar o muy nuevas (`openai` 3.x sobre `httpx2`, `react-router` 8, `vite` 8, `uv_build`) | M | M | `uv sync`/`pnpm install` falla o aparece una API distinta | Pines exactos de §11; lo no verificado se instala en su paso y se anota; fallback documentado para `httpx2.ASGITransport`; CI con lockfiles congelados |
| R12 — La Cloud SQL cobra mientras esta encendida (y apagada sigue cobrando almacenamiento e IP publica) | H | M | Factura de GCP mayor a la prevista | Alertas del presupuesto GCP; cifras de costo UNVERIFIED en `docs/COSTOS.md` (una sola linea de instancia); `db_stop.sh` solo antes del lanzamiento. Dueno: JOIN DATA |
| R13 — Pruebas y datos de la aplicacion comparten UNA instancia Cloud SQL | M | H | Datos de `lockus` borrados o una prueba apuntando a la base equivocada | Bases separadas `lockus`/`lockus_test`; `conftest.py` y `load-test` se niegan si el nombre no termina en `_test` o el host no es local; backups + PITR + `deletion_protection`; nunca ejecutar scripts destructivos contra `lockus` |
| R14 — Credenciales reales entran antes al ciclo de desarrollo (BD en la nube) | M | H | Contrasenas en logs, commits o `.env` compartido | Contrasena generada por Terraform, solo en Secret Manager (`lockus-db-password`) y en tu `.env` local (ignorado); `proxy_up.sh` la copia sin imprimirla; los `Verify` no usan secretos de Meta/Wialon/OpenAI |
| R15 — Politicas de organizacion o AppLocker bloquean IP publica, APIs o el proxy en el laptop corporativo | M | H | `terraform apply` o `cloud-sql-proxy --version` falla en el paso 1 o 3 | Prerrequisitos HUMAN CHECK al inicio (§10); probar el proxy en el paso 1; si la IP publica esta bloqueada el plan se detiene y se pide la excepcion al administrador (`--private-ip` no es viable desde un laptop sin red al VPC) |
| R16 — El primer despliegue falla por `roles/run.builder` faltante o tokens de identidad caducos | M | L | `deploy.sh` falla por permisos en el paso 4 | Terraform concede el rol; esperar unos minutos y reintentar; los tokens de gcloud son solo para desarrollo |
| R17 — Un solo entorno: un mal despliegue afecta a todo | M | H | Errores 5xx tras `deploy.sh` | Reversa por revision (`gcloud run services update-traffic lockus-<servicio> --to-revisions=<revision>=100`, runbook del paso 18) y aprobacion manual en el job de deploy; la migracion sigue expand-then-contract |
| R18 — Apagar la base de datos tumba el sistema completo | L | H | Servicios devolviendo 503 en `/readyz` | `db_stop.sh` advierte en su cabecera, en CLAUDE.md y en el runbook: solo antes del lanzamiento; el uptime check de `/readyz` alerta |

### 20.3 Decision log

| # | Decision | Rejected alternative | Why | Would reverse if |
|---|---|---|---|---|
| 1 | Monolito modular Python con 4 entrypoints desde una imagen | Cuatro servicios/repos separados | Un modelo de datos y una base de codigo; escala independiente en Cloud Run | Un servicio necesita otro ciclo de release o lenguaje |
| 2 | Cola en Postgres (`SKIP LOCKED`) + Pub/Sub push + Scheduler | Celery + Redis; colas en memoria | Cloud Run no admite procesos de larga vida; menos piezas; transaccional con los datos | El volumen exige throughput que Postgres no sostiene (> ~100 mensajes/s sostenidos) |
| 3 | Python sincrono de punta a punta | `asyncio` + `asyncpg` | Presupuesto de conexiones exacto y pruebas simples; las dependencias bloqueantes de SDK no estorban | Perfiles muestran que el threadpool es el cuello de botella |
| 4 | Sesiones de servidor propias, sin 2FA/SSO | Clerk/Auth0; JWT | Revocacion inmediata, super_admin y break-glass propios; 2FA diferido por el usuario | Auditoria o un cliente enterprise exigen 2FA/SSO |
| 5 | Aislamiento por `tenant_id` + FK compuestas + repositorios con contexto, sin RLS | RLS de Postgres | Evita `SET LOCAL` por peticion con conexiones agrupadas; la FK compuesta ya impide cruces | Entra el segundo tenant o una auditoria pide defensa en profundidad en BD |
| 6 | Cloud SQL PostgreSQL 18 Enterprise `db-custom-1-3840`, pool por instancia, presupuesto de conexiones | Cloud SQL con pooling gestionado | El pooling gestionado exige Enterprise Plus | El presupuesto de 60 conexiones no alcanza tras la prueba de carga (subir tier) |
| 7 | Responses API de OpenAI con `OPENAI_MODEL` solo por configuracion | Assistants API; IDs en codigo | Assistants se retira el 2026-08-26; cambiar de modelo sin desplegar | OpenAI deprecia la Responses API |
| 8 | Modelo por defecto sugerido `gpt-6.1-terra`; `gpt-6-luna` solo tras prueba de tool-calling | `gpt-6.1-sol` por defecto | Mejor relacion costo/capacidad entre los verificados | La prueba muestra mala calidad o luna soporta herramientas con calidad |
| 9 | Tarifas de WhatsApp MX `pending_official_rate` (sin inventar) | Usar cifras de blogs | Las tarifas oficiales las carga el super_admin; cifras de terceros no son confiables | Meta publica un API/CSV consumible automaticamente |
| 10 | `httpx2` como unico cliente HTTP; transporte falso inyectado | `httpx` 0.28.1 + `respx` | `openai` exige `httpx2`; `httpx` esta obsoleto | `httpx2` carece de `ASGITransport` (entonces `httpx` solo en dev) |
| 11 | TypeScript 5.9.3 | TypeScript 7.x | `typescript-eslint` y `openapi-typescript` aun no lo soportan | Ambos publican soporte |
| 12 | Panel SPA servido por la misma API (mismo origen) | Next.js/otro host | Cookies httpOnly sin CORS; un despliegue menos | El panel necesita SSR/SEO o un CDN propio |
| 13 | Paleta unica; hex ajustados a WCAG AA (§7) | Usar los hex del brief sin ajustar | Tres pares fallaban 4.5:1 en superficies secundarias | Un segundo tenant exige marca propia |
| 14 | Webhook de Wialon autenticado con clave compartida en la URL | Firma HMAC | Wialon no documenta firma de push (no leido) | Wialon ofrece firma o allowlist de IP |
| 15 | Ante BD caida, el ingress respalda en Pub/Sub y responde 200 (503 si tambien falla) | Siempre 503 | No perder eventos; Pub/Sub retiene | La documentacion de Wialon garantiza reintentos del push |
| 16 | Camino B: sin Docker local; UN SOLO entorno GCP; BD = Cloud SQL PostgreSQL 18 `lockus-db` (bases `lockus` y `lockus_test`) via Cloud SQL Auth Proxy | docker compose con postgres:18.6; entornos dev/staging/prod | El usuario no puede instalar Docker y decidio un unico entorno; se prueba y despliega directo en GCP | Docker queda disponible, o se necesita un segundo proyecto (variables de Terraform) |
| 17 | IP publica de Cloud SQL con redes autorizadas vacias (acceso solo por proxy + IAM) | IP privada | `--private-ip` no es viable desde un laptop sin red al VPC | Hay VPN/Interconnect al VPC |
| 18 | Imagen construida por Cloud Build (`gcloud builds submit --tag`) y desplegada con `gcloud run deploy --image` | `gcloud run deploy --source .` por servicio | Una sola construccion para los 4 servicios | `--source` resulta mas simple y fiable |
| 19 | Terraform con estado local (un solo entorno, un solo proyecto) | Bucket remoto desde el dia 1 | Evita un bootstrap extra | Varias personas aplican Terraform |
| 20 | Terraform concede `roles/run.builder` a la cuenta de servicio de Compute | Dejarlo como paso manual | Es el fallo mas comun del primer despliegue y es idempotente | Una politica de organizacion impide conceder el rol |
| 21 | Tier `db-g1-small` con respaldo al custom mas pequeno; `db_high_availability` default `false` | `db-custom-1-3840` + HA desde el inicio | Ahorro de costo con la opcion de HA sin rediseño; PG18 en shared-core no esta confirmado | `terraform apply` rechaza el tier compartido para PG18, o el SLA exige HA |
| 22 | Un solo entorno: no hay produccion separada; habilitar cada proveedor real es HUMAN CHECK | Entornos dev/staging/prod | Decision del usuario; menos costo y operacion | Se necesita aislar datos reales de las pruebas con un segundo proyecto |
| 23 | Presupuesto de conexiones recalculado para `db-g1-small` (50 conexiones): permitido 25, total 18, `DB_POOL_SIZE_MAX` = `pool_size_max` del JSON en cada servicio | Mantener el presupuesto de 100 conexiones | La instancia unica es mas pequena; la aritmetica queda en una sola fuente (`infra/connection_budget.json`) | Se sube el tier (se actualiza el JSON y la prueba lo vuelve a validar) |
| 24 | Estados de entrega de Meta nunca retroceden | Aplicar el ultimo recibido | Meta entrega estados fuera de orden | Meta documenta orden garantizado |
| 25 | Un glob de modulo, o un grupo con llaves dentro de un mismo arbol de directorios del mismo paso, cuenta como UN grupo de archivos en el limite de 5 (igual que la decision 6 de la cabecera) | Mas de 18 pasos | El brief fija el alcance y un dominio amplio; el limite sigue acotando el trabajo por sentada | El constructor reporta pasos que no caben en una sentada (partir) |

### 20.4 What to build next

1. **Confirmar la jerarquia real de Wialon y permitir que cada cliente vincule sus cuentas** — cuando el spike real confirme la jerarquia y Lockus lo pida.
2. **2FA / SSO** — cuando una auditoria o un cliente enterprise lo exija.
3. **Facturacion CFDI, cartera y ERP (etapa 3)** — cuando exista el modelo de precios por cliente y Lockus quiera cobrar desde la plataforma.
4. **Export de facturacion de GCP a BigQuery** — cuando el costo GCP justifique automatizar `infra_cost_entries`.
5. **Temas por cliente y segundo tenant** — cuando haya un segundo tenant contratado (reevaluar RLS, §20.3 #5).

---

*End of blueprint. Build order is §9. Stop when §20.1 is green.*
