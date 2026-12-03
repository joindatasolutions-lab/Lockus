# Pendientes (corte al 2026-12-02, actualizado en el clon nuevo)

Lista de lo que quedo abierto. Se actualiza al cerrar cada punto. La rama `ayuda-wialon-y-catalogo-hardware` esta en GitHub; `blueprints/` esta versionada.

## Acceso por Wialon (paso 23)

- Decisión del 2026-12-03. Todo usuario válido de Wialon entra al agente, incluso si su alcance queda vacío. El chat usa las unidades visibles al iniciar sesión que existen en el inventario de la organización. El cliente se resuelve por asociación explícita del usuario, por cuenta Wialon vía `bact` o por aprovisionamiento automático de la cuenta y su cliente. Las asignaciones siguen sirviendo a las alertas. El retorno repetido durante los diez minutos posteriores al canje muestra el resultado guardado.

## Importación de inventario Wialon

- El importador liga las unidades por `bact` y muestra cuántas se ligaron y cuántas pertenecen a cuentas no visibles. Queda pendiente validar esos conteos con la simulación autorizada.
- Con `--create-customers`, el importador deja vigentes las asignaciones de las unidades con cuenta visible según Wialon y audita los cambios. La simulación muestra las altas, reasignaciones y asignaciones sin cambio antes de revertir la transacción.

- [ ] Con autorización para producción, ejecutar `uv run lockus wialon-import --integration <uuid> --create-customers --dry-run` y revisar el resumen. Con el resumen validado, repetir sin `--dry-run` para guardar las cuentas, sincronizar las unidades y vincular los clientes. El vínculo administrativo de TXI SISTEMAS debe conservarse.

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

## 3. Paso 23. Inicio de sesion por WhatsApp con Wialon

Paso 23 desplegado (0d54a3d y 85d184b). La prueba real confirmo que Wialon devuelve `access_hash` y `svc_error=0`. La correccion local ignora `wialon_sdk_url` y usa `WIALON_BASE_URL`. El menu tiene tres opciones y el acceso del paso 20 sigue disponible mediante el atajo administrativo `ACCESO`.

- [x] Detectar cuentas de Wialon mediante `bact` y `flags=0x5`, con inventario sintetico equivalente.
- [x] Conectar el enlace de WhatsApp, el canje AuthHash en ingress, el consentimiento de chat y la sesion con alcance. BAJA revoca la sesion y el consentimiento.
- [ ] Tras autorizar migracion y despliegue, verificar en produccion la correccion del retorno, vista previa, exito y rechazo, unidades visibles, entrega por WhatsApp y BAJA. Confirmar la URL publica de ingress y el acceso con credenciales Lockus.

Decisión del 2026-12-03. Los mensajes fijos de acceso se encolan dentro de la ventana de 24 h sin tope diario. Cada solicitud de acceso a Wialon emite un enlace de un solo uso que vence en 10 minutos. El atajo `ACCESO usuario contraseña` conserva el bloqueo de 30 minutos por intentos fallidos.

- [ ] Limpieza futura del esquema. Retirar con una migración las columnas `mensajes_acceso` y `mensajes_desde` de `estados_acceso_whatsapp`, que ya no se usan en el flujo.

## 4. Repositorio y secretos

- [ ] Revisar `docs/base_conocimiento/Lockus_Wialon_RAG_V2_Proyecto/lockus_wialon_rag_v2/.env.example`: la linea 3 (`WIALON_TOKEN`) trae un valor que no parece marcador. Si es un token real, rotarlo en Wialon y poner un marcador; despues agregarlo al repositorio. Esta fuera del commit.
- [x] `blueprints/` se versiona (2026-12-02): se quito la regla de `.gitignore`. `tasks.json` marca en `done` los pasos 1 a 22 (cada uno tiene su commit `E1-Tx`/`E2-Tx`; el `E1-T3` es "step 03: infra").
- [ ] En GitHub solo existe la rama `ayuda-wialon-y-catalogo-hardware`; falta `main` o un Pull Request. Los commits se subieron a GitHub con la cuenta joindatasolutions-lab.
- [ ] Reinstalar dependencias de Python si `uv run` sigue fallando (trampolin y `dist-info`); mientras tanto se usa `.venv/Scripts/python.exe` con `PYTHONPATH=src`.
- [ ] Los tags `step-01` a `step-21` no existen en GitHub (solo se creo `step-22-whatsapp-menu` en el clon nuevo). Si se necesitan como puntos de regreso, recrearlos sobre los commits `E1-Tx`/`E2-Tx`.

## 5. Sin cambios ni pendientes de codigo en

Delegacion a Codex: el paso 22 fallo dos veces en Codex (sandbox de Git Bash en Windows) y regreso a Claude segun `CLAUDE.md`; no se insiste una tercera vez.
