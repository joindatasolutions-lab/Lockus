"""nombres en espanol

Revision ID: 8b5f767f080b
Revises: e0730f4e41d9
Create Date: 2026-10-28 23:08:44.553864+00:00

"""

from collections.abc import Sequence

from alembic import op

revision: str = "8b5f767f080b"
down_revision: str | None = "e0730f4e41d9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Mapeos congelados: no importar modelos ni documentacion durante la migracion.
_TABLES = {
    "tenants": [
        "organizaciones",
        {
            "slug": "identificador_url",
            "name": "nombre",
            "status": "estado",
            "test_mode": "modo_prueba",
            "meta_waba_id": "id_cuenta_whatsapp_meta",
            "meta_phone_number_id": "id_numero_telefono_meta",
            "default_timezone": "zona_horaria_predeterminada",
            "created_at": "creado_en",
            "updated_at": "actualizado_en",
        },
    ],
    "users": [
        "usuarios",
        {
            "tenant_id": "id_organizacion",
            "email": "correo",
            "display_name": "nombre_visible",
            "password_hash": "huella_contrasena",
            "password_encrypted": "contrasena_cifrada",
            "role": "rol",
            "is_active": "activo",
            "can_use_test_mode": "puede_usar_modo_prueba",
            "must_change_password": "debe_cambiar_contrasena",
            "last_login_at": "ultimo_acceso_en",
            "created_at": "creado_en",
            "updated_at": "actualizado_en",
        },
    ],
    "sessions": [
        "sesiones",
        {
            "user_id": "id_usuario",
            "tenant_id": "id_organizacion",
            "token_hash": "huella_credencial",
            "csrf_hash": "huella_csrf",
            "last_seen_at": "ultima_actividad_en",
            "idle_expires_at": "vence_por_inactividad_en",
            "absolute_expires_at": "vence_absolutamente_en",
            "revoked_at": "revocado_en",
            "user_agent": "agente_usuario",
            "created_at": "creado_en",
        },
    ],
    "login_attempts": [
        "intentos_acceso",
        {
            "email_lower": "correo_minusculas",
            "succeeded": "exitoso",
            "attempted_at": "intentado_en",
        },
    ],
    "audit_log": [
        "registros_auditoria",
        {
            "tenant_id": "id_organizacion",
            "actor_user_id": "id_usuario_actor",
            "actor_role": "rol_actor",
            "action": "accion",
            "entity_type": "tipo_entidad",
            "entity_id": "id_entidad",
            "request_id": "id_solicitud",
            "detail": "detalle",
            "created_at": "creado_en",
        },
    ],
    "system_settings": [
        "ajustes_sistema",
        {
            "key": "clave",
            "value": "valor",
            "updated_by": "actualizado_por",
            "updated_at": "actualizado_en",
        },
    ],
    "break_glass_grants": [
        "permisos_emergencia",
        {
            "tenant_id": "id_organizacion",
            "granted_to_user_id": "id_usuario_beneficiario",
            "reason": "motivo",
            "expires_at": "vence_en",
            "revoked_at": "revocado_en",
            "created_at": "creado_en",
        },
    ],
}

