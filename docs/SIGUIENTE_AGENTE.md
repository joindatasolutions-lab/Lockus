# Guía para el siguiente agente (corte 2026-12-03)

Lee primero `CLAUDE.md` (reglas, capas, no negociables y "Reparto con Codex") y despues `blueprints/lockus-platform/pendientes.md` (lista completa con casillas). Este archivo es el orden de trabajo.

## Dónde quedó todo

- Rama: `ayuda-wialon-y-catalogo-hardware`, subida a `origin` (https://github.com/joindatasolutions-lab/Lockus.git). No existe `main` en el remoto. Los commits se subieron a GitHub con la cuenta joindatasolutions-lab.
- Paso 22 (`E2-T13`): cerrado el 2026-12-02 en un clon nuevo (gate del panel en verde, `E2-T13` en `done`, tag local `step-22-whatsapp-menu`).
- Geocerca para el piloto Trasline (D16): codigo hecho el 2026-12-02 (campo `geofence` en el mapeo, columna `eventos_gps.geocerca` con la migracion `64d37c9a5f12`, fuente `event.geofence` en `rules/render.py`, plantillas v2 en `scripts/crear_plantillas_meta.py`). Con commit y desplegado.
- Verificado: ruff, format, mypy, `alembic check` limpio, suite completa de Python (578 pasadas, mas 2 de esquema corregidas con una fila en `.claude/rules/database.md`), `tests/acceso` 100 pasadas.
- Verificado el 2026-12-02 en el clon nuevo: gate del panel (`pnpm web:lint`, `pnpm web:typecheck`, `pnpm web:test` 235/235) y gate de Python con `scripts/test.ps1` (682 pasadas en unos 7 minutos).
- Desplegado el 2026-12-02: migraciones `a7c3d91b5e20` y `64d37c9a5f12` aplicadas a la BD unica, 4 servicios en Cloud Run, smoke y `/readyz` en verde. El menu de WhatsApp y la geocerca ya corren en produccion.

- Decisión del 2026-12-03. Los mensajes fijos de acceso mantienen su ventana de 24 h y se encolan sin tope diario. Cada solicitud de acceso a Wialon emite un enlace de un solo uso que vence en 10 minutos. El atajo `ACCESO usuario contraseña` conserva el bloqueo de 30 minutos por intentos fallidos. La limpieza de las columnas del conteo quedó en `pendientes.md`.

- Decisión del 2026-12-03. Todo usuario válido de Wialon entra al agente, incluso si su alcance queda vacío. El chat usa las unidades visibles al iniciar sesión que existen en el inventario de la organización. El cliente se resuelve por asociación explícita del usuario, por cuenta Wialon vía `bact` o por aprovisionamiento automático de la cuenta y su cliente. Las asignaciones siguen sirviendo a las alertas. El retorno repetido durante los diez minutos posteriores al canje muestra el resultado guardado.

## Importación de cuentas y unidades de Wialon

El 2026-12-03, la versión 4 del secreto `lockus-wialon-token` en Secret Manager reemplazó el token de LOCKUS DESARROLLO. La versión 4 corresponde al usuario LOCKUS SISTEMAS (ID 601707666, cuenta 601707667). Tiene acceso a 62 cuentas, 893 unidades, 166 usuarios y 108 grupos. Los cuatro servicios de Cloud Run se reiniciaron para cargarla. El usuario carga el token desde su consola con `gcloud secrets versions add`. El token nunca se guarda en archivos ni se comparte en el chat.

La consulta de descubrimiento pedía las unidades con flags `1`. La respuesta omitía `bact` y ninguna unidad quedaba ligada a su cuenta. La consulta corregida usa flags `0x5` (commits `54b99b9` y `0e90133`).

Por decisión del usuario, el 2026-12-03 se ejecutó en producción `lockus wialon-import --create-customers`. Primero se revisó el resumen con `--dry-run`. Luego se ejecutó sin esa opción para guardar los cambios.

- Las 62 cuentas de Wialon quedaron vinculadas a un cliente cada una. Se crearon 61 clientes y se reutilizó TXI SISTEMAS.
- Lockus quedó con 894 unidades. De ellas, 893 están ligadas a su cuenta. La restante dejó de estar visible en Wialon y quedó sin asignación vigente.
- Quedaron 893 asignaciones vigentes. Hubo 890 nuevas y 3 reasignaciones desde «Cliente de prueba» al cliente de su cuenta real en Wialon. Ninguna unidad tiene dos asignaciones vigentes. No se envió ningún mensaje.
- Hay 14 clientes con unidades. Los mayores son ARCO TRACKING (299), LOCKUS GPS (288), AURA PROYECTOS SUSTENTABLES (154), POTENCIA-SATELITAL (37) y TXI SISTEMAS (32). Hay 49 clientes sin unidades propias en Wialon.

La importación es manual. Para revisar otra ejecución antes de guardar cambios, usa `uv run lockus wialon-import --integration <uuid> --create-customers --dry-run`. Los pendientes de importación están en [pendientes.md](../blueprints/lockus-platform/pendientes.md#importación-de-inventario-wialon).

## Haz esto, en este orden

1. **Hecho el 2026-12-02:** panel reparado, paso 22 cerrado y desplegado junto con la geocerca. Para desplegar de nuevo: `bash scripts/proxy_up.sh`, `uv run alembic upgrade head`, `bash scripts/deploy.sh`, `bash scripts/smoke_cloud.sh panel`, `bash scripts/proxy_down.sh` (en Windows con `C:\Program Files\Git\bin\bash.exe` y `.venv\Scripts` al inicio del PATH). Solo con autorizacion del usuario.
2. **Piloto Trasline** (detalle en `blueprints/lockus-platform/notificaciones-wialon.md`, seccion 6.1). Orden sugerido: plantilla v2 con la geocerca (`%ZONE%`, `mapeo_campos`, fuente del parametro en `rules/render.py`, alta y aprobacion en Meta) -> confirmar el cuarto numero (`844218118` tiene 9 digitos) -> contactos con `opt_in` y evidencia -> unidades iniciales asignadas al cliente -> reglas `entrada_geocerca` y `salida_geocerca` -> 4 notificaciones de Wialon -> prueba con un evento real.
3. **Paso 23.** La prueba real del paso desplegado confirmo que Wialon devuelve `access_hash` con `svc_error=0`. La correccion usa `WIALON_BASE_URL` e ignora `wialon_sdk_url`. Cada enlace guarda la opcion elegida mediante la migracion `d31b36e8816a`. Tras autorizar migracion y despliegue, verificar la vista previa, el exito y rechazo del retorno, la respuesta por opcion, las unidades visibles, BAJA y el atajo administrativo `ACCESO`.

## No hagas

- No leas, imprimas ni copies `credential_whatsapp.env`, `.env` ni tokens. El usuario carga los secretos en Secret Manager con sus scripts.
- No ejecutes nada destructivo contra la base `lockus` ni apagues la BD. Las pruebas solo corren contra bases `*_test` (`scripts/test.ps1` o un PostgreSQL temporal local).
- No hagas deploy, push ni cambios en produccion sin que el usuario lo autorice en ese momento.
- No agregues `docs/base_conocimiento/Lockus_Wialon_RAG_V2_Proyecto/lockus_wialon_rag_v2/.env.example` al repositorio hasta que el usuario confirme que su `WIALON_TOKEN` (linea 3) es un marcador y no un token real; si es real, que lo rote.

## Trucos del entorno (Windows + OneDrive)

- Si `uv run` falla con "uv trampoline" o `dist-info`, usa `.venv/Scripts/python.exe -m <modulo>` con `PYTHONPATH=src`.
- Pruebas de Python: PostgreSQL temporal local con `tools/postgresql/pgsql/bin` (`initdb`, `pg_ctl`) en un puerto libre y `TEST_DATABASE_URL` apuntando a una base `*_test`; la suite completa tarda cerca de 7 minutos.
- Codex: todo el trabajo se le pasa a Codex con `codex exec` (ver "Reparto con Codex" en `CLAUDE.md`); Claude solo planea y revisa. El subagente `codex-rescue` no funciona en esta maquina (necesita Bash).
- Argumentos de programas nativos sin `/` inicial (Git Bash los reescribe).

## Archivos clave del paso 22

`src/lockus/messaging/access.py`, `access_menu.py`, `access_menu.json`, `access_texts.json`, `src/lockus/db/models/whatsapp_access.py`, `migrations/versions/a7c3d91b5e20_whatsapp_access_menu_option.py`, `tests/acceso/`. El menu es dato: agregar una opcion es editar `access_menu.json` (numeros consecutivos desde 1, claves unicas).
