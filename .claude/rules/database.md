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


## Nombres en espanol

Decision: solo los identificadores fisicos de la BD se escriben en espanol,
snake_case, ASCII, sin acentos ni enes. Python (clases, funciones y atributos),
rutas, JSON, errores y valores de datos siguen en ingles: `super_admin`, `admin`,
`active`, `authz.denied`, `opt_in` y `lockus.allow_purge` no se traducen.
`alembic_version` y los objetos de PostgreSQL/extensiones no se renombran.
Las referencias inglesas anteriores en estas reglas describen conceptos o
atributos Python; para nombres fisicos SQL prevalece esta seccion.

Tenant se llama `organizacion` (tabla `organizaciones`), la organizacion que
contrata la plataforma; customer se llamara `cliente` (tabla futura `clientes`),
un cliente de esa organizacion. Asi ambos conceptos no se confunden.

Vocabulario: acceso para login, permiso de emergencia para break-glass,
credencial para token de sesion, huella para hash, cifrada para encrypted,
correo para email, motivo para reason y registro de auditoria para audit log.
Se conservan las siglas tecnicas internacionales `id`, `ip`, `url`, `csrf` y
los nombres de producto `Meta`/`WhatsApp`; `id` e `ip` no requieren renombre.
Fechas: `creado_en`, `actualizado_en`, `revocado_en`, `vence_en`; FK: `id_<entidad>`.
Tablas en plural; las columnas describen un dato singular. Esta convencion
tambien rige las tablas nuevas de los pasos 7-18, incluidos indices y SQL manual.

Convencion (nombres completos de hasta 63 bytes, sin truncamiento implicito):
`cp_<tabla>` (PK), `cf_<tabla>_<primera_columna>_<tabla_referida>` (FK),
`un_<tabla>_<primera_columna>` (UNIQUE), `com_<tabla>_<regla>` (CHECK),
`ob_<tabla>_<columna>` (NOT NULL de PostgreSQL 18),
`idx_<tabla>_<primera_columna>` (indice), `dis_<tabla>_<proposito>` (trigger),
funciones SQL con verbo y objeto en espanol. Un indice UNIQUE usa `un_`;
indices de expresion, parciales o compuestos pueden usar el proposito documentado.
Las PK/UNIQUE renombran tambien su indice de respaldo. NOT NULL se renombra
manualmente en Alembic porque SQLAlchemy no lo representa como objeto con nombre.
CHECK usa columnas fisicas en espanol y conserva los literales de datos en ingles.
Las funciones append-only usan `TG_TABLE_NAME`: el mensaje incorpora el nombre
fisico vigente sin referencias literales a tablas/columnas.

Glosario normativo completo del nucleo. `restriccion` incluye PK/FK/UNIQUE/CHECK;
`obligatorio` corresponde a NOT NULL. Los indices de respaldo comparten el nombre
de su PK/UNIQUE. Las pruebas leen esta tabla para obtener sus expectativas.