_CONSTRAINTS = {
    "intentos_acceso": {"pk_login_attempts": "cp_intentos_acceso"},
    "organizaciones": {
        "ck_tenants_slug": "com_organizaciones_identificador_url",
        "ck_tenants_status": "com_organizaciones_estado",
        "pk_tenants": "cp_organizaciones",
        "uq_tenants_meta_phone_number_id": "un_organizaciones_id_numero_telefono_meta",
        "uq_tenants_slug": "un_organizaciones_identificador_url",
    },
    "usuarios": {
        "ck_users_role": "com_usuarios_rol",
        "ck_users_role_tenant": "com_usuarios_rol_organizacion",
        "fk_users_tenant_id_tenants": "cf_usuarios_id_organizacion_organizaciones",
        "pk_users": "cp_usuarios",
        "uq_users_tenant_id": "un_usuarios_id_organizacion",
    },
    "registros_auditoria": {
        "fk_audit_log_actor_user_id_users": "cf_registros_auditoria_id_usuario_actor_usuarios",
        "fk_audit_log_tenant_id_tenants": "cf_registros_auditoria_id_organizacion_organizaciones",
        "pk_audit_log": "cp_registros_auditoria",
    },
    "permisos_emergencia": {
        "ck_break_glass_grants_reason": "com_permisos_emergencia_motivo",
        "ck_break_glass_grants_window": "com_permisos_emergencia_ventana",
        "fk_break_glass_grants_granted_to_user_id_users": "cf_permisos_emergencia_id_usuario_beneficiario_usuarios",
        "fk_break_glass_grants_tenant_id_tenants": "cf_permisos_emergencia_id_organizacion_organizaciones",
        "pk_break_glass_grants": "cp_permisos_emergencia",
    },
    "sesiones": {
        "fk_sessions_tenant_id_tenants": "cf_sesiones_id_organizacion_organizaciones",
        "fk_sessions_user_id_users": "cf_sesiones_id_usuario_usuarios",
        "pk_sessions": "cp_sesiones",
        "uq_sessions_token_hash": "un_sesiones_huella_credencial",
    },
    "ajustes_sistema": {
        "fk_system_settings_updated_by_users": "cf_ajustes_sistema_actualizado_por_usuarios",
        "pk_system_settings": "cp_ajustes_sistema",
    },
}

_NOT_NULL = {
    "intentos_acceso": {
        "login_attempts_email_lower_not_null": "ob_intentos_acceso_correo_minusculas",
        "login_attempts_succeeded_not_null": "ob_intentos_acceso_exitoso",
        "login_attempts_attempted_at_not_null": "ob_intentos_acceso_intentado_en",
        "login_attempts_id_not_null": "ob_intentos_acceso_id",
    },
    "organizaciones": {
        "tenants_slug_not_null": "ob_organizaciones_identificador_url",
        "tenants_name_not_null": "ob_organizaciones_nombre",
        "tenants_status_not_null": "ob_organizaciones_estado",
        "tenants_test_mode_not_null": "ob_organizaciones_modo_prueba",
        "tenants_default_timezone_not_null": "ob_organizaciones_zona_horaria_predeterminada",
        "tenants_id_not_null": "ob_organizaciones_id",
        "tenants_created_at_not_null": "ob_organizaciones_creado_en",
        "tenants_updated_at_not_null": "ob_organizaciones_actualizado_en",
    },
    "usuarios": {
        "users_email_not_null": "ob_usuarios_correo",
        "users_display_name_not_null": "ob_usuarios_nombre_visible",
        "users_password_hash_not_null": "ob_usuarios_huella_contrasena",
        "users_role_not_null": "ob_usuarios_rol",
        "users_is_active_not_null": "ob_usuarios_activo",
        "users_can_use_test_mode_not_null": "ob_usuarios_puede_usar_modo_prueba",
        "users_must_change_password_not_null": "ob_usuarios_debe_cambiar_contrasena",
        "users_id_not_null": "ob_usuarios_id",
        "users_created_at_not_null": "ob_usuarios_creado_en",
        "users_updated_at_not_null": "ob_usuarios_actualizado_en",
    },
    "registros_auditoria": {
        "audit_log_action_not_null": "ob_registros_auditoria_accion",
        "audit_log_detail_not_null": "ob_registros_auditoria_detalle",
        "audit_log_id_not_null": "ob_registros_auditoria_id",
        "audit_log_created_at_not_null": "ob_registros_auditoria_creado_en",
    },
    "permisos_emergencia": {
        "break_glass_grants_tenant_id_not_null": "ob_permisos_emergencia_id_organizacion",
        "break_glass_grants_granted_to_user_id_not_null": "ob_permisos_emergencia_id_usuario_beneficiario",
        "break_glass_grants_reason_not_null": "ob_permisos_emergencia_motivo",
        "break_glass_grants_expires_at_not_null": "ob_permisos_emergencia_vence_en",
        "break_glass_grants_id_not_null": "ob_permisos_emergencia_id",
        "break_glass_grants_created_at_not_null": "ob_permisos_emergencia_creado_en",
    },
    "sesiones": {
        "sessions_user_id_not_null": "ob_sesiones_id_usuario",
        "sessions_token_hash_not_null": "ob_sesiones_huella_credencial",
        "sessions_csrf_hash_not_null": "ob_sesiones_huella_csrf",
        "sessions_last_seen_at_not_null": "ob_sesiones_ultima_actividad_en",
        "sessions_idle_expires_at_not_null": "ob_sesiones_vence_por_inactividad_en",
        "sessions_absolute_expires_at_not_null": "ob_sesiones_vence_absolutamente_en",
        "sessions_id_not_null": "ob_sesiones_id",
        "sessions_created_at_not_null": "ob_sesiones_creado_en",
    },
    "ajustes_sistema": {
        "system_settings_key_not_null": "ob_ajustes_sistema_clave",
        "system_settings_value_not_null": "ob_ajustes_sistema_valor",
        "system_settings_updated_at_not_null": "ob_ajustes_sistema_actualizado_en",
    },
}

