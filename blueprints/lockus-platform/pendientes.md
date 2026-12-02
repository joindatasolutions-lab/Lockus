# Pendientes (corte al 2026-12-02, actualizado en el clon nuevo)

Lista de lo que quedo abierto. Se actualiza al cerrar cada punto. La rama `ayuda-wialon-y-catalogo-hardware` esta en GitHub; `blueprints/` esta versionada.

## 1. Paso 22 (`E2-T13`, menu de entrada de WhatsApp)

Estado: cerrado el 2026-12-02 (`E2-T13` en `done`, tag local `step-22-whatsapp-menu`).

- [x] Reparar `node_modules`: clon nuevo en otra maquina, `pnpm install --frozen-lockfile` con OneDrive en pausa (285 paquetes, sin errores).
- [x] Correr el gate del panel: `pnpm web:lint` 0, `pnpm web:typecheck` 0, `pnpm web:test` 235/235 en 20 archivos.
- [x] Con el gate completo en verde: `E2-T13` en `done` en `tasks.json` y tag `step-22-whatsapp-menu` (local; falta subirlo con autorizacion).
- [x] Desplegado el 2026-12-02 con autorizacion del usuario: migraciones `a7c3d91b5e20` y `64d37c9a5f12` aplicadas, 4 servicios en Cloud Run, smoke y `/readyz` en verde.
- Resultado ya verificado: ruff, mypy, `alembic check` limpio, `tests/acceso` 100 pasadas, suite completa 578 pasadas mas 2 corregidas (glosario de `database.md` con `opcion_clave`).

## 2. Piloto con Trasline (ver `notificaciones-wialon.md`, seccion 6.1)

- [x] Codigo de la geocerca (2026-12-02): `mapeo_campos` acepta `geofence`, columna `eventos_gps.geocerca` (migracion `64d37c9a5f12`), fuente `event.geofence` en `rules/render.py` con `sin nombre` si llega vacia. Desplegado el 2026-12-02.
- [ ] Plantillas v2 (textos en `notificaciones-wialon.md`, seccion 4): alta en Meta y aprobacion; `"geofence": "geocerca"` en el mapeo de la integracion LOCKUS; `geocerca=%ZONE%` en las notificaciones de Wialon.
- [ ] Confirmar el cuarto numero (`844218118` tiene 9 digitos; falta uno).
- [ ] Dar de alta los 4 contactos con `opt_in` y evidencia (confirmar con el usuario antes de tocar la BD de produccion).
- [ ] Elegir las unidades iniciales y asignarlas al cliente Trasline (sin asignacion el motor no genera mensajes).
- [ ] Decidir el manejo del modo prueba (`test_numbers`) para el piloto.
- [ ] Crear las reglas `entrada_geocerca` y `salida_geocerca` y las 4 notificaciones de Wialon (LLEGADA/SALIDA LIBERTY y PPG). La URL y la llave se pegan directo en Wialon, nunca en el chat ni en archivos.
- [ ] Prueba de punta a punta con un evento real; decidir zona horaria y presupuesto del cliente.

## 3. Inicio de sesion por WhatsApp con usuario de Wialon (opcion 2, aun sin paso)

Decision del usuario (2026-12-02): la opcion 2 (inicio de sesion alojado en Wialon que devuelve un token) es la direccion, con la opcion 1 (usuario y contrasena propios de Lockus) vigente mientras tanto. No es un paso todavia: primero la prueba.

- [ ] Correr `scripts/probar_wialon_usuario.py` (solo lectura) con el token actual de LOCKUS: verifica si ese usuario ve todas las cuentas y unidades. Sin `account_id` en los recursos, la deteccion de cuentas de `discovery.py` no serviria.
- [ ] Correr el mismo script con el token de un usuario de un cliente que no sea administrador: debe salir solo su cuenta y sus unidades.
- [ ] Verificar contra la documentacion vigente de Wialon el inicio de sesion alojado (URL, parametros, permisos del token, subusuarios). No esta verificado.
- [ ] Con los resultados, escribir el paso nuevo. Idea de diseno: cruzar la cuenta de Wialon con `cuentas_wialon.id_cliente` y con las unidades asignadas; `authorize_unit_access` sigue deny-by-default (interseccion de Wialon, asignacion en Lockus y `opt_in`). Habria que ampliar `ALLOWED_SERVICES` y revisar la regla 2 de `CLAUDE.md`.

## 4. Repositorio y secretos

- [ ] Revisar `docs/base_conocimiento/Lockus_Wialon_RAG_V2_Proyecto/lockus_wialon_rag_v2/.env.example`: la linea 3 (`WIALON_TOKEN`) trae un valor que no parece marcador. Si es un token real, rotarlo en Wialon y poner un marcador; despues agregarlo al repositorio. Esta fuera del commit.
- [x] `blueprints/` se versiona (2026-12-02): se quito la regla de `.gitignore`. `tasks.json` marca en `done` los pasos 1 a 22 (cada uno tiene su commit `E1-Tx`/`E2-Tx`; el `E1-T3` es "step 03: infra").
- [ ] En GitHub solo existe la rama `ayuda-wialon-y-catalogo-hardware`; falta `main` o un Pull Request. Los commits del 2026-12-02 (4d46778 a 7946b3d y los siguientes) y el tag `step-22-whatsapp-menu` no se pudieron subir: push con 403, la cuenta `jcamacho97` no tiene escritura en `joindatasolutions-lab/Lockus`.
- [ ] Reinstalar dependencias de Python si `uv run` sigue fallando (trampolin y `dist-info`); mientras tanto se usa `.venv/Scripts/python.exe` con `PYTHONPATH=src`.
- [ ] Los tags `step-01` a `step-21` no existen en GitHub (solo se creo `step-22-whatsapp-menu` en el clon nuevo). Si se necesitan como puntos de regreso, recrearlos sobre los commits `E1-Tx`/`E2-Tx`.

## 5. Sin cambios ni pendientes de codigo en

Delegacion a Codex: el paso 22 fallo dos veces en Codex (sandbox de Git Bash en Windows) y regreso a Claude segun `CLAUDE.md`; no se insiste una tercera vez.