| Tipo | Ingles | Espanol |
|---|---|---|
| tabla | `tenants` | `organizaciones` |
| columna | `tenants.slug` | `organizaciones.identificador_url` |
| columna | `tenants.name` | `organizaciones.nombre` |
| columna | `tenants.status` | `organizaciones.estado` |
| columna | `tenants.test_mode` | `organizaciones.modo_prueba` |
| columna | `tenants.meta_waba_id` | `organizaciones.id_cuenta_whatsapp_meta` |
| columna | `tenants.meta_phone_number_id` | `organizaciones.id_numero_telefono_meta` |
| columna | `tenants.default_timezone` | `organizaciones.zona_horaria_predeterminada` |
| columna | `tenants.id` | `organizaciones.id` |
| columna | `tenants.created_at` | `organizaciones.creado_en` |
| columna | `tenants.updated_at` | `organizaciones.actualizado_en` |
| tabla | `users` | `usuarios` |
| columna | `users.tenant_id` | `usuarios.id_organizacion` |
| columna | `users.email` | `usuarios.correo` |
| columna | `users.display_name` | `usuarios.nombre_visible` |
| columna | `users.password_hash` | `usuarios.huella_contrasena` |
| columna | `users.password_encrypted` | `usuarios.contrasena_cifrada` |
| columna | `users.role` | `usuarios.rol` |
| columna | `users.is_active` | `usuarios.activo` |
| columna | `users.can_use_test_mode` | `usuarios.puede_usar_modo_prueba` |
| columna | `users.must_change_password` | `usuarios.debe_cambiar_contrasena` |
| columna | `users.last_login_at` | `usuarios.ultimo_acceso_en` |
| columna | `users.id` | `usuarios.id` |
| columna | `users.created_at` | `usuarios.creado_en` |
| columna | `users.updated_at` | `usuarios.actualizado_en` |
| tabla | `sessions` | `sesiones` |
| columna | `sessions.user_id` | `sesiones.id_usuario` |
| columna | `sessions.tenant_id` | `sesiones.id_organizacion` |
| columna | `sessions.token_hash` | `sesiones.huella_credencial` |
| columna | `sessions.csrf_hash` | `sesiones.huella_csrf` |
| columna | `sessions.last_seen_at` | `sesiones.ultima_actividad_en` |
| columna | `sessions.idle_expires_at` | `sesiones.vence_por_inactividad_en` |
| columna | `sessions.absolute_expires_at` | `sesiones.vence_absolutamente_en` |
| columna | `sessions.revoked_at` | `sesiones.revocado_en` |
| columna | `sessions.ip` | `sesiones.ip` |
| columna | `sessions.user_agent` | `sesiones.agente_usuario` |
| columna | `sessions.id` | `sesiones.id` |
| columna | `sessions.created_at` | `sesiones.creado_en` |
| tabla | `login_attempts` | `intentos_acceso` |
| columna | `login_attempts.email_lower` | `intentos_acceso.correo_minusculas` |
| columna | `login_attempts.ip` | `intentos_acceso.ip` |
| columna | `login_attempts.succeeded` | `intentos_acceso.exitoso` |
| columna | `login_attempts.attempted_at` | `intentos_acceso.intentado_en` |
| columna | `login_attempts.id` | `intentos_acceso.id` |
| tabla | `audit_log` | `registros_auditoria` |
| columna | `audit_log.tenant_id` | `registros_auditoria.id_organizacion` |
| columna | `audit_log.actor_user_id` | `registros_auditoria.id_usuario_actor` |
| columna | `audit_log.actor_role` | `registros_auditoria.rol_actor` |
| columna | `audit_log.action` | `registros_auditoria.accion` |
| columna | `audit_log.entity_type` | `registros_auditoria.tipo_entidad` |
| columna | `audit_log.entity_id` | `registros_auditoria.id_entidad` |
| columna | `audit_log.request_id` | `registros_auditoria.id_solicitud` |
| columna | `audit_log.ip` | `registros_auditoria.ip` |
| columna | `audit_log.detail` | `registros_auditoria.detalle` |
| columna | `audit_log.id` | `registros_auditoria.id` |
| columna | `audit_log.created_at` | `registros_auditoria.creado_en` |
| tabla | `system_settings` | `ajustes_sistema` |
| columna | `system_settings.key` | `ajustes_sistema.clave` |
| columna | `system_settings.value` | `ajustes_sistema.valor` |
| columna | `system_settings.updated_by` | `ajustes_sistema.actualizado_por` |
| columna | `system_settings.updated_at` | `ajustes_sistema.actualizado_en` |
| tabla | `break_glass_grants` | `permisos_emergencia` |
| columna | `break_glass_grants.tenant_id` | `permisos_emergencia.id_organizacion` |
| columna | `break_glass_grants.granted_to_user_id` | `permisos_emergencia.id_usuario_beneficiario` |
| columna | `break_glass_grants.reason` | `permisos_emergencia.motivo` |
| columna | `break_glass_grants.expires_at` | `permisos_emergencia.vence_en` |
| columna | `break_glass_grants.revoked_at` | `permisos_emergencia.revocado_en` |
| columna | `break_glass_grants.id` | `permisos_emergencia.id` |
| columna | `break_glass_grants.created_at` | `permisos_emergencia.creado_en` |
| restriccion | `login_attempts.pk_login_attempts` | `intentos_acceso.cp_intentos_acceso` |
| obligatorio | `login_attempts.login_attempts_email_lower_not_null` | `intentos_acceso.ob_intentos_acceso_correo_minusculas` |
| obligatorio | `login_attempts.login_attempts_succeeded_not_null` | `intentos_acceso.ob_intentos_acceso_exitoso` |
| obligatorio | `login_attempts.login_attempts_attempted_at_not_null` | `intentos_acceso.ob_intentos_acceso_intentado_en` |
| obligatorio | `login_attempts.login_attempts_id_not_null` | `intentos_acceso.ob_intentos_acceso_id` |
| restriccion | `tenants.ck_tenants_slug` | `organizaciones.com_organizaciones_identificador_url` |
| restriccion | `tenants.ck_tenants_status` | `organizaciones.com_organizaciones_estado` |
| restriccion | `tenants.pk_tenants` | `organizaciones.cp_organizaciones` |
| restriccion | `tenants.uq_tenants_meta_phone_number_id` | `organizaciones.un_organizaciones_id_numero_telefono_meta` |
| restriccion | `tenants.uq_tenants_slug` | `organizaciones.un_organizaciones_identificador_url` |
| obligatorio | `tenants.tenants_slug_not_null` | `organizaciones.ob_organizaciones_identificador_url` |
| obligatorio | `tenants.tenants_name_not_null` | `organizaciones.ob_organizaciones_nombre` |
| obligatorio | `tenants.tenants_status_not_null` | `organizaciones.ob_organizaciones_estado` |
| obligatorio | `tenants.tenants_test_mode_not_null` | `organizaciones.ob_organizaciones_modo_prueba` |
| obligatorio | `tenants.tenants_default_timezone_not_null` | `organizaciones.ob_organizaciones_zona_horaria_predeterminada` |
| obligatorio | `tenants.tenants_id_not_null` | `organizaciones.ob_organizaciones_id` |
| obligatorio | `tenants.tenants_created_at_not_null` | `organizaciones.ob_organizaciones_creado_en` |
| obligatorio | `tenants.tenants_updated_at_not_null` | `organizaciones.ob_organizaciones_actualizado_en` |
| restriccion | `users.ck_users_role` | `usuarios.com_usuarios_rol` |
| restriccion | `users.ck_users_role_tenant` | `usuarios.com_usuarios_rol_organizacion` |
| restriccion | `users.fk_users_tenant_id_tenants` | `usuarios.cf_usuarios_id_organizacion_organizaciones` |
| restriccion | `users.pk_users` | `usuarios.cp_usuarios` |
| restriccion | `users.uq_users_tenant_id` | `usuarios.un_usuarios_id_organizacion` |
| obligatorio | `users.users_email_not_null` | `usuarios.ob_usuarios_correo` |
| obligatorio | `users.users_display_name_not_null` | `usuarios.ob_usuarios_nombre_visible` |
| obligatorio | `users.users_password_hash_not_null` | `usuarios.ob_usuarios_huella_contrasena` |
| obligatorio | `users.users_role_not_null` | `usuarios.ob_usuarios_rol` |
| obligatorio | `users.users_is_active_not_null` | `usuarios.ob_usuarios_activo` |
| obligatorio | `users.users_can_use_test_mode_not_null` | `usuarios.ob_usuarios_puede_usar_modo_prueba` |
| obligatorio | `users.users_must_change_password_not_null` | `usuarios.ob_usuarios_debe_cambiar_contrasena` |
| obligatorio | `users.users_id_not_null` | `usuarios.ob_usuarios_id` |
| obligatorio | `users.users_created_at_not_null` | `usuarios.ob_usuarios_creado_en` |
| obligatorio | `users.users_updated_at_not_null` | `usuarios.ob_usuarios_actualizado_en` |
| restriccion | `audit_log.fk_audit_log_actor_user_id_users` | `registros_auditoria.cf_registros_auditoria_id_usuario_actor_usuarios` |
| restriccion | `audit_log.fk_audit_log_tenant_id_tenants` | `registros_auditoria.cf_registros_auditoria_id_organizacion_organizaciones` |
| restriccion | `audit_log.pk_audit_log` | `registros_auditoria.cp_registros_auditoria` |
| obligatorio | `audit_log.audit_log_action_not_null` | `registros_auditoria.ob_registros_auditoria_accion` |
| obligatorio | `audit_log.audit_log_detail_not_null` | `registros_auditoria.ob_registros_auditoria_detalle` |
| obligatorio | `audit_log.audit_log_id_not_null` | `registros_auditoria.ob_registros_auditoria_id` |
| obligatorio | `audit_log.audit_log_created_at_not_null` | `registros_auditoria.ob_registros_auditoria_creado_en` |
| restriccion | `break_glass_grants.ck_break_glass_grants_reason` | `permisos_emergencia.com_permisos_emergencia_motivo` |
| restriccion | `break_glass_grants.ck_break_glass_grants_window` | `permisos_emergencia.com_permisos_emergencia_ventana` |
| restriccion | `break_glass_grants.fk_break_glass_grants_granted_to_user_id_users` | `permisos_emergencia.cf_permisos_emergencia_id_usuario_beneficiario_usuarios` |
| restriccion | `break_glass_grants.fk_break_glass_grants_tenant_id_tenants` | `permisos_emergencia.cf_permisos_emergencia_id_organizacion_organizaciones` |
| restriccion | `break_glass_grants.pk_break_glass_grants` | `permisos_emergencia.cp_permisos_emergencia` |
| obligatorio | `break_glass_grants.break_glass_grants_tenant_id_not_null` | `permisos_emergencia.ob_permisos_emergencia_id_organizacion` |
| obligatorio | `break_glass_grants.break_glass_grants_granted_to_user_id_not_null` | `permisos_emergencia.ob_permisos_emergencia_id_usuario_beneficiario` |
| obligatorio | `break_glass_grants.break_glass_grants_reason_not_null` | `permisos_emergencia.ob_permisos_emergencia_motivo` |
| obligatorio | `break_glass_grants.break_glass_grants_expires_at_not_null` | `permisos_emergencia.ob_permisos_emergencia_vence_en` |
| obligatorio | `break_glass_grants.break_glass_grants_id_not_null` | `permisos_emergencia.ob_permisos_emergencia_id` |
| obligatorio | `break_glass_grants.break_glass_grants_created_at_not_null` | `permisos_emergencia.ob_permisos_emergencia_creado_en` |
| restriccion | `sessions.fk_sessions_tenant_id_tenants` | `sesiones.cf_sesiones_id_organizacion_organizaciones` |
| restriccion | `sessions.fk_sessions_user_id_users` | `sesiones.cf_sesiones_id_usuario_usuarios` |
| restriccion | `sessions.pk_sessions` | `sesiones.cp_sesiones` |
| restriccion | `sessions.uq_sessions_token_hash` | `sesiones.un_sesiones_huella_credencial` |
| obligatorio | `sessions.sessions_user_id_not_null` | `sesiones.ob_sesiones_id_usuario` |
| obligatorio | `sessions.sessions_token_hash_not_null` | `sesiones.ob_sesiones_huella_credencial` |
| obligatorio | `sessions.sessions_csrf_hash_not_null` | `sesiones.ob_sesiones_huella_csrf` |
| obligatorio | `sessions.sessions_last_seen_at_not_null` | `sesiones.ob_sesiones_ultima_actividad_en` |
| obligatorio | `sessions.sessions_idle_expires_at_not_null` | `sesiones.ob_sesiones_vence_por_inactividad_en` |
| obligatorio | `sessions.sessions_absolute_expires_at_not_null` | `sesiones.ob_sesiones_vence_absolutamente_en` |
| obligatorio | `sessions.sessions_id_not_null` | `sesiones.ob_sesiones_id` |
| obligatorio | `sessions.sessions_created_at_not_null` | `sesiones.ob_sesiones_creado_en` |
| restriccion | `system_settings.fk_system_settings_updated_by_users` | `ajustes_sistema.cf_ajustes_sistema_actualizado_por_usuarios` |
| restriccion | `system_settings.pk_system_settings` | `ajustes_sistema.cp_ajustes_sistema` |
| obligatorio | `system_settings.system_settings_key_not_null` | `ajustes_sistema.ob_ajustes_sistema_clave` |
| obligatorio | `system_settings.system_settings_value_not_null` | `ajustes_sistema.ob_ajustes_sistema_valor` |
| obligatorio | `system_settings.system_settings_updated_at_not_null` | `ajustes_sistema.ob_ajustes_sistema_actualizado_en` |
| indice | `uq_users_email` | `un_usuarios_correo` |
| indice | `ix_sessions_user_active` | `idx_sesiones_usuario_vigente` |
| indice | `ix_login_attempts_email` | `idx_intentos_acceso_correo` |
| indice | `ix_login_attempts_ip` | `idx_intentos_acceso_ip` |
| indice | `ix_audit_tenant_created` | `idx_registros_auditoria_organizacion_creado` |
| indice | `ix_audit_action_created` | `idx_registros_auditoria_accion_creado` |
| trigger | `trg_audit_log_append_only` | `dis_registros_auditoria_solo_insercion` |
| funcion | `forbid_update_delete` | `impedir_actualizacion_eliminacion` |
| funcion | `forbid_update_delete_unless_purge` | `impedir_actualizacion_eliminacion_salvo_purga` |
| tabla | `inbox_events` | `eventos_entrada` |
| columna | `inbox_events.source` | `eventos_entrada.origen` |
| obligatorio | `inbox_events.inbox_events_source_not_null` | `eventos_entrada.ob_eventos_entrada_origen` |
| columna | `inbox_events.integration_id` | `eventos_entrada.id_integracion` |
| columna | `inbox_events.headers` | `eventos_entrada.cabeceras` |
| obligatorio | `inbox_events.inbox_events_headers_not_null` | `eventos_entrada.ob_eventos_entrada_cabeceras` |
| columna | `inbox_events.received_at` | `eventos_entrada.recibido_en` |
| obligatorio | `inbox_events.inbox_events_received_at_not_null` | `eventos_entrada.ob_eventos_entrada_recibido_en` |
| columna | `inbox_events.test_run_id` | `eventos_entrada.id_ejecucion_prueba` |
| columna | `inbox_events.tenant_id` | `eventos_entrada.id_organizacion` |
| obligatorio | `inbox_events.inbox_events_tenant_id_not_null` | `eventos_entrada.ob_eventos_entrada_id_organizacion` |
| columna | `inbox_events.dedupe_key` | `eventos_entrada.clave_deduplicacion` |
| obligatorio | `inbox_events.inbox_events_dedupe_key_not_null` | `eventos_entrada.ob_eventos_entrada_clave_deduplicacion` |
| columna | `inbox_events.payload` | `eventos_entrada.contenido` |
| obligatorio | `inbox_events.inbox_events_payload_not_null` | `eventos_entrada.ob_eventos_entrada_contenido` |
| columna | `inbox_events.status` | `eventos_entrada.estado` |
| obligatorio | `inbox_events.inbox_events_status_not_null` | `eventos_entrada.ob_eventos_entrada_estado` |
| columna | `inbox_events.attempts` | `eventos_entrada.intentos` |
| obligatorio | `inbox_events.inbox_events_attempts_not_null` | `eventos_entrada.ob_eventos_entrada_intentos` |
| columna | `inbox_events.available_at` | `eventos_entrada.disponible_en` |
| obligatorio | `inbox_events.inbox_events_available_at_not_null` | `eventos_entrada.ob_eventos_entrada_disponible_en` |
| columna | `inbox_events.locked_until` | `eventos_entrada.bloqueado_hasta` |
| columna | `inbox_events.processed_at` | `eventos_entrada.procesado_en` |
| columna | `inbox_events.last_error` | `eventos_entrada.ultimo_error` |
| columna | `inbox_events.id` | `eventos_entrada.id` |
| obligatorio | `inbox_events.inbox_events_id_not_null` | `eventos_entrada.ob_eventos_entrada_id` |
| restriccion | `inbox_events.fk_inbox_events_tenant_id_tenants` | `eventos_entrada.cf_eventos_entrada_id_organizacion_organizaciones` |
| restriccion | `inbox_events.ck_inbox_events_status` | `eventos_entrada.com_eventos_entrada_estado` |
| restriccion | `inbox_events.ck_inbox_events_source` | `eventos_entrada.com_eventos_entrada_origen` |
| restriccion | `inbox_events.pk_inbox_events` | `eventos_entrada.cp_eventos_entrada` |
| restriccion | `inbox_events.uq_inbox_events_tenant_id_dedupe_key` | `eventos_entrada.un_eventos_entrada_id_organizacion` |
| restriccion | `inbox_events.uq_inbox_events_tenant_id_id` | `eventos_entrada.un_eventos_entrada_organizacion_id` |
| indice | `ix_inbox_claim` | `idx_eventos_entrada_reclamo` |
| tabla | `outbox_events` | `eventos_salida` |
| columna | `outbox_events.kind` | `eventos_salida.tipo` |
| obligatorio | `outbox_events.outbox_events_kind_not_null` | `eventos_salida.ob_eventos_salida_tipo` |
| columna | `outbox_events.tenant_id` | `eventos_salida.id_organizacion` |
| obligatorio | `outbox_events.outbox_events_tenant_id_not_null` | `eventos_salida.ob_eventos_salida_id_organizacion` |
| columna | `outbox_events.dedupe_key` | `eventos_salida.clave_deduplicacion` |
| obligatorio | `outbox_events.outbox_events_dedupe_key_not_null` | `eventos_salida.ob_eventos_salida_clave_deduplicacion` |
| columna | `outbox_events.payload` | `eventos_salida.contenido` |
| obligatorio | `outbox_events.outbox_events_payload_not_null` | `eventos_salida.ob_eventos_salida_contenido` |
| columna | `outbox_events.status` | `eventos_salida.estado` |
| obligatorio | `outbox_events.outbox_events_status_not_null` | `eventos_salida.ob_eventos_salida_estado` |
| columna | `outbox_events.attempts` | `eventos_salida.intentos` |
| obligatorio | `outbox_events.outbox_events_attempts_not_null` | `eventos_salida.ob_eventos_salida_intentos` |
| columna | `outbox_events.available_at` | `eventos_salida.disponible_en` |
| obligatorio | `outbox_events.outbox_events_available_at_not_null` | `eventos_salida.ob_eventos_salida_disponible_en` |
| columna | `outbox_events.locked_until` | `eventos_salida.bloqueado_hasta` |
| columna | `outbox_events.processed_at` | `eventos_salida.procesado_en` |
| columna | `outbox_events.last_error` | `eventos_salida.ultimo_error` |
| columna | `outbox_events.id` | `eventos_salida.id` |
| obligatorio | `outbox_events.outbox_events_id_not_null` | `eventos_salida.ob_eventos_salida_id` |
| columna | `outbox_events.created_at` | `eventos_salida.creado_en` |
| obligatorio | `outbox_events.outbox_events_created_at_not_null` | `eventos_salida.ob_eventos_salida_creado_en` |
| restriccion | `outbox_events.fk_outbox_events_tenant_id_tenants` | `eventos_salida.cf_eventos_salida_id_organizacion_organizaciones` |
| restriccion | `outbox_events.ck_outbox_events_status` | `eventos_salida.com_eventos_salida_estado` |
| restriccion | `outbox_events.ck_outbox_events_kind` | `eventos_salida.com_eventos_salida_tipo` |
| restriccion | `outbox_events.pk_outbox_events` | `eventos_salida.cp_eventos_salida` |
| restriccion | `outbox_events.uq_outbox_events_tenant_id_dedupe_key` | `eventos_salida.un_eventos_salida_id_organizacion` |
| restriccion | `outbox_events.uq_outbox_events_tenant_id_id` | `eventos_salida.un_eventos_salida_organizacion_id` |
| indice | `ix_outbox_claim` | `idx_eventos_salida_reclamo` |