_INDEXES = {
    "uq_users_email": "un_usuarios_correo",
    "ix_sessions_user_active": "idx_sesiones_usuario_vigente",
    "ix_login_attempts_email": "idx_intentos_acceso_correo",
    "ix_login_attempts_ip": "idx_intentos_acceso_ip",
    "ix_audit_tenant_created": "idx_registros_auditoria_organizacion_creado",
    "ix_audit_action_created": "idx_registros_auditoria_accion_creado",
}

_FUNCTIONS = {
    "forbid_update_delete": "impedir_actualizacion_eliminacion",
    "forbid_update_delete_unless_purge": "impedir_actualizacion_eliminacion_salvo_purga",
}


def _rename_objects(*, reverse: bool) -> None:
    # PK/UNIQUE renombran automaticamente sus indices de respaldo en PostgreSQL.
    # PG18 da nombre a NOT NULL; SQLAlchemy no los incluye en naming_convention.
    for groups in (_CONSTRAINTS, _NOT_NULL):
        for table, names in groups.items():
            for old, new in names.items():
                source, target = (new, old) if reverse else (old, new)
                op.execute(f'ALTER TABLE "{table}" RENAME CONSTRAINT "{source}" TO "{target}"')
    for old, new in _INDEXES.items():
        source, target = (new, old) if reverse else (old, new)
        op.execute(f'ALTER INDEX "{source}" RENAME TO "{target}"')
    old_trigger = "trg_audit_log_append_only"
    new_trigger = "dis_registros_auditoria_solo_insercion"
    source, target = (new_trigger, old_trigger) if reverse else (old_trigger, new_trigger)
    op.execute(f'ALTER TRIGGER "{source}" ON "registros_auditoria" RENAME TO "{target}"')
    for old, new in _FUNCTIONS.items():
        source, target = (new, old) if reverse else (old, new)
        op.execute(f'ALTER FUNCTION "{source}"() RENAME TO "{target}"')
    # Los dos cuerpos PL/pgSQL solo usan TG_TABLE_NAME, TG_OP y OLD; no contienen
    # nombres literales de tablas/columnas. TG_TABLE_NAME incorpora el nuevo nombre
    # en "% es append-only". Se preservan cuerpo, SQLSTATE 23001 y allow_purge;
    # los triggers siguen enlazados a sus funciones por OID tras ALTER FUNCTION.


def upgrade() -> None:
    for old, (new, _columns) in _TABLES.items():
        op.execute(f'ALTER TABLE "{old}" RENAME TO "{new}"')
    for table, columns in _TABLES.values():
        for old, new in columns.items():
            op.execute(f'ALTER TABLE "{table}" RENAME COLUMN "{old}" TO "{new}"')
    # PostgreSQL reescribe dependencias de CHECK, FK, indices funcionales/parciales.
    _rename_objects(reverse=False)


def downgrade() -> None:
    _rename_objects(reverse=True)
    for table, columns in _TABLES.values():
        for old, new in columns.items():
            op.execute(f'ALTER TABLE "{table}" RENAME COLUMN "{new}" TO "{old}"')
    for old, (new, _columns) in reversed(_TABLES.items()):
        op.execute(f'ALTER TABLE "{new}" RENAME TO "{old}"')
