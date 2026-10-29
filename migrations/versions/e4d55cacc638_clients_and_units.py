"""clients and units

Revision ID: e4d55cacc638
Revises: a3de112165a3

Revision generada con autogenerate; DDL congelado y compacto para mantener el
modulo bajo 300 lineas. NOT NULL, EXCLUDE y trigger revisados manualmente.
No importa modelos ni el glosario durante la ejecucion.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "e4d55cacc638"
down_revision: str | None = "a3de112165a3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("""
    CREATE TABLE clientes (
    nombre TEXT CONSTRAINT ob_clientes_nombre NOT NULL,
    razon_social TEXT,
    referencia_externa TEXT,
    estado TEXT DEFAULT 'active' CONSTRAINT ob_clientes_estado NOT NULL,
    notas TEXT,
    id_organizacion UUID CONSTRAINT ob_clientes_id_organizacion NOT NULL,
    id UUID DEFAULT uuidv7() CONSTRAINT ob_clientes_id NOT NULL,
    creado_en TIMESTAMP WITH TIME ZONE DEFAULT now() CONSTRAINT ob_clientes_creado_en NOT NULL,
    actualizado_en TIMESTAMP WITH TIME ZONE DEFAULT now() CONSTRAINT ob_clientes_actualizado_en NOT NULL,
    CONSTRAINT cp_clientes PRIMARY KEY (id),
    CONSTRAINT un_clientes_id_organizacion UNIQUE (id_organizacion, id),
    CONSTRAINT com_clientes_estado CHECK (estado IN ('active', 'inactive')),
    CONSTRAINT cf_clientes_id_organizacion_organizaciones FOREIGN KEY(id_organizacion) REFERENCES organizaciones (id)
    )
    """)
    op.execute(
        "CREATE UNIQUE INDEX un_clientes_nombre ON clientes (id_organizacion, lower(nombre))"
    )
    op.execute(r"""
    CREATE TABLE contactos (
    nombre_completo TEXT CONSTRAINT ob_contactos_nombre_completo NOT NULL,
    telefono_e164 TEXT CONSTRAINT ob_contactos_telefono_e164 NOT NULL,
    estado TEXT DEFAULT 'active' CONSTRAINT ob_contactos_estado NOT NULL,
    id_organizacion UUID CONSTRAINT ob_contactos_id_organizacion NOT NULL,
    id UUID DEFAULT uuidv7() CONSTRAINT ob_contactos_id NOT NULL,
    creado_en TIMESTAMP WITH TIME ZONE DEFAULT now() CONSTRAINT ob_contactos_creado_en NOT NULL,
    actualizado_en TIMESTAMP WITH TIME ZONE DEFAULT now() CONSTRAINT ob_contactos_actualizado_en NOT NULL,
    CONSTRAINT cp_contactos PRIMARY KEY (id),
    CONSTRAINT un_contactos_id_organizacion UNIQUE (id_organizacion, id),
    CONSTRAINT un_contactos_telefono_e164 UNIQUE (id_organizacion, telefono_e164),
    CONSTRAINT com_contactos_telefono_e164 CHECK (telefono_e164 ~ '^\+[1-9][0-9]{7,14}$'),
    CONSTRAINT com_contactos_estado CHECK (estado IN ('active', 'blocked')),
    CONSTRAINT cf_contactos_id_organizacion_organizaciones FOREIGN KEY(id_organizacion) REFERENCES organizaciones (id)
    )
    """)
    op.execute("""
    CREATE TABLE integraciones_wialon (
    id_organizacion UUID CONSTRAINT ob_integraciones_wialon_id_organizacion NOT NULL,
    nombre TEXT CONSTRAINT ob_integraciones_wialon_nombre NOT NULL,
    url_base TEXT CONSTRAINT ob_integraciones_wialon_url_base NOT NULL,
    referencia_secreto TEXT CONSTRAINT ob_integraciones_wialon_referencia_secreto NOT NULL,
    referencia_secreto_notificacion_web TEXT CONSTRAINT ob_integraciones_wialon_referencia_secreto_notificacion_web NOT NULL,
    mapeo_campos JSONB DEFAULT '{}'::jsonb CONSTRAINT ob_integraciones_wialon_mapeo_campos NOT NULL,
    estado TEXT DEFAULT 'active' CONSTRAINT ob_integraciones_wialon_estado NOT NULL,
    sincronizado_por_ultima_vez_en TIMESTAMP WITH TIME ZONE,
    id UUID DEFAULT uuidv7() CONSTRAINT ob_integraciones_wialon_id NOT NULL,
    creado_en TIMESTAMP WITH TIME ZONE DEFAULT now() CONSTRAINT ob_integraciones_wialon_creado_en NOT NULL,
    actualizado_en TIMESTAMP WITH TIME ZONE DEFAULT now() CONSTRAINT ob_integraciones_wialon_actualizado_en NOT NULL,
    CONSTRAINT cp_integraciones_wialon PRIMARY KEY (id),
    CONSTRAINT un_integraciones_wialon_id_organizacion UNIQUE (id_organizacion, id),
    CONSTRAINT un_integraciones_wialon_nombre UNIQUE (id_organizacion, nombre),
    CONSTRAINT com_integraciones_wialon_referencia_secreto CHECK (referencia_secreto ~ '^[A-Z][A-Z0-9_]{2,63}$'),
    CONSTRAINT com_integraciones_wialon_referencia_secreto_notificacion_web CHECK (referencia_secreto_notificacion_web ~ '^[A-Z][A-Z0-9_]{2,63}$'),
    CONSTRAINT com_integraciones_wialon_estado CHECK (estado IN ('active', 'paused')),
    CONSTRAINT cf_integraciones_wialon_id_organizacion_organizaciones FOREIGN KEY(id_organizacion) REFERENCES organizaciones (id)
    )
    """)
    op.execute("""
    CREATE TABLE clientes_contactos (
    id_organizacion UUID CONSTRAINT ob_clientes_contactos_id_organizacion NOT NULL,
    id_cliente UUID CONSTRAINT ob_clientes_contactos_id_cliente NOT NULL,
    id_contacto UUID CONSTRAINT ob_clientes_contactos_id_contacto NOT NULL,
    relacion TEXT,
    creado_en TIMESTAMP WITH TIME ZONE DEFAULT now() CONSTRAINT ob_clientes_contactos_creado_en NOT NULL,
    CONSTRAINT cp_clientes_contactos PRIMARY KEY (id_organizacion, id_cliente, id_contacto),
    CONSTRAINT cf_clientes_contactos_id_organizacion_clientes FOREIGN KEY(id_organizacion, id_cliente) REFERENCES clientes (id_organizacion, id) ON DELETE CASCADE,
    CONSTRAINT cf_clientes_contactos_id_organizacion_contactos FOREIGN KEY(id_organizacion, id_contacto) REFERENCES contactos (id_organizacion, id) ON DELETE CASCADE
    )
    """)
    op.execute("""
    CREATE TABLE cuentas_wialon (
    id_organizacion UUID CONSTRAINT ob_cuentas_wialon_id_organizacion NOT NULL,
    id_integracion UUID CONSTRAINT ob_cuentas_wialon_id_integracion NOT NULL,
    id_externo TEXT CONSTRAINT ob_cuentas_wialon_id_externo NOT NULL,
    nombre TEXT,
    estado TEXT DEFAULT 'observed' CONSTRAINT ob_cuentas_wialon_estado NOT NULL,
    id_cliente UUID,
    datos_crudos JSONB DEFAULT '{}'::jsonb CONSTRAINT ob_cuentas_wialon_datos_crudos NOT NULL,
    visto_por_primera_vez_en TIMESTAMP WITH TIME ZONE DEFAULT now() CONSTRAINT ob_cuentas_wialon_visto_por_primera_vez_en NOT NULL,
    visto_por_ultima_vez_en TIMESTAMP WITH TIME ZONE DEFAULT now() CONSTRAINT ob_cuentas_wialon_visto_por_ultima_vez_en NOT NULL,
    id UUID DEFAULT uuidv7() CONSTRAINT ob_cuentas_wialon_id NOT NULL,
    CONSTRAINT cp_cuentas_wialon PRIMARY KEY (id),
    CONSTRAINT un_cuentas_wialon_id_organizacion UNIQUE (id_organizacion, id),
    CONSTRAINT un_cuentas_wialon_id_integracion UNIQUE (id_integracion, id_externo),
    CONSTRAINT cf_cuentas_wialon_id_organizacion_integraciones_wialon FOREIGN KEY(id_organizacion, id_integracion) REFERENCES integraciones_wialon (id_organizacion, id) ON DELETE CASCADE,
    CONSTRAINT cf_cuentas_wialon_id_organizacion_clientes FOREIGN KEY(id_organizacion, id_cliente) REFERENCES clientes (id_organizacion, id),
    CONSTRAINT com_cuentas_wialon_estado CHECK (estado IN ('observed', 'confirmed', 'ignored')),
    CONSTRAINT cf_cuentas_wialon_id_organizacion_organizaciones FOREIGN KEY(id_organizacion) REFERENCES organizaciones (id)
    )
    """)
    op.execute("""
    CREATE TABLE registros_consentimiento (
    id_contacto UUID CONSTRAINT ob_registros_consentimiento_id_contacto NOT NULL,
    decision TEXT CONSTRAINT ob_registros_consentimiento_decision NOT NULL,
    origen TEXT CONSTRAINT ob_registros_consentimiento_origen NOT NULL,
    evidencia TEXT,
    ocurrido_en TIMESTAMP WITH TIME ZONE CONSTRAINT ob_registros_consentimiento_ocurrido_en NOT NULL,
    registrado_por UUID,
    id_organizacion UUID CONSTRAINT ob_registros_consentimiento_id_organizacion NOT NULL,
    id UUID DEFAULT uuidv7() CONSTRAINT ob_registros_consentimiento_id NOT NULL,
    creado_en TIMESTAMP WITH TIME ZONE DEFAULT now() CONSTRAINT ob_registros_consentimiento_creado_en NOT NULL,
    CONSTRAINT cp_registros_consentimiento PRIMARY KEY (id),
    CONSTRAINT un_registros_consentimiento_id_organizacion UNIQUE (id_organizacion, id),
    CONSTRAINT cf_registros_consentimiento_id_organizacion_contactos FOREIGN KEY(id_organizacion, id_contacto) REFERENCES contactos (id_organizacion, id),
    CONSTRAINT com_registros_consentimiento_decision CHECK (decision IN ('opt_in', 'opt_out')),
    CONSTRAINT com_registros_consentimiento_origen CHECK (origen IN ('web_form', 'whatsapp_reply', 'admin_import', 'customer_contract')),
    CONSTRAINT cf_registros_consentimiento_registrado_por_usuarios FOREIGN KEY(registrado_por) REFERENCES usuarios (id),
    CONSTRAINT cf_registros_consentimiento_id_organizacion_organizaciones FOREIGN KEY(id_organizacion) REFERENCES organizaciones (id)
    )
    """)
    op.execute(
        "CREATE INDEX idx_registros_consentimiento_contacto ON registros_consentimiento (id_organizacion, id_contacto, ocurrido_en DESC, id DESC)"
    )
    op.execute("""
    CREATE TABLE recursos_wialon (
    id_organizacion UUID CONSTRAINT ob_recursos_wialon_id_organizacion NOT NULL,
    id_integracion UUID CONSTRAINT ob_recursos_wialon_id_integracion NOT NULL,
    id_cuenta UUID,
    id_externo TEXT CONSTRAINT ob_recursos_wialon_id_externo NOT NULL,
    nombre TEXT,
    datos_crudos JSONB DEFAULT '{}'::jsonb CONSTRAINT ob_recursos_wialon_datos_crudos NOT NULL,
    visto_por_ultima_vez_en TIMESTAMP WITH TIME ZONE DEFAULT now() CONSTRAINT ob_recursos_wialon_visto_por_ultima_vez_en NOT NULL,
    id UUID DEFAULT uuidv7() CONSTRAINT ob_recursos_wialon_id NOT NULL,
    CONSTRAINT cp_recursos_wialon PRIMARY KEY (id),
    CONSTRAINT un_recursos_wialon_id_organizacion UNIQUE (id_organizacion, id),
    CONSTRAINT un_recursos_wialon_id_integracion UNIQUE (id_integracion, id_externo),
    CONSTRAINT cf_recursos_wialon_id_organizacion_integraciones_wialon FOREIGN KEY(id_organizacion, id_integracion) REFERENCES integraciones_wialon (id_organizacion, id) ON DELETE CASCADE,
    CONSTRAINT cf_recursos_wialon_id_organizacion_cuentas_wialon FOREIGN KEY(id_organizacion, id_cuenta) REFERENCES cuentas_wialon (id_organizacion, id),
    CONSTRAINT cf_recursos_wialon_id_organizacion_organizaciones FOREIGN KEY(id_organizacion) REFERENCES organizaciones (id)
    )
    """)
    op.execute("""
    CREATE TABLE unidades (
    id_organizacion UUID CONSTRAINT ob_unidades_id_organizacion NOT NULL,
    id_integracion UUID CONSTRAINT ob_unidades_id_integracion NOT NULL,
    id_recurso UUID,
    id_externo TEXT CONSTRAINT ob_unidades_id_externo NOT NULL,
    nombre TEXT CONSTRAINT ob_unidades_nombre NOT NULL,
    alias TEXT,
    placa TEXT,
    estado TEXT DEFAULT 'active' CONSTRAINT ob_unidades_estado NOT NULL,
    datos_crudos JSONB DEFAULT '{}'::jsonb CONSTRAINT ob_unidades_datos_crudos NOT NULL,
    visto_por_ultima_vez_en TIMESTAMP WITH TIME ZONE,
    sincronizado_por_ultima_vez_en TIMESTAMP WITH TIME ZONE,
    id UUID DEFAULT uuidv7() CONSTRAINT ob_unidades_id NOT NULL,
    creado_en TIMESTAMP WITH TIME ZONE DEFAULT now() CONSTRAINT ob_unidades_creado_en NOT NULL,
    actualizado_en TIMESTAMP WITH TIME ZONE DEFAULT now() CONSTRAINT ob_unidades_actualizado_en NOT NULL,
    CONSTRAINT cp_unidades PRIMARY KEY (id),
    CONSTRAINT un_unidades_id_organizacion UNIQUE (id_organizacion, id),
    CONSTRAINT un_unidades_id_integracion UNIQUE (id_integracion, id_externo),
    CONSTRAINT cf_unidades_id_organizacion_integraciones_wialon FOREIGN KEY(id_organizacion, id_integracion) REFERENCES integraciones_wialon (id_organizacion, id) ON DELETE CASCADE,
    CONSTRAINT cf_unidades_id_organizacion_recursos_wialon FOREIGN KEY(id_organizacion, id_recurso) REFERENCES recursos_wialon (id_organizacion, id),
    CONSTRAINT com_unidades_estado CHECK (estado IN ('active', 'inactive')),
    CONSTRAINT cf_unidades_id_organizacion_organizaciones FOREIGN KEY(id_organizacion) REFERENCES organizaciones (id)
    )
    """)
    op.execute(
        "CREATE INDEX idx_unidades_organizacion_nombre ON unidades (id_organizacion, lower(nombre))"
    )
    op.execute("""
    CREATE TABLE asignaciones_unidades (
    id_unidad UUID CONSTRAINT ob_asignaciones_unidades_id_unidad NOT NULL,
    id_cliente UUID CONSTRAINT ob_asignaciones_unidades_id_cliente NOT NULL,
    valido_desde TIMESTAMP WITH TIME ZONE CONSTRAINT ob_asignaciones_unidades_valido_desde NOT NULL,
    valido_hasta TIMESTAMP WITH TIME ZONE,
    creado_por UUID,
    id_organizacion UUID CONSTRAINT ob_asignaciones_unidades_id_organizacion NOT NULL,
    id UUID DEFAULT uuidv7() CONSTRAINT ob_asignaciones_unidades_id NOT NULL,
    creado_en TIMESTAMP WITH TIME ZONE DEFAULT now() CONSTRAINT ob_asignaciones_unidades_creado_en NOT NULL,
    CONSTRAINT cp_asignaciones_unidades PRIMARY KEY (id),
    CONSTRAINT un_asignaciones_unidades_id_organizacion UNIQUE (id_organizacion, id),
    CONSTRAINT cf_asignaciones_unidades_id_organizacion_unidades FOREIGN KEY(id_organizacion, id_unidad) REFERENCES unidades (id_organizacion, id),
    CONSTRAINT cf_asignaciones_unidades_id_organizacion_clientes FOREIGN KEY(id_organizacion, id_cliente) REFERENCES clientes (id_organizacion, id),
    CONSTRAINT com_asignaciones_unidades_vigencia CHECK (valido_hasta IS NULL OR valido_hasta > valido_desde),
    CONSTRAINT com_asignaciones_unidades_sin_solapes EXCLUDE USING gist (id_organizacion WITH =, id_unidad WITH =, tstzrange(valido_desde, valido_hasta, '[)') WITH &&),
    CONSTRAINT cf_asignaciones_unidades_creado_por_usuarios FOREIGN KEY(creado_por) REFERENCES usuarios (id),
    CONSTRAINT cf_asignaciones_unidades_id_organizacion_organizaciones FOREIGN KEY(id_organizacion) REFERENCES organizaciones (id)
    )
    """)
    op.execute("""
    CREATE TABLE permisos_acceso_unidades (
    id_contacto UUID CONSTRAINT ob_permisos_acceso_unidades_id_contacto NOT NULL,
    id_unidad UUID CONSTRAINT ob_permisos_acceso_unidades_id_unidad NOT NULL,
    otorgado_por UUID,
    valido_desde TIMESTAMP WITH TIME ZONE DEFAULT now() CONSTRAINT ob_permisos_acceso_unidades_valido_desde NOT NULL,
    valido_hasta TIMESTAMP WITH TIME ZONE,
    revocado_en TIMESTAMP WITH TIME ZONE,
    id_organizacion UUID CONSTRAINT ob_permisos_acceso_unidades_id_organizacion NOT NULL,
    id UUID DEFAULT uuidv7() CONSTRAINT ob_permisos_acceso_unidades_id NOT NULL,
    creado_en TIMESTAMP WITH TIME ZONE DEFAULT now() CONSTRAINT ob_permisos_acceso_unidades_creado_en NOT NULL,
    CONSTRAINT cp_permisos_acceso_unidades PRIMARY KEY (id),
    CONSTRAINT un_permisos_acceso_unidades_id_organizacion UNIQUE (id_organizacion, id),
    CONSTRAINT cf_permisos_acceso_unidades_id_organizacion_contactos FOREIGN KEY(id_organizacion, id_contacto) REFERENCES contactos (id_organizacion, id),
    CONSTRAINT cf_permisos_acceso_unidades_id_organizacion_unidades FOREIGN KEY(id_organizacion, id_unidad) REFERENCES unidades (id_organizacion, id),
    CONSTRAINT com_permisos_acceso_unidades_vigencia CHECK (valido_hasta IS NULL OR valido_hasta > valido_desde),
    CONSTRAINT cf_permisos_acceso_unidades_otorgado_por_usuarios FOREIGN KEY(otorgado_por) REFERENCES usuarios (id),
    CONSTRAINT cf_permisos_acceso_unidades_id_organizacion_organizaciones FOREIGN KEY(id_organizacion) REFERENCES organizaciones (id)
    )
    """)
    op.execute(
        "CREATE INDEX idx_permisos_acceso_unidades_contacto_vigente ON permisos_acceso_unidades (id_organizacion, id_contacto) WHERE revocado_en IS NULL"
    )
    op.execute(
        "CREATE UNIQUE INDEX un_permisos_acceso_unidades_vigentes ON permisos_acceso_unidades (id_organizacion, id_contacto, id_unidad) WHERE revocado_en IS NULL"
    )
    op.execute("""
    CREATE TRIGGER dis_registros_consentimiento_solo_insercion
    BEFORE UPDATE OR DELETE ON registros_consentimiento
    FOR EACH ROW EXECUTE FUNCTION impedir_actualizacion_eliminacion()
    """)


def downgrade() -> None:
    op.drop_table("permisos_acceso_unidades")
    op.drop_table("asignaciones_unidades")
    op.drop_table("unidades")
    op.drop_table("recursos_wialon")
    op.drop_table("registros_consentimiento")
    op.drop_table("cuentas_wialon")
    op.drop_table("clientes_contactos")
    op.drop_table("integraciones_wialon")
    op.drop_table("contactos")
    op.drop_table("clientes")