Los indices `idx_eventos_entrada_reclamo` y `idx_eventos_salida_reclamo`
son parciales por estado y ordenan por `disponible_en`. Las restricciones
`un_eventos_entrada_organizacion_id` y `un_eventos_salida_organizacion_id`
reservan la identidad compuesta por organizacion; la otra UNIQUE deduplica.

En E1-T8, `eventos_salida.estado` admite tambien `ignored`, ademas de los
estados de la seccion 4 del blueprint: un evento sin handler se ignora en
ambas colas. Es una decision confirmada del usuario; el valor sigue en ingles.


### Dominio de clientes y unidades (E1-T7)

Glosario completo del paso. `secret_ref` es referencia_secreto (nombre de una
variable, nunca el token); `raw` es datos_crudos; `valid_to` y `valid_until`
son valido_hasta. La restriccion EXCLUDE usa prefijo com_ y su indice de
respaldo comparte nombre. La identidad de registros_consentimiento tambien
incluye UNIQUE (id_organizacion, id), conforme a la regla general de negocio.
Las claves inglesas identifican la funcion de cada restriccion o indice;
el nombre SQL normativo es el de la ultima columna.
NOT NULL se declara con nombre explicitamente en la revision (PostgreSQL 18).

| Tipo | Ingles | Espanol |
|---|---|---|
| tabla | `customers` | `clientes` |
| columna | `customers.name` | `clientes.nombre` |
| obligatorio | `customers.customers_name_not_null` | `clientes.ob_clientes_nombre` |
| columna | `customers.legal_name` | `clientes.razon_social` |
| columna | `customers.external_ref` | `clientes.referencia_externa` |
| columna | `customers.status` | `clientes.estado` |
| obligatorio | `customers.customers_status_not_null` | `clientes.ob_clientes_estado` |
| columna | `customers.notes` | `clientes.notas` |
| columna | `customers.tenant_id` | `clientes.id_organizacion` |
| obligatorio | `customers.customers_tenant_id_not_null` | `clientes.ob_clientes_id_organizacion` |
| columna | `customers.id` | `clientes.id` |
| obligatorio | `customers.customers_id_not_null` | `clientes.ob_clientes_id` |
| columna | `customers.created_at` | `clientes.creado_en` |
| obligatorio | `customers.customers_created_at_not_null` | `clientes.ob_clientes_creado_en` |
| columna | `customers.updated_at` | `clientes.actualizado_en` |
| obligatorio | `customers.customers_updated_at_not_null` | `clientes.ob_clientes_actualizado_en` |
| restriccion | `customers.fk_tenant_id_tenants` | `clientes.cf_clientes_id_organizacion_organizaciones` |
| restriccion | `customers.ck_status` | `clientes.com_clientes_estado` |
| restriccion | `customers.pk` | `clientes.cp_clientes` |
| restriccion | `customers.uq_tenant_id_id` | `clientes.un_clientes_id_organizacion` |
| indice | `uq_customers_name` | `un_clientes_nombre` |
| tabla | `contacts` | `contactos` |
| columna | `contacts.full_name` | `contactos.nombre_completo` |
| obligatorio | `contacts.contacts_full_name_not_null` | `contactos.ob_contactos_nombre_completo` |
| columna | `contacts.phone_e164` | `contactos.telefono_e164` |
| obligatorio | `contacts.contacts_phone_e164_not_null` | `contactos.ob_contactos_telefono_e164` |
| columna | `contacts.status` | `contactos.estado` |
| obligatorio | `contacts.contacts_status_not_null` | `contactos.ob_contactos_estado` |
| columna | `contacts.tenant_id` | `contactos.id_organizacion` |
| obligatorio | `contacts.contacts_tenant_id_not_null` | `contactos.ob_contactos_id_organizacion` |
| columna | `contacts.id` | `contactos.id` |
| obligatorio | `contacts.contacts_id_not_null` | `contactos.ob_contactos_id` |
| columna | `contacts.created_at` | `contactos.creado_en` |
| obligatorio | `contacts.contacts_created_at_not_null` | `contactos.ob_contactos_creado_en` |
| columna | `contacts.updated_at` | `contactos.actualizado_en` |
| obligatorio | `contacts.contacts_updated_at_not_null` | `contactos.ob_contactos_actualizado_en` |
| restriccion | `contacts.fk_tenant_id_tenants` | `contactos.cf_contactos_id_organizacion_organizaciones` |
| restriccion | `contacts.ck_status` | `contactos.com_contactos_estado` |
| restriccion | `contacts.ck_phone_e164` | `contactos.com_contactos_telefono_e164` |
| restriccion | `contacts.pk` | `contactos.cp_contactos` |
| restriccion | `contacts.uq_tenant_id_id` | `contactos.un_contactos_id_organizacion` |
| restriccion | `contacts.uq_tenant_id_phone_e164` | `contactos.un_contactos_telefono_e164` |
| tabla | `wialon_integrations` | `integraciones_wialon` |
| columna | `wialon_integrations.tenant_id` | `integraciones_wialon.id_organizacion` |
| obligatorio | `wialon_integrations.wialon_integrations_tenant_id_not_null` | `integraciones_wialon.ob_integraciones_wialon_id_organizacion` |
| columna | `wialon_integrations.name` | `integraciones_wialon.nombre` |
| obligatorio | `wialon_integrations.wialon_integrations_name_not_null` | `integraciones_wialon.ob_integraciones_wialon_nombre` |
| columna | `wialon_integrations.base_url` | `integraciones_wialon.url_base` |
| obligatorio | `wialon_integrations.wialon_integrations_base_url_not_null` | `integraciones_wialon.ob_integraciones_wialon_url_base` |
| columna | `wialon_integrations.secret_ref` | `integraciones_wialon.referencia_secreto` |
| obligatorio | `wialon_integrations.wialon_integrations_secret_ref_not_null` | `integraciones_wialon.ob_integraciones_wialon_referencia_secreto` |
| columna | `wialon_integrations.webhook_secret_ref` | `integraciones_wialon.referencia_secreto_notificacion_web` |
| obligatorio | `wialon_integrations.wialon_integrations_webhook_secret_ref_not_null` | `integraciones_wialon.ob_integraciones_wialon_referencia_secreto_notificacion_web` |
| columna | `wialon_integrations.field_mapping` | `integraciones_wialon.mapeo_campos` |
| obligatorio | `wialon_integrations.wialon_integrations_field_mapping_not_null` | `integraciones_wialon.ob_integraciones_wialon_mapeo_campos` |
| columna | `wialon_integrations.status` | `integraciones_wialon.estado` |
| obligatorio | `wialon_integrations.wialon_integrations_status_not_null` | `integraciones_wialon.ob_integraciones_wialon_estado` |
| columna | `wialon_integrations.last_synced_at` | `integraciones_wialon.sincronizado_por_ultima_vez_en` |
| columna | `wialon_integrations.id` | `integraciones_wialon.id` |
| obligatorio | `wialon_integrations.wialon_integrations_id_not_null` | `integraciones_wialon.ob_integraciones_wialon_id` |
| columna | `wialon_integrations.created_at` | `integraciones_wialon.creado_en` |
| obligatorio | `wialon_integrations.wialon_integrations_created_at_not_null` | `integraciones_wialon.ob_integraciones_wialon_creado_en` |
| columna | `wialon_integrations.updated_at` | `integraciones_wialon.actualizado_en` |
| obligatorio | `wialon_integrations.wialon_integrations_updated_at_not_null` | `integraciones_wialon.ob_integraciones_wialon_actualizado_en` |
| restriccion | `wialon_integrations.fk_tenant_id_tenants` | `integraciones_wialon.cf_integraciones_wialon_id_organizacion_organizaciones` |
| restriccion | `wialon_integrations.ck_status` | `integraciones_wialon.com_integraciones_wialon_estado` |
| restriccion | `wialon_integrations.ck_secret_ref` | `integraciones_wialon.com_integraciones_wialon_referencia_secreto` |
| restriccion | `wialon_integrations.ck_webhook_secret_ref` | `integraciones_wialon.com_integraciones_wialon_referencia_secreto_notificacion_web` |
| restriccion | `wialon_integrations.pk` | `integraciones_wialon.cp_integraciones_wialon` |
| restriccion | `wialon_integrations.uq_tenant_id_id` | `integraciones_wialon.un_integraciones_wialon_id_organizacion` |
| restriccion | `wialon_integrations.uq_tenant_id_name` | `integraciones_wialon.un_integraciones_wialon_nombre` |
| tabla | `customer_contacts` | `clientes_contactos` |
| columna | `customer_contacts.tenant_id` | `clientes_contactos.id_organizacion` |
| obligatorio | `customer_contacts.customer_contacts_tenant_id_not_null` | `clientes_contactos.ob_clientes_contactos_id_organizacion` |
| columna | `customer_contacts.customer_id` | `clientes_contactos.id_cliente` |
| obligatorio | `customer_contacts.customer_contacts_customer_id_not_null` | `clientes_contactos.ob_clientes_contactos_id_cliente` |
| columna | `customer_contacts.contact_id` | `clientes_contactos.id_contacto` |
| obligatorio | `customer_contacts.customer_contacts_contact_id_not_null` | `clientes_contactos.ob_clientes_contactos_id_contacto` |
| columna | `customer_contacts.relationship` | `clientes_contactos.relacion` |
| columna | `customer_contacts.created_at` | `clientes_contactos.creado_en` |
| obligatorio | `customer_contacts.customer_contacts_created_at_not_null` | `clientes_contactos.ob_clientes_contactos_creado_en` |
| restriccion | `customer_contacts.fk_contact_id_contacts` | `clientes_contactos.cf_clientes_contactos_id_organizacion_contactos` |
| restriccion | `customer_contacts.fk_customer_id_customers` | `clientes_contactos.cf_clientes_contactos_id_organizacion_clientes` |
| restriccion | `customer_contacts.pk` | `clientes_contactos.cp_clientes_contactos` |
| tabla | `wialon_accounts` | `cuentas_wialon` |
| columna | `wialon_accounts.tenant_id` | `cuentas_wialon.id_organizacion` |
| obligatorio | `wialon_accounts.wialon_accounts_tenant_id_not_null` | `cuentas_wialon.ob_cuentas_wialon_id_organizacion` |
| columna | `wialon_accounts.integration_id` | `cuentas_wialon.id_integracion` |
| obligatorio | `wialon_accounts.wialon_accounts_integration_id_not_null` | `cuentas_wialon.ob_cuentas_wialon_id_integracion` |
| columna | `wialon_accounts.external_id` | `cuentas_wialon.id_externo` |
| obligatorio | `wialon_accounts.wialon_accounts_external_id_not_null` | `cuentas_wialon.ob_cuentas_wialon_id_externo` |
| columna | `wialon_accounts.name` | `cuentas_wialon.nombre` |
| columna | `wialon_accounts.status` | `cuentas_wialon.estado` |
| obligatorio | `wialon_accounts.wialon_accounts_status_not_null` | `cuentas_wialon.ob_cuentas_wialon_estado` |
| columna | `wialon_accounts.customer_id` | `cuentas_wialon.id_cliente` |
| columna | `wialon_accounts.raw` | `cuentas_wialon.datos_crudos` |
| obligatorio | `wialon_accounts.wialon_accounts_raw_not_null` | `cuentas_wialon.ob_cuentas_wialon_datos_crudos` |
| columna | `wialon_accounts.first_seen_at` | `cuentas_wialon.visto_por_primera_vez_en` |
| obligatorio | `wialon_accounts.wialon_accounts_first_seen_at_not_null` | `cuentas_wialon.ob_cuentas_wialon_visto_por_primera_vez_en` |
| columna | `wialon_accounts.last_seen_at` | `cuentas_wialon.visto_por_ultima_vez_en` |
| obligatorio | `wialon_accounts.wialon_accounts_last_seen_at_not_null` | `cuentas_wialon.ob_cuentas_wialon_visto_por_ultima_vez_en` |
| columna | `wialon_accounts.id` | `cuentas_wialon.id` |
| obligatorio | `wialon_accounts.wialon_accounts_id_not_null` | `cuentas_wialon.ob_cuentas_wialon_id` |
| restriccion | `wialon_accounts.fk_customer_id_customers` | `cuentas_wialon.cf_cuentas_wialon_id_organizacion_clientes` |
| restriccion | `wialon_accounts.fk_integration_id_wialon_integrations` | `cuentas_wialon.cf_cuentas_wialon_id_organizacion_integraciones_wialon` |
| restriccion | `wialon_accounts.fk_tenant_id_tenants` | `cuentas_wialon.cf_cuentas_wialon_id_organizacion_organizaciones` |
| restriccion | `wialon_accounts.ck_status` | `cuentas_wialon.com_cuentas_wialon_estado` |
| restriccion | `wialon_accounts.pk` | `cuentas_wialon.cp_cuentas_wialon` |
| restriccion | `wialon_accounts.uq_integration_id_external_id` | `cuentas_wialon.un_cuentas_wialon_id_integracion` |
| restriccion | `wialon_accounts.uq_tenant_id_id` | `cuentas_wialon.un_cuentas_wialon_id_organizacion` |
| tabla | `consent_records` | `registros_consentimiento` |
| columna | `consent_records.contact_id` | `registros_consentimiento.id_contacto` |
| obligatorio | `consent_records.consent_records_contact_id_not_null` | `registros_consentimiento.ob_registros_consentimiento_id_contacto` |
| columna | `consent_records.decision` | `registros_consentimiento.decision` |
| obligatorio | `consent_records.consent_records_decision_not_null` | `registros_consentimiento.ob_registros_consentimiento_decision` |
| columna | `consent_records.source` | `registros_consentimiento.origen` |
| obligatorio | `consent_records.consent_records_source_not_null` | `registros_consentimiento.ob_registros_consentimiento_origen` |
| columna | `consent_records.evidence` | `registros_consentimiento.evidencia` |
| columna | `consent_records.occurred_at` | `registros_consentimiento.ocurrido_en` |
| obligatorio | `consent_records.consent_records_occurred_at_not_null` | `registros_consentimiento.ob_registros_consentimiento_ocurrido_en` |
| columna | `consent_records.recorded_by` | `registros_consentimiento.registrado_por` |
| columna | `consent_records.tenant_id` | `registros_consentimiento.id_organizacion` |
| obligatorio | `consent_records.consent_records_tenant_id_not_null` | `registros_consentimiento.ob_registros_consentimiento_id_organizacion` |
| columna | `consent_records.id` | `registros_consentimiento.id` |
| obligatorio | `consent_records.consent_records_id_not_null` | `registros_consentimiento.ob_registros_consentimiento_id` |
| columna | `consent_records.created_at` | `registros_consentimiento.creado_en` |
| obligatorio | `consent_records.consent_records_created_at_not_null` | `registros_consentimiento.ob_registros_consentimiento_creado_en` |
| restriccion | `consent_records.fk_contact_id_contacts` | `registros_consentimiento.cf_registros_consentimiento_id_organizacion_contactos` |
| restriccion | `consent_records.fk_tenant_id_tenants` | `registros_consentimiento.cf_registros_consentimiento_id_organizacion_organizaciones` |
| restriccion | `consent_records.fk_recorded_by_users` | `registros_consentimiento.cf_registros_consentimiento_registrado_por_usuarios` |
| restriccion | `consent_records.ck_decision` | `registros_consentimiento.com_registros_consentimiento_decision` |
| restriccion | `consent_records.ck_source` | `registros_consentimiento.com_registros_consentimiento_origen` |
| restriccion | `consent_records.pk` | `registros_consentimiento.cp_registros_consentimiento` |
| restriccion | `consent_records.uq_tenant_id_id` | `registros_consentimiento.un_registros_consentimiento_id_organizacion` |
| indice | `ix_consent_contact` | `idx_registros_consentimiento_contacto` |
| tabla | `wialon_resources` | `recursos_wialon` |
| columna | `wialon_resources.tenant_id` | `recursos_wialon.id_organizacion` |
| obligatorio | `wialon_resources.wialon_resources_tenant_id_not_null` | `recursos_wialon.ob_recursos_wialon_id_organizacion` |
| columna | `wialon_resources.integration_id` | `recursos_wialon.id_integracion` |
| obligatorio | `wialon_resources.wialon_resources_integration_id_not_null` | `recursos_wialon.ob_recursos_wialon_id_integracion` |
| columna | `wialon_resources.account_id` | `recursos_wialon.id_cuenta` |
| columna | `wialon_resources.external_id` | `recursos_wialon.id_externo` |
| obligatorio | `wialon_resources.wialon_resources_external_id_not_null` | `recursos_wialon.ob_recursos_wialon_id_externo` |
| columna | `wialon_resources.name` | `recursos_wialon.nombre` |
| columna | `wialon_resources.raw` | `recursos_wialon.datos_crudos` |
| obligatorio | `wialon_resources.wialon_resources_raw_not_null` | `recursos_wialon.ob_recursos_wialon_datos_crudos` |
| columna | `wialon_resources.last_seen_at` | `recursos_wialon.visto_por_ultima_vez_en` |
| obligatorio | `wialon_resources.wialon_resources_last_seen_at_not_null` | `recursos_wialon.ob_recursos_wialon_visto_por_ultima_vez_en` |
| columna | `wialon_resources.id` | `recursos_wialon.id` |
| obligatorio | `wialon_resources.wialon_resources_id_not_null` | `recursos_wialon.ob_recursos_wialon_id` |
| restriccion | `wialon_resources.fk_account_id_wialon_accounts` | `recursos_wialon.cf_recursos_wialon_id_organizacion_cuentas_wialon` |
| restriccion | `wialon_resources.fk_integration_id_wialon_integrations` | `recursos_wialon.cf_recursos_wialon_id_organizacion_integraciones_wialon` |
| restriccion | `wialon_resources.fk_tenant_id_tenants` | `recursos_wialon.cf_recursos_wialon_id_organizacion_organizaciones` |
| restriccion | `wialon_resources.pk` | `recursos_wialon.cp_recursos_wialon` |
| restriccion | `wialon_resources.uq_integration_id_external_id` | `recursos_wialon.un_recursos_wialon_id_integracion` |
| restriccion | `wialon_resources.uq_tenant_id_id` | `recursos_wialon.un_recursos_wialon_id_organizacion` |
| tabla | `units` | `unidades` |
| columna | `units.tenant_id` | `unidades.id_organizacion` |
| obligatorio | `units.units_tenant_id_not_null` | `unidades.ob_unidades_id_organizacion` |
| columna | `units.integration_id` | `unidades.id_integracion` |
| obligatorio | `units.units_integration_id_not_null` | `unidades.ob_unidades_id_integracion` |
| columna | `units.resource_id` | `unidades.id_recurso` |
| columna | `units.external_id` | `unidades.id_externo` |
| obligatorio | `units.units_external_id_not_null` | `unidades.ob_unidades_id_externo` |
| columna | `units.name` | `unidades.nombre` |
| obligatorio | `units.units_name_not_null` | `unidades.ob_unidades_nombre` |
| columna | `units.alias` | `unidades.alias` |
| columna | `units.plate` | `unidades.placa` |
| columna | `units.status` | `unidades.estado` |
| obligatorio | `units.units_status_not_null` | `unidades.ob_unidades_estado` |
| columna | `units.raw` | `unidades.datos_crudos` |
| obligatorio | `units.units_raw_not_null` | `unidades.ob_unidades_datos_crudos` |
| columna | `units.last_seen_at` | `unidades.visto_por_ultima_vez_en` |
| columna | `units.last_synced_at` | `unidades.sincronizado_por_ultima_vez_en` |
| columna | `units.id` | `unidades.id` |
| obligatorio | `units.units_id_not_null` | `unidades.ob_unidades_id` |
| columna | `units.created_at` | `unidades.creado_en` |
| obligatorio | `units.units_created_at_not_null` | `unidades.ob_unidades_creado_en` |
| columna | `units.updated_at` | `unidades.actualizado_en` |
| obligatorio | `units.units_updated_at_not_null` | `unidades.ob_unidades_actualizado_en` |
| restriccion | `units.fk_integration_id_wialon_integrations` | `unidades.cf_unidades_id_organizacion_integraciones_wialon` |
| restriccion | `units.fk_tenant_id_tenants` | `unidades.cf_unidades_id_organizacion_organizaciones` |
| restriccion | `units.fk_resource_id_wialon_resources` | `unidades.cf_unidades_id_organizacion_recursos_wialon` |
| restriccion | `units.ck_status` | `unidades.com_unidades_estado` |
| restriccion | `units.pk` | `unidades.cp_unidades` |
| restriccion | `units.uq_integration_id_external_id` | `unidades.un_unidades_id_integracion` |
| restriccion | `units.uq_tenant_id_id` | `unidades.un_unidades_id_organizacion` |
| indice | `ix_units_tenant_name` | `idx_unidades_organizacion_nombre` |
| tabla | `unit_customer_assignments` | `asignaciones_unidades` |
| columna | `unit_customer_assignments.unit_id` | `asignaciones_unidades.id_unidad` |
| obligatorio | `unit_customer_assignments.unit_customer_assignments_unit_id_not_null` | `asignaciones_unidades.ob_asignaciones_unidades_id_unidad` |
| columna | `unit_customer_assignments.customer_id` | `asignaciones_unidades.id_cliente` |
| obligatorio | `unit_customer_assignments.unit_customer_assignments_customer_id_not_null` | `asignaciones_unidades.ob_asignaciones_unidades_id_cliente` |
| columna | `unit_customer_assignments.valid_from` | `asignaciones_unidades.valido_desde` |
| obligatorio | `unit_customer_assignments.unit_customer_assignments_valid_from_not_null` | `asignaciones_unidades.ob_asignaciones_unidades_valido_desde` |
| columna | `unit_customer_assignments.valid_to` | `asignaciones_unidades.valido_hasta` |
| columna | `unit_customer_assignments.created_by` | `asignaciones_unidades.creado_por` |
| columna | `unit_customer_assignments.tenant_id` | `asignaciones_unidades.id_organizacion` |
| obligatorio | `unit_customer_assignments.unit_customer_assignments_tenant_id_not_null` | `asignaciones_unidades.ob_asignaciones_unidades_id_organizacion` |
| columna | `unit_customer_assignments.id` | `asignaciones_unidades.id` |
| obligatorio | `unit_customer_assignments.unit_customer_assignments_id_not_null` | `asignaciones_unidades.ob_asignaciones_unidades_id` |
| columna | `unit_customer_assignments.created_at` | `asignaciones_unidades.creado_en` |
| obligatorio | `unit_customer_assignments.unit_customer_assignments_created_at_not_null` | `asignaciones_unidades.ob_asignaciones_unidades_creado_en` |
| restriccion | `unit_customer_assignments.fk_created_by_users` | `asignaciones_unidades.cf_asignaciones_unidades_creado_por_usuarios` |
| restriccion | `unit_customer_assignments.fk_customer_id_customers` | `asignaciones_unidades.cf_asignaciones_unidades_id_organizacion_clientes` |
| restriccion | `unit_customer_assignments.fk_tenant_id_tenants` | `asignaciones_unidades.cf_asignaciones_unidades_id_organizacion_organizaciones` |
| restriccion | `unit_customer_assignments.fk_unit_id_units` | `asignaciones_unidades.cf_asignaciones_unidades_id_organizacion_unidades` |
| restriccion | `unit_customer_assignments.exclude_unit_window` | `asignaciones_unidades.com_asignaciones_unidades_sin_solapes` |
| restriccion | `unit_customer_assignments.ck_window` | `asignaciones_unidades.com_asignaciones_unidades_vigencia` |
| restriccion | `unit_customer_assignments.pk` | `asignaciones_unidades.cp_asignaciones_unidades` |
| restriccion | `unit_customer_assignments.uq_tenant_id_id` | `asignaciones_unidades.un_asignaciones_unidades_id_organizacion` |
| indice | `unit_customer_assignments.exclusion_index` | `com_asignaciones_unidades_sin_solapes` |
| tabla | `unit_access_grants` | `permisos_acceso_unidades` |
| columna | `unit_access_grants.contact_id` | `permisos_acceso_unidades.id_contacto` |
| obligatorio | `unit_access_grants.unit_access_grants_contact_id_not_null` | `permisos_acceso_unidades.ob_permisos_acceso_unidades_id_contacto` |
| columna | `unit_access_grants.unit_id` | `permisos_acceso_unidades.id_unidad` |
| obligatorio | `unit_access_grants.unit_access_grants_unit_id_not_null` | `permisos_acceso_unidades.ob_permisos_acceso_unidades_id_unidad` |
| columna | `unit_access_grants.granted_by` | `permisos_acceso_unidades.otorgado_por` |
| columna | `unit_access_grants.valid_from` | `permisos_acceso_unidades.valido_desde` |
| obligatorio | `unit_access_grants.unit_access_grants_valid_from_not_null` | `permisos_acceso_unidades.ob_permisos_acceso_unidades_valido_desde` |
| columna | `unit_access_grants.valid_until` | `permisos_acceso_unidades.valido_hasta` |
| columna | `unit_access_grants.revoked_at` | `permisos_acceso_unidades.revocado_en` |
| columna | `unit_access_grants.tenant_id` | `permisos_acceso_unidades.id_organizacion` |
| obligatorio | `unit_access_grants.unit_access_grants_tenant_id_not_null` | `permisos_acceso_unidades.ob_permisos_acceso_unidades_id_organizacion` |
| columna | `unit_access_grants.id` | `permisos_acceso_unidades.id` |
| obligatorio | `unit_access_grants.unit_access_grants_id_not_null` | `permisos_acceso_unidades.ob_permisos_acceso_unidades_id` |
| columna | `unit_access_grants.created_at` | `permisos_acceso_unidades.creado_en` |
| obligatorio | `unit_access_grants.unit_access_grants_created_at_not_null` | `permisos_acceso_unidades.ob_permisos_acceso_unidades_creado_en` |
| restriccion | `unit_access_grants.fk_contact_id_contacts` | `permisos_acceso_unidades.cf_permisos_acceso_unidades_id_organizacion_contactos` |
| restriccion | `unit_access_grants.fk_tenant_id_tenants` | `permisos_acceso_unidades.cf_permisos_acceso_unidades_id_organizacion_organizaciones` |
| restriccion | `unit_access_grants.fk_unit_id_units` | `permisos_acceso_unidades.cf_permisos_acceso_unidades_id_organizacion_unidades` |
| restriccion | `unit_access_grants.fk_granted_by_users` | `permisos_acceso_unidades.cf_permisos_acceso_unidades_otorgado_por_usuarios` |
| restriccion | `unit_access_grants.ck_window` | `permisos_acceso_unidades.com_permisos_acceso_unidades_vigencia` |
| restriccion | `unit_access_grants.pk` | `permisos_acceso_unidades.cp_permisos_acceso_unidades` |
| restriccion | `unit_access_grants.uq_tenant_id_id` | `permisos_acceso_unidades.un_permisos_acceso_unidades_id_organizacion` |
| indice | `ix_grants_contact_active` | `idx_permisos_acceso_unidades_contacto_vigente` |
| indice | `uq_grants_active` | `un_permisos_acceso_unidades_vigentes` |
| trigger | `trg_consent_append_only` | `dis_registros_consentimiento_solo_insercion` |

