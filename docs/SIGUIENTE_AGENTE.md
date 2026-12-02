# Guia para el siguiente agente (corte 2026-12-02)

Lee primero `CLAUDE.md` (reglas, capas, no negociables y "Reparto con Codex") y despues `blueprints/lockus-platform/pendientes.md` (lista completa con casillas). Este archivo es el orden de trabajo.

## Donde quedo todo

- Rama: `ayuda-wialon-y-catalogo-hardware`, subida a `origin` (https://github.com/joindatasolutions-lab/Lockus.git). No existe `main` en el remoto.
- Paso 22 (`E2-T13`, saludo y menu numerado antes de pedir usuario y contrasena): codigo y pruebas de Python terminados. En `tasks.json` sigue `pending` y no tiene tag.
- Verificado: ruff, format, mypy, `alembic check` limpio, suite completa de Python (578 pasadas, mas 2 de esquema corregidas con una fila en `.claude/rules/database.md`), `tests/acceso` 100 pasadas.
- No verificado: el gate del panel (`pnpm web:lint`, `pnpm web:typecheck`, `pnpm web:test`). `node_modules` esta corrupto en la maquina del usuario.
- No desplegado. Nada de lo de hoy corre en la nube.

## Haz esto, en este orden

1. **Reparar el panel.** Pide al usuario ejecutar a mano `rm -rf node_modules frontend/node_modules`, luego `pnpm install --frozen-lockfile`, con OneDrive en pausa (el borrado fue denegado por permisos; no lo rodees). Despues corre el gate del panel.
2. **Cerrar el paso 22.** Con el gate completo en verde: `E2-T13` a `done` en `tasks.json` y tag `step-22-whatsapp-menu`. Nunca marques hecho con una verificacion fallando (regla 6).
3. **Desplegar solo si el usuario lo pide** (`bash scripts/deploy.sh`). Avisale antes: todo remitente sin sesion vera el saludo y el menu, el tope de mensajes de acceso por dia pasa de 6 a 10 y se aplica la migracion `a7c3d91b5e20` a la BD unica.
4. **Piloto Trasline** (detalle en `blueprints/lockus-platform/notificaciones-wialon.md`, seccion 6.1). Orden sugerido: plantilla v2 con la geocerca (`%ZONE%`, `mapeo_campos`, fuente del parametro en `rules/render.py`, alta y aprobacion en Meta) -> confirmar el cuarto numero (`844218118` tiene 9 digitos) -> contactos con `opt_in` y evidencia -> unidades iniciales asignadas al cliente -> reglas `entrada_geocerca` y `salida_geocerca` -> 4 notificaciones de Wialon -> prueba con un evento real.
5. **Login con Wialon (opcion 2).** Pide al usuario correr `scripts/probar_wialon_usuario.py` con el token de LOCKUS y con el de un usuario de cliente no administrador, y que te pase solo los conteos y los avisos. Verifica la documentacion vigente de Wialon antes de escribir el paso. Hasta entonces la opcion 1 (usuario y contrasena de Lockus) sigue vigente.

## No hagas

- No leas, imprimas ni copies `credential_whatsapp.env`, `.env` ni tokens. El usuario carga los secretos en Secret Manager con sus scripts.
- No ejecutes nada destructivo contra la base `lockus` ni apagues la BD. Las pruebas solo corren contra bases `*_test` (`scripts/test.ps1` o un PostgreSQL temporal local).
- No hagas deploy, push ni cambios en produccion sin que el usuario lo autorice en ese momento.
- No agregues `docs/base_conocimiento/Lockus_Wialon_RAG_V2_Proyecto/lockus_wialon_rag_v2/.env.example` al repositorio hasta que el usuario confirme que su `WIALON_TOKEN` (linea 3) es un marcador y no un token real; si es real, que lo rote.

## Trucos del entorno (Windows + OneDrive)

- Si `uv run` falla con "uv trampoline" o `dist-info`, usa `.venv/Scripts/python.exe -m <modulo>` con `PYTHONPATH=src`.
- Pruebas de Python: PostgreSQL temporal local con `tools/postgresql/pgsql/bin` (`initdb`, `pg_ctl`) en un puerto libre y `TEST_DATABASE_URL` apuntando a una base `*_test`; la suite completa tarda cerca de 45 minutos.
- Codex (`codex-rescue`): fallo dos veces con el paso 22 por el sandbox de Git Bash en Windows (Win32 error 5), asi que esa tarea regreso a Claude. No insistas con la misma tarea; si lo usas para otra, cuenta al usuario que le pediste y que volvio, y revisa todo.
- Argumentos de programas nativos sin `/` inicial (Git Bash los reescribe).

## Archivos clave del paso 22

`src/lockus/messaging/access.py`, `access_menu.py`, `access_menu.json`, `access_texts.json`, `src/lockus/db/models/whatsapp_access.py`, `migrations/versions/a7c3d91b5e20_whatsapp_access_menu_option.py`, `tests/acceso/`. El menu es dato: agregar una opcion es editar `access_menu.json` (numeros consecutivos desde 1, claves unicas).