| tabla | `wialon_raw_payloads` | `cargas_crudas_wialon` |
| columna | `wialon_raw_payloads.tenant_id` | `cargas_crudas_wialon.id_organizacion` |
| obligatorio | `wialon_raw_payloads.wialon_raw_payloads_tenant_id_not_null` | `cargas_crudas_wialon.ob_cargas_crudas_wialon_id_organizacion` |
| columna | `wialon_raw_payloads.integration_id` | `cargas_crudas_wialon.id_integracion` |
| obligatorio | `wialon_raw_payloads.wialon_raw_payloads_integration_id_not_null` | `cargas_crudas_wialon.ob_cargas_crudas_wialon_id_integracion` |
| columna | `wialon_raw_payloads.kind` | `cargas_crudas_wialon.tipo` |
| obligatorio | `wialon_raw_payloads.wialon_raw_payloads_kind_not_null` | `cargas_crudas_wialon.ob_cargas_crudas_wialon_tipo` |
| columna | `wialon_raw_payloads.content_type` | `cargas_crudas_wialon.tipo_contenido` |
| columna | `wialon_raw_payloads.sha256` | `cargas_crudas_wialon.huella_sha256` |
| obligatorio | `wialon_raw_payloads.wialon_raw_payloads_sha256_not_null` | `cargas_crudas_wialon.ob_cargas_crudas_wialon_huella_sha256` |
| columna | `wialon_raw_payloads.size_bytes` | `cargas_crudas_wialon.tamano_bytes` |
| obligatorio | `wialon_raw_payloads.wialon_raw_payloads_size_bytes_not_null` | `cargas_crudas_wialon.ob_cargas_crudas_wialon_tamano_bytes` |
| columna | `wialon_raw_payloads.payload` | `cargas_crudas_wialon.contenido` |
| obligatorio | `wialon_raw_payloads.wialon_raw_payloads_payload_not_null` | `cargas_crudas_wialon.ob_cargas_crudas_wialon_contenido` |
| columna | `wialon_raw_payloads.received_at` | `cargas_crudas_wialon.recibido_en` |
| obligatorio | `wialon_raw_payloads.wialon_raw_payloads_received_at_not_null` | `cargas_crudas_wialon.ob_cargas_crudas_wialon_recibido_en` |
| columna | `wialon_raw_payloads.id` | `cargas_crudas_wialon.id` |
| obligatorio | `wialon_raw_payloads.wialon_raw_payloads_id_not_null` | `cargas_crudas_wialon.ob_cargas_crudas_wialon_id` |
| restriccion | `wialon_raw_payloads.cf_cargas_crudas_wialon_id_organizacion_integraciones_wialon` | `cargas_crudas_wialon.cf_cargas_crudas_wialon_id_organizacion_integraciones_wialon` |
| restriccion | `wialon_raw_payloads.cf_cargas_crudas_wialon_id_organizacion_organizaciones` | `cargas_crudas_wialon.cf_cargas_crudas_wialon_id_organizacion_organizaciones` |
| restriccion | `wialon_raw_payloads.com_cargas_crudas_wialon_tipo` | `cargas_crudas_wialon.com_cargas_crudas_wialon_tipo` |
| restriccion | `wialon_raw_payloads.cp_cargas_crudas_wialon` | `cargas_crudas_wialon.cp_cargas_crudas_wialon` |
| restriccion | `wialon_raw_payloads.un_cargas_crudas_wialon_id_organizacion` | `cargas_crudas_wialon.un_cargas_crudas_wialon_id_organizacion` |
| indice | `wialon_raw_payloads.idx_cargas_crudas_wialon_integracion_recepcion` | `idx_cargas_crudas_wialon_integracion_recepcion` |
| tabla | `test_numbers` | `numeros_prueba` |
| columna | `test_numbers.tenant_id` | `numeros_prueba.id_organizacion` |
| obligatorio | `test_numbers.test_numbers_tenant_id_not_null` | `numeros_prueba.ob_numeros_prueba_id_organizacion` |
| columna | `test_numbers.phone_e164` | `numeros_prueba.telefono_e164` |
| obligatorio | `test_numbers.test_numbers_phone_e164_not_null` | `numeros_prueba.ob_numeros_prueba_telefono_e164` |
| columna | `test_numbers.label` | `numeros_prueba.etiqueta` |
| columna | `test_numbers.is_active` | `numeros_prueba.activo` |
| obligatorio | `test_numbers.test_numbers_is_active_not_null` | `numeros_prueba.ob_numeros_prueba_activo` |
| columna | `test_numbers.created_by` | `numeros_prueba.creado_por` |
| columna | `test_numbers.id` | `numeros_prueba.id` |
| obligatorio | `test_numbers.test_numbers_id_not_null` | `numeros_prueba.ob_numeros_prueba_id` |
| columna | `test_numbers.created_at` | `numeros_prueba.creado_en` |
| obligatorio | `test_numbers.test_numbers_created_at_not_null` | `numeros_prueba.ob_numeros_prueba_creado_en` |
| restriccion | `test_numbers.cf_numeros_prueba_creado_por_usuarios` | `numeros_prueba.cf_numeros_prueba_creado_por_usuarios` |
| restriccion | `test_numbers.cf_numeros_prueba_id_organizacion_organizaciones` | `numeros_prueba.cf_numeros_prueba_id_organizacion_organizaciones` |
| restriccion | `test_numbers.com_numeros_prueba_telefono_e164` | `numeros_prueba.com_numeros_prueba_telefono_e164` |
| restriccion | `test_numbers.cp_numeros_prueba` | `numeros_prueba.cp_numeros_prueba` |
| restriccion | `test_numbers.un_numeros_prueba_id_organizacion` | `numeros_prueba.un_numeros_prueba_id_organizacion` |
| restriccion | `test_numbers.un_numeros_prueba_telefono` | `numeros_prueba.un_numeros_prueba_telefono` |
| tabla | `test_runs` | `ejecuciones_prueba` |
| columna | `test_runs.tenant_id` | `ejecuciones_prueba.id_organizacion` |
| obligatorio | `test_runs.test_runs_tenant_id_not_null` | `ejecuciones_prueba.ob_ejecuciones_prueba_id_organizacion` |
| columna | `test_runs.kind` | `ejecuciones_prueba.tipo` |
| obligatorio | `test_runs.test_runs_kind_not_null` | `ejecuciones_prueba.ob_ejecuciones_prueba_tipo` |
| columna | `test_runs.status` | `ejecuciones_prueba.estado` |
| obligatorio | `test_runs.test_runs_status_not_null` | `ejecuciones_prueba.ob_ejecuciones_prueba_estado` |
| columna | `test_runs.started_by` | `ejecuciones_prueba.iniciado_por` |
| columna | `test_runs.started_at` | `ejecuciones_prueba.iniciado_en` |
| obligatorio | `test_runs.test_runs_started_at_not_null` | `ejecuciones_prueba.ob_ejecuciones_prueba_iniciado_en` |
| columna | `test_runs.finished_at` | `ejecuciones_prueba.finalizado_en` |
| columna | `test_runs.summary` | `ejecuciones_prueba.resumen` |
| obligatorio | `test_runs.test_runs_summary_not_null` | `ejecuciones_prueba.ob_ejecuciones_prueba_resumen` |
| columna | `test_runs.id` | `ejecuciones_prueba.id` |
| obligatorio | `test_runs.test_runs_id_not_null` | `ejecuciones_prueba.ob_ejecuciones_prueba_id` |
| restriccion | `test_runs.cf_ejecuciones_prueba_id_organizacion_organizaciones` | `ejecuciones_prueba.cf_ejecuciones_prueba_id_organizacion_organizaciones` |
| restriccion | `test_runs.cf_ejecuciones_prueba_iniciado_por_usuarios` | `ejecuciones_prueba.cf_ejecuciones_prueba_iniciado_por_usuarios` |
| restriccion | `test_runs.com_ejecuciones_prueba_estado` | `ejecuciones_prueba.com_ejecuciones_prueba_estado` |
| restriccion | `test_runs.com_ejecuciones_prueba_tipo` | `ejecuciones_prueba.com_ejecuciones_prueba_tipo` |
| restriccion | `test_runs.cp_ejecuciones_prueba` | `ejecuciones_prueba.cp_ejecuciones_prueba` |
| restriccion | `test_runs.un_ejecuciones_prueba_id_organizacion` | `ejecuciones_prueba.un_ejecuciones_prueba_id_organizacion` |

### Eventos, reglas y mensajes (paso 10)

| tabla | `gps_events` | `eventos_gps` |
| columna | `gps_events.id` | `eventos_gps.id` |
| columna | `gps_events.occurred_at` | `eventos_gps.ocurrido_en` |
| columna | `gps_events.tenant_id` | `eventos_gps.id_organizacion` |
| columna | `gps_events.integration_id` | `eventos_gps.id_integracion` |
| columna | `gps_events.unit_id` | `eventos_gps.id_unidad` |
| columna | `gps_events.event_type` | `eventos_gps.tipo_evento` |
| columna | `gps_events.received_at` | `eventos_gps.recibido_en` |
| columna | `gps_events.lat` | `eventos_gps.latitud` |
| columna | `gps_events.lon` | `eventos_gps.longitud` |
| columna | `gps_events.speed_kmh` | `eventos_gps.velocidad_kmh` |
| columna | `gps_events.address` | `eventos_gps.direccion` |
| columna | `gps_events.external_event_id` | `eventos_gps.id_evento_externo` |
| columna | `gps_events.inbox_event_id` | `eventos_gps.id_evento_entrada` |
| columna | `gps_events.raw_payload_id` | `eventos_gps.id_carga_cruda` |
| restriccion | `gps_events.cf_eventos_gps_id_organizacion_integraciones_wialon` | `eventos_gps.cf_eventos_gps_id_organizacion_integraciones_wialon` |
| restriccion | `gps_events.cf_eventos_gps_id_organizacion_organizaciones` | `eventos_gps.cf_eventos_gps_id_organizacion_organizaciones` |
| restriccion | `gps_events.cf_eventos_gps_id_organizacion_unidades` | `eventos_gps.cf_eventos_gps_id_organizacion_unidades` |
| restriccion | `gps_events.com_eventos_gps_latitud` | `eventos_gps.com_eventos_gps_latitud` |
| restriccion | `gps_events.com_eventos_gps_longitud` | `eventos_gps.com_eventos_gps_longitud` |
| restriccion | `gps_events.com_eventos_gps_velocidad_kmh` | `eventos_gps.com_eventos_gps_velocidad_kmh` |
| restriccion | `gps_events.cp_eventos_gps` | `eventos_gps.cp_eventos_gps` |
| obligatorio | `gps_events.ob_eventos_gps_id` | `eventos_gps.ob_eventos_gps_id` |
| obligatorio | `gps_events.ob_eventos_gps_id_integracion` | `eventos_gps.ob_eventos_gps_id_integracion` |
| obligatorio | `gps_events.ob_eventos_gps_id_organizacion` | `eventos_gps.ob_eventos_gps_id_organizacion` |
| obligatorio | `gps_events.ob_eventos_gps_id_unidad` | `eventos_gps.ob_eventos_gps_id_unidad` |
| obligatorio | `gps_events.ob_eventos_gps_ocurrido_en` | `eventos_gps.ob_eventos_gps_ocurrido_en` |
| obligatorio | `gps_events.ob_eventos_gps_recibido_en` | `eventos_gps.ob_eventos_gps_recibido_en` |
| obligatorio | `gps_events.ob_eventos_gps_tipo_evento` | `eventos_gps.ob_eventos_gps_tipo_evento` |
| indice | `gps_events.idx_eventos_gps_unidad_fecha` | `idx_eventos_gps_unidad_fecha` |
| indice | `gps_events.un_eventos_gps_externo` | `un_eventos_gps_externo` |
| tabla | `message_templates` | `plantillas_mensajes` |
| columna | `message_templates.tenant_id` | `plantillas_mensajes.id_organizacion` |
| columna | `message_templates.name` | `plantillas_mensajes.nombre` |
| columna | `message_templates.meta_template_name` | `plantillas_mensajes.nombre_plantilla_meta` |
| columna | `message_templates.language` | `plantillas_mensajes.idioma` |
| columna | `message_templates.category` | `plantillas_mensajes.categoria` |
| columna | `message_templates.status` | `plantillas_mensajes.estado` |
| columna | `message_templates.body_preview` | `plantillas_mensajes.vista_previa_cuerpo` |
| columna | `message_templates.param_names` | `plantillas_mensajes.nombres_parametros` |
| columna | `message_templates.id` | `plantillas_mensajes.id` |
| columna | `message_templates.created_at` | `plantillas_mensajes.creado_en` |
| columna | `message_templates.updated_at` | `plantillas_mensajes.actualizado_en` |
| restriccion | `message_templates.cf_plantillas_mensajes_id_organizacion_organizaciones` | `plantillas_mensajes.cf_plantillas_mensajes_id_organizacion_organizaciones` |
| restriccion | `message_templates.com_plantillas_mensajes_categoria` | `plantillas_mensajes.com_plantillas_mensajes_categoria` |
| restriccion | `message_templates.com_plantillas_mensajes_estado` | `plantillas_mensajes.com_plantillas_mensajes_estado` |
| restriccion | `message_templates.cp_plantillas_mensajes` | `plantillas_mensajes.cp_plantillas_mensajes` |
| obligatorio | `message_templates.ob_plantillas_mensajes_actualizado_en` | `plantillas_mensajes.ob_plantillas_mensajes_actualizado_en` |
| obligatorio | `message_templates.ob_plantillas_mensajes_categoria` | `plantillas_mensajes.ob_plantillas_mensajes_categoria` |
| obligatorio | `message_templates.ob_plantillas_mensajes_creado_en` | `plantillas_mensajes.ob_plantillas_mensajes_creado_en` |
| obligatorio | `message_templates.ob_plantillas_mensajes_estado` | `plantillas_mensajes.ob_plantillas_mensajes_estado` |
| obligatorio | `message_templates.ob_plantillas_mensajes_id` | `plantillas_mensajes.ob_plantillas_mensajes_id` |
| obligatorio | `message_templates.ob_plantillas_mensajes_id_organizacion` | `plantillas_mensajes.ob_plantillas_mensajes_id_organizacion` |
| obligatorio | `message_templates.ob_plantillas_mensajes_idioma` | `plantillas_mensajes.ob_plantillas_mensajes_idioma` |
| obligatorio | `message_templates.ob_plantillas_mensajes_nombre` | `plantillas_mensajes.ob_plantillas_mensajes_nombre` |
| obligatorio | `message_templates.ob_plantillas_mensajes_nombre_plantilla_meta` | `plantillas_mensajes.ob_plantillas_mensajes_nombre_plantilla_meta` |
| obligatorio | `message_templates.ob_plantillas_mensajes_nombres_parametros` | `plantillas_mensajes.ob_plantillas_mensajes_nombres_parametros` |
| obligatorio | `message_templates.ob_plantillas_mensajes_vista_previa_cuerpo` | `plantillas_mensajes.ob_plantillas_mensajes_vista_previa_cuerpo` |
| restriccion | `message_templates.un_plantillas_mensajes_id_organizacion` | `plantillas_mensajes.un_plantillas_mensajes_id_organizacion` |
| restriccion | `message_templates.un_plantillas_mensajes_nombre` | `plantillas_mensajes.un_plantillas_mensajes_nombre` |
| tabla | `notification_rules` | `reglas_notificacion` |
| columna | `notification_rules.tenant_id` | `reglas_notificacion.id_organizacion` |
| columna | `notification_rules.customer_id` | `reglas_notificacion.id_cliente` |
| columna | `notification_rules.name` | `reglas_notificacion.nombre` |
| columna | `notification_rules.event_type` | `reglas_notificacion.tipo_evento` |
| columna | `notification_rules.unit_ids` | `reglas_notificacion.ids_unidades` |
| columna | `notification_rules.template_id` | `reglas_notificacion.id_plantilla` |
| columna | `notification_rules.param_bindings` | `reglas_notificacion.fuentes_parametros` |
| columna | `notification_rules.stale_after_seconds` | `reglas_notificacion.caducidad_segundos` |
| columna | `notification_rules.cooldown_seconds` | `reglas_notificacion.espera_segundos` |
| columna | `notification_rules.is_active` | `reglas_notificacion.activa` |
| columna | `notification_rules.created_by` | `reglas_notificacion.creado_por` |
| columna | `notification_rules.id` | `reglas_notificacion.id` |
| columna | `notification_rules.created_at` | `reglas_notificacion.creado_en` |
| columna | `notification_rules.updated_at` | `reglas_notificacion.actualizado_en` |
| restriccion | `notification_rules.cf_reglas_notificacion_creado_por_usuarios` | `reglas_notificacion.cf_reglas_notificacion_creado_por_usuarios` |
| restriccion | `notification_rules.cf_reglas_notificacion_id_organizacion_clientes` | `reglas_notificacion.cf_reglas_notificacion_id_organizacion_clientes` |
| restriccion | `notification_rules.cf_reglas_notificacion_id_organizacion_organizaciones` | `reglas_notificacion.cf_reglas_notificacion_id_organizacion_organizaciones` |
| restriccion | `notification_rules.cf_reglas_notificacion_id_organizacion_plantillas_mensajes` | `reglas_notificacion.cf_reglas_notificacion_id_organizacion_plantillas_mensajes` |
| restriccion | `notification_rules.com_reglas_notificacion_caducidad_segundos` | `reglas_notificacion.com_reglas_notificacion_caducidad_segundos` |
| restriccion | `notification_rules.com_reglas_notificacion_espera_segundos` | `reglas_notificacion.com_reglas_notificacion_espera_segundos` |
| restriccion | `notification_rules.cp_reglas_notificacion` | `reglas_notificacion.cp_reglas_notificacion` |
| obligatorio | `notification_rules.ob_reglas_notificacion_activa` | `reglas_notificacion.ob_reglas_notificacion_activa` |
| obligatorio | `notification_rules.ob_reglas_notificacion_actualizado_en` | `reglas_notificacion.ob_reglas_notificacion_actualizado_en` |
| obligatorio | `notification_rules.ob_reglas_notificacion_caducidad_segundos` | `reglas_notificacion.ob_reglas_notificacion_caducidad_segundos` |
| obligatorio | `notification_rules.ob_reglas_notificacion_creado_en` | `reglas_notificacion.ob_reglas_notificacion_creado_en` |
| obligatorio | `notification_rules.ob_reglas_notificacion_espera_segundos` | `reglas_notificacion.ob_reglas_notificacion_espera_segundos` |
| obligatorio | `notification_rules.ob_reglas_notificacion_fuentes_parametros` | `reglas_notificacion.ob_reglas_notificacion_fuentes_parametros` |
| obligatorio | `notification_rules.ob_reglas_notificacion_id` | `reglas_notificacion.ob_reglas_notificacion_id` |
| obligatorio | `notification_rules.ob_reglas_notificacion_id_cliente` | `reglas_notificacion.ob_reglas_notificacion_id_cliente` |
| obligatorio | `notification_rules.ob_reglas_notificacion_id_organizacion` | `reglas_notificacion.ob_reglas_notificacion_id_organizacion` |
| obligatorio | `notification_rules.ob_reglas_notificacion_id_plantilla` | `reglas_notificacion.ob_reglas_notificacion_id_plantilla` |
| obligatorio | `notification_rules.ob_reglas_notificacion_nombre` | `reglas_notificacion.ob_reglas_notificacion_nombre` |
| obligatorio | `notification_rules.ob_reglas_notificacion_tipo_evento` | `reglas_notificacion.ob_reglas_notificacion_tipo_evento` |
| restriccion | `notification_rules.un_reglas_notificacion_id_organizacion` | `reglas_notificacion.un_reglas_notificacion_id_organizacion` |
| indice | `notification_rules.idx_reglas_notificacion_busqueda` | `idx_reglas_notificacion_busqueda` |
| tabla | `rule_recipients` | `destinatarios_reglas` |
| columna | `rule_recipients.tenant_id` | `destinatarios_reglas.id_organizacion` |
| columna | `rule_recipients.rule_id` | `destinatarios_reglas.id_regla` |
| columna | `rule_recipients.contact_id` | `destinatarios_reglas.id_contacto` |
| columna | `rule_recipients.created_at` | `destinatarios_reglas.creado_en` |
| restriccion | `rule_recipients.cf_destinatarios_reglas_id_organizacion_contactos` | `destinatarios_reglas.cf_destinatarios_reglas_id_organizacion_contactos` |
| restriccion | `rule_recipients.cf_destinatarios_reglas_id_organizacion_reglas_notificacion` | `destinatarios_reglas.cf_destinatarios_reglas_id_organizacion_reglas_notificacion` |
| restriccion | `rule_recipients.cp_destinatarios_reglas` | `destinatarios_reglas.cp_destinatarios_reglas` |
| obligatorio | `rule_recipients.ob_destinatarios_reglas_creado_en` | `destinatarios_reglas.ob_destinatarios_reglas_creado_en` |
| obligatorio | `rule_recipients.ob_destinatarios_reglas_id_contacto` | `destinatarios_reglas.ob_destinatarios_reglas_id_contacto` |
| obligatorio | `rule_recipients.ob_destinatarios_reglas_id_organizacion` | `destinatarios_reglas.ob_destinatarios_reglas_id_organizacion` |
| obligatorio | `rule_recipients.ob_destinatarios_reglas_id_regla` | `destinatarios_reglas.ob_destinatarios_reglas_id_regla` |
| tabla | `outbound_messages` | `mensajes_salientes` |
| columna | `outbound_messages.id` | `mensajes_salientes.id` |
| columna | `outbound_messages.created_at` | `mensajes_salientes.creado_en` |
| columna | `outbound_messages.tenant_id` | `mensajes_salientes.id_organizacion` |
| columna | `outbound_messages.customer_id` | `mensajes_salientes.id_cliente` |
| columna | `outbound_messages.contact_id` | `mensajes_salientes.id_contacto` |
| columna | `outbound_messages.conversation_id` | `mensajes_salientes.id_conversacion` |
| columna | `outbound_messages.rule_id` | `mensajes_salientes.id_regla` |
| columna | `outbound_messages.template_id` | `mensajes_salientes.id_plantilla` |
| columna | `outbound_messages.gps_event_id` | `mensajes_salientes.id_evento_gps` |
| columna | `outbound_messages.test_run_id` | `mensajes_salientes.id_ejecucion_prueba` |
| columna | `outbound_messages.kind` | `mensajes_salientes.tipo` |
| columna | `outbound_messages.category` | `mensajes_salientes.categoria` |
| columna | `outbound_messages.body_rendered` | `mensajes_salientes.cuerpo_renderizado` |
| columna | `outbound_messages.params` | `mensajes_salientes.parametros` |
| columna | `outbound_messages.status` | `mensajes_salientes.estado` |
| columna | `outbound_messages.failure_code` | `mensajes_salientes.codigo_fallo` |
| columna | `outbound_messages.wamid` | `mensajes_salientes.wamid` |
| columna | `outbound_messages.provider` | `mensajes_salientes.proveedor` |
| columna | `outbound_messages.attempts` | `mensajes_salientes.intentos` |
| columna | `outbound_messages.sending_started_at` | `mensajes_salientes.envio_iniciado_en` |
| columna | `outbound_messages.sent_at` | `mensajes_salientes.enviado_en` |
| columna | `outbound_messages.delivered_at` | `mensajes_salientes.entregado_en` |
| columna | `outbound_messages.read_at` | `mensajes_salientes.leido_en` |
| restriccion | `outbound_messages.cf_mensajes_salientes_id_organizacion_clientes` | `mensajes_salientes.cf_mensajes_salientes_id_organizacion_clientes` |
| restriccion | `outbound_messages.cf_mensajes_salientes_id_organizacion_contactos` | `mensajes_salientes.cf_mensajes_salientes_id_organizacion_contactos` |
| restriccion | `outbound_messages.cf_mensajes_salientes_id_organizacion_organizaciones` | `mensajes_salientes.cf_mensajes_salientes_id_organizacion_organizaciones` |
| restriccion | `outbound_messages.cf_mensajes_salientes_id_organizacion_plantillas_mensajes` | `mensajes_salientes.cf_mensajes_salientes_id_organizacion_plantillas_mensajes` |
| restriccion | `outbound_messages.cf_mensajes_salientes_id_organizacion_reglas_notificacion` | `mensajes_salientes.cf_mensajes_salientes_id_organizacion_reglas_notificacion` |
| restriccion | `outbound_messages.com_mensajes_salientes_categoria` | `mensajes_salientes.com_mensajes_salientes_categoria` |
| restriccion | `outbound_messages.com_mensajes_salientes_estado` | `mensajes_salientes.com_mensajes_salientes_estado` |
| restriccion | `outbound_messages.com_mensajes_salientes_proveedor` | `mensajes_salientes.com_mensajes_salientes_proveedor` |
| restriccion | `outbound_messages.com_mensajes_salientes_tipo` | `mensajes_salientes.com_mensajes_salientes_tipo` |
| restriccion | `outbound_messages.cp_mensajes_salientes` | `mensajes_salientes.cp_mensajes_salientes` |
| obligatorio | `outbound_messages.ob_mensajes_salientes_categoria` | `mensajes_salientes.ob_mensajes_salientes_categoria` |
| obligatorio | `outbound_messages.ob_mensajes_salientes_creado_en` | `mensajes_salientes.ob_mensajes_salientes_creado_en` |
| obligatorio | `outbound_messages.ob_mensajes_salientes_cuerpo_renderizado` | `mensajes_salientes.ob_mensajes_salientes_cuerpo_renderizado` |
| obligatorio | `outbound_messages.ob_mensajes_salientes_estado` | `mensajes_salientes.ob_mensajes_salientes_estado` |
| obligatorio | `outbound_messages.ob_mensajes_salientes_id` | `mensajes_salientes.ob_mensajes_salientes_id` |
| obligatorio | `outbound_messages.ob_mensajes_salientes_id_contacto` | `mensajes_salientes.ob_mensajes_salientes_id_contacto` |
| obligatorio | `outbound_messages.ob_mensajes_salientes_id_organizacion` | `mensajes_salientes.ob_mensajes_salientes_id_organizacion` |
| obligatorio | `outbound_messages.ob_mensajes_salientes_intentos` | `mensajes_salientes.ob_mensajes_salientes_intentos` |
| obligatorio | `outbound_messages.ob_mensajes_salientes_parametros` | `mensajes_salientes.ob_mensajes_salientes_parametros` |
| obligatorio | `outbound_messages.ob_mensajes_salientes_tipo` | `mensajes_salientes.ob_mensajes_salientes_tipo` |
| indice | `outbound_messages.idx_mensajes_salientes_cliente_fecha` | `idx_mensajes_salientes_cliente_fecha` |
| indice | `outbound_messages.idx_mensajes_salientes_enviando` | `idx_mensajes_salientes_enviando` |
| indice | `outbound_messages.idx_mensajes_salientes_organizacion_fecha` | `idx_mensajes_salientes_organizacion_fecha` |
| indice | `outbound_messages.idx_mensajes_salientes_wamid` | `idx_mensajes_salientes_wamid` |

### Mensajeria (paso 11)

| tabla | `conversations` | `conversaciones` |
| columna | `conversations.tenant_id` | `conversaciones.id_organizacion` |
| columna | `conversations.contact_id` | `conversaciones.id_contacto` |
| columna | `conversations.status` | `conversaciones.estado` |
| columna | `conversations.last_inbound_at` | `conversaciones.ultimo_entrante_en` |
| columna | `conversations.window_expires_at` | `conversaciones.ventana_vence_en` |
| columna | `conversations.needs_human` | `conversaciones.requiere_persona` |
| columna | `conversations.created_at` | `conversaciones.creado_en` |
| columna | `conversations.updated_at` | `conversaciones.actualizado_en` |
| columna | `conversations.id` | `conversaciones.id` |
| tabla | `inbound_messages` | `mensajes_entrantes` |
| columna | `inbound_messages.tenant_id` | `mensajes_entrantes.id_organizacion` |
| columna | `inbound_messages.contact_id` | `mensajes_entrantes.id_contacto` |
| columna | `inbound_messages.conversation_id` | `mensajes_entrantes.id_conversacion` |
| columna | `inbound_messages.wamid` | `mensajes_entrantes.wamid` |
| columna | `inbound_messages.msg_type` | `mensajes_entrantes.tipo_mensaje` |
| columna | `inbound_messages.body` | `mensajes_entrantes.cuerpo` |
| columna | `inbound_messages.received_at` | `mensajes_entrantes.recibido_en` |
| columna | `inbound_messages.inbox_event_id` | `mensajes_entrantes.id_evento_entrada` |
| columna | `inbound_messages.ai_run_id` | `mensajes_entrantes.id_ejecucion_ia` |
| columna | `inbound_messages.created_at` | `mensajes_entrantes.creado_en` |
| columna | `inbound_messages.id` | `mensajes_entrantes.id` |
| restriccion | `conversations.cf_conversaciones_id_organizacion_contactos` | `conversaciones.cf_conversaciones_id_organizacion_contactos` |
| restriccion | `conversations.cf_conversaciones_id_organizacion_organizaciones` | `conversaciones.cf_conversaciones_id_organizacion_organizaciones` |
| restriccion | `conversations.com_conversaciones_estado` | `conversaciones.com_conversaciones_estado` |
| restriccion | `conversations.cp_conversaciones` | `conversaciones.cp_conversaciones` |
| obligatorio | `conversations.ob_conversaciones_actualizado_en` | `conversaciones.ob_conversaciones_actualizado_en` |
| obligatorio | `conversations.ob_conversaciones_creado_en` | `conversaciones.ob_conversaciones_creado_en` |
| obligatorio | `conversations.ob_conversaciones_estado` | `conversaciones.ob_conversaciones_estado` |
| obligatorio | `conversations.ob_conversaciones_id` | `conversaciones.ob_conversaciones_id` |
| obligatorio | `conversations.ob_conversaciones_id_contacto` | `conversaciones.ob_conversaciones_id_contacto` |
| obligatorio | `conversations.ob_conversaciones_id_organizacion` | `conversaciones.ob_conversaciones_id_organizacion` |
| obligatorio | `conversations.ob_conversaciones_requiere_persona` | `conversaciones.ob_conversaciones_requiere_persona` |
| restriccion | `conversations.un_conversaciones_contacto` | `conversaciones.un_conversaciones_contacto` |
| restriccion | `conversations.un_conversaciones_id_organizacion` | `conversaciones.un_conversaciones_id_organizacion` |
| restriccion | `inbound_messages.cf_mensajes_entrantes_id_organizacion_contactos` | `mensajes_entrantes.cf_mensajes_entrantes_id_organizacion_contactos` |
| restriccion | `inbound_messages.cf_mensajes_entrantes_id_organizacion_conversaciones` | `mensajes_entrantes.cf_mensajes_entrantes_id_organizacion_conversaciones` |
| restriccion | `inbound_messages.cf_mensajes_entrantes_id_organizacion_organizaciones` | `mensajes_entrantes.cf_mensajes_entrantes_id_organizacion_organizaciones` |
| restriccion | `inbound_messages.cp_mensajes_entrantes` | `mensajes_entrantes.cp_mensajes_entrantes` |
| obligatorio | `inbound_messages.ob_mensajes_entrantes_creado_en` | `mensajes_entrantes.ob_mensajes_entrantes_creado_en` |
| obligatorio | `inbound_messages.ob_mensajes_entrantes_id` | `mensajes_entrantes.ob_mensajes_entrantes_id` |
| obligatorio | `inbound_messages.ob_mensajes_entrantes_id_contacto` | `mensajes_entrantes.ob_mensajes_entrantes_id_contacto` |
| obligatorio | `inbound_messages.ob_mensajes_entrantes_id_conversacion` | `mensajes_entrantes.ob_mensajes_entrantes_id_conversacion` |
| obligatorio | `inbound_messages.ob_mensajes_entrantes_id_organizacion` | `mensajes_entrantes.ob_mensajes_entrantes_id_organizacion` |
| obligatorio | `inbound_messages.ob_mensajes_entrantes_recibido_en` | `mensajes_entrantes.ob_mensajes_entrantes_recibido_en` |
| obligatorio | `inbound_messages.ob_mensajes_entrantes_tipo_mensaje` | `mensajes_entrantes.ob_mensajes_entrantes_tipo_mensaje` |
| obligatorio | `inbound_messages.ob_mensajes_entrantes_wamid` | `mensajes_entrantes.ob_mensajes_entrantes_wamid` |
| restriccion | `inbound_messages.un_mensajes_entrantes_id_organizacion` | `mensajes_entrantes.un_mensajes_entrantes_id_organizacion` |
| restriccion | `inbound_messages.un_mensajes_entrantes_wamid` | `mensajes_entrantes.un_mensajes_entrantes_wamid` |
| restriccion | `outbound_messages.cf_mensajes_salientes_id_organizacion_conversaciones` | `mensajes_salientes.cf_mensajes_salientes_id_organizacion_conversaciones` |
| indice | `inbound_messages.idx_mensajes_entrantes_conversacion` | `idx_mensajes_entrantes_conversacion` |
