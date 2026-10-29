"""events and rules

Revision ID: 00ef2f6ef00c
Revises: f59a3a710f14
"""

from collections.abc import Sequence

from alembic import op
from sqlalchemy.orm import Session

from lockus.db.partitions import ensure_partitions

revision: str = "00ef2f6ef00c"
down_revision: str | None = "f59a3a710f14"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("""CREATE TABLE plantillas_mensajes (
      id uuid DEFAULT uuidv7() NOT NULL, id_organizacion uuid NOT NULL REFERENCES organizaciones(id),
      nombre text NOT NULL, nombre_plantilla_meta text NOT NULL, idioma text NOT NULL DEFAULT 'es_MX',
      categoria text NOT NULL, estado text NOT NULL DEFAULT 'draft', vista_previa_cuerpo text NOT NULL,
      nombres_parametros text[] NOT NULL DEFAULT '{}', creado_en timestamptz NOT NULL DEFAULT now(),
      actualizado_en timestamptz NOT NULL DEFAULT now(), CONSTRAINT cp_plantillas_mensajes PRIMARY KEY(id),
      CONSTRAINT un_plantillas_mensajes_id_organizacion UNIQUE(id_organizacion,id),
      CONSTRAINT un_plantillas_mensajes_nombre UNIQUE(id_organizacion,nombre),
      CONSTRAINT com_plantillas_mensajes_categoria CHECK(categoria IN ('marketing','utility','authentication')),
      CONSTRAINT com_plantillas_mensajes_estado CHECK(estado IN ('draft','pending','approved','rejected','disabled'))
    )""")
    op.execute("""CREATE TABLE reglas_notificacion (
      id uuid NOT NULL DEFAULT uuidv7(), id_organizacion uuid NOT NULL REFERENCES organizaciones(id),
      id_cliente uuid NOT NULL, nombre text NOT NULL, tipo_evento text NOT NULL, ids_unidades uuid[],
      id_plantilla uuid NOT NULL, fuentes_parametros text[] NOT NULL DEFAULT '{}',
      caducidad_segundos integer NOT NULL DEFAULT 1800, espera_segundos integer NOT NULL DEFAULT 0,
      activa boolean NOT NULL DEFAULT true, creado_por uuid REFERENCES usuarios(id),
      creado_en timestamptz NOT NULL DEFAULT now(), actualizado_en timestamptz NOT NULL DEFAULT now(),
      CONSTRAINT cp_reglas_notificacion PRIMARY KEY(id),
      CONSTRAINT un_reglas_notificacion_id_organizacion UNIQUE(id_organizacion,id),
      CONSTRAINT cf_reglas_notificacion_id_organizacion_clientes FOREIGN KEY(id_organizacion,id_cliente) REFERENCES clientes(id_organizacion,id),
      CONSTRAINT cf_reglas_notificacion_id_organizacion_plantillas_mensajes FOREIGN KEY(id_organizacion,id_plantilla) REFERENCES plantillas_mensajes(id_organizacion,id),
      CONSTRAINT com_reglas_notificacion_caducidad_segundos CHECK(caducidad_segundos BETWEEN 60 AND 86400),
      CONSTRAINT com_reglas_notificacion_espera_segundos CHECK(espera_segundos >= 0)
    )""")
    op.execute(
        "CREATE INDEX idx_reglas_notificacion_busqueda ON reglas_notificacion (id_organizacion,id_cliente,tipo_evento) WHERE activa"
    )
    op.execute("""CREATE TABLE destinatarios_reglas (
      id_organizacion uuid NOT NULL, id_regla uuid NOT NULL, id_contacto uuid NOT NULL,
      creado_en timestamptz NOT NULL DEFAULT now(),
      CONSTRAINT cp_destinatarios_reglas PRIMARY KEY(id_organizacion,id_regla,id_contacto),
      CONSTRAINT cf_destinatarios_reglas_id_organizacion_reglas_notificacion FOREIGN KEY(id_organizacion,id_regla) REFERENCES reglas_notificacion(id_organizacion,id) ON DELETE CASCADE,
      CONSTRAINT cf_destinatarios_reglas_id_organizacion_contactos FOREIGN KEY(id_organizacion,id_contacto) REFERENCES contactos(id_organizacion,id)
    )""")
    op.execute("""CREATE TABLE eventos_gps (
      id uuid NOT NULL DEFAULT uuidv7(), ocurrido_en timestamptz NOT NULL,
      id_organizacion uuid NOT NULL REFERENCES organizaciones(id), id_integracion uuid NOT NULL,
      id_unidad uuid NOT NULL, tipo_evento text NOT NULL, recibido_en timestamptz NOT NULL DEFAULT now(),
      latitud numeric(9,6), longitud numeric(9,6), velocidad_kmh numeric(6,1), direccion text,
      id_evento_externo text, id_evento_entrada uuid, id_carga_cruda uuid,
      CONSTRAINT cp_eventos_gps PRIMARY KEY(id,ocurrido_en),
      CONSTRAINT cf_eventos_gps_id_organizacion_integraciones_wialon FOREIGN KEY(id_organizacion,id_integracion) REFERENCES integraciones_wialon(id_organizacion,id),
      CONSTRAINT cf_eventos_gps_id_organizacion_unidades FOREIGN KEY(id_organizacion,id_unidad) REFERENCES unidades(id_organizacion,id),
      CONSTRAINT com_eventos_gps_latitud CHECK(latitud BETWEEN -90 AND 90),
      CONSTRAINT com_eventos_gps_longitud CHECK(longitud BETWEEN -180 AND 180),
      CONSTRAINT com_eventos_gps_velocidad_kmh CHECK(velocidad_kmh >= 0)
    ) PARTITION BY RANGE (ocurrido_en)""")
    op.execute(
        "CREATE INDEX idx_eventos_gps_unidad_fecha ON eventos_gps (id_organizacion,id_unidad,ocurrido_en DESC)"
    )
    op.execute(
        "CREATE UNIQUE INDEX un_eventos_gps_externo ON eventos_gps (id_integracion,id_evento_externo,ocurrido_en) WHERE id_evento_externo IS NOT NULL"
    )
    op.execute("""CREATE TABLE mensajes_salientes (
      id uuid NOT NULL DEFAULT uuidv7(), creado_en timestamptz NOT NULL DEFAULT now(),
      id_organizacion uuid NOT NULL REFERENCES organizaciones(id), id_cliente uuid, id_contacto uuid NOT NULL,
      id_conversacion uuid, id_regla uuid, id_plantilla uuid, id_evento_gps uuid, id_ejecucion_prueba uuid,
      tipo text NOT NULL, categoria text NOT NULL, cuerpo_renderizado text NOT NULL,
      parametros jsonb NOT NULL DEFAULT '[]'::jsonb, estado text NOT NULL DEFAULT 'queued',
      codigo_fallo text, wamid text, proveedor text, intentos integer NOT NULL DEFAULT 0,
      envio_iniciado_en timestamptz, enviado_en timestamptz, entregado_en timestamptz, leido_en timestamptz,
      CONSTRAINT cp_mensajes_salientes PRIMARY KEY(id,creado_en),
      CONSTRAINT cf_mensajes_salientes_id_organizacion_contactos FOREIGN KEY(id_organizacion,id_contacto) REFERENCES contactos(id_organizacion,id),
      CONSTRAINT cf_mensajes_salientes_id_organizacion_clientes FOREIGN KEY(id_organizacion,id_cliente) REFERENCES clientes(id_organizacion,id),
      CONSTRAINT cf_mensajes_salientes_id_organizacion_reglas_notificacion FOREIGN KEY(id_organizacion,id_regla) REFERENCES reglas_notificacion(id_organizacion,id),
      CONSTRAINT cf_mensajes_salientes_id_organizacion_plantillas_mensajes FOREIGN KEY(id_organizacion,id_plantilla) REFERENCES plantillas_mensajes(id_organizacion,id),
      CONSTRAINT com_mensajes_salientes_tipo CHECK(tipo IN ('template','text')),
      CONSTRAINT com_mensajes_salientes_categoria CHECK(categoria IN ('marketing','utility','authentication','service')),
      CONSTRAINT com_mensajes_salientes_estado CHECK(estado IN ('queued','sending','sent','delivered','read','failed','expired','blocked_by_budget')),
      CONSTRAINT com_mensajes_salientes_proveedor CHECK(proveedor IN ('meta','fake'))
    ) PARTITION BY RANGE (creado_en)""")
    op.execute(
        "CREATE INDEX idx_mensajes_salientes_wamid ON mensajes_salientes(wamid) WHERE wamid IS NOT NULL"
    )
    op.execute(
        "CREATE INDEX idx_mensajes_salientes_organizacion_fecha ON mensajes_salientes(id_organizacion,creado_en DESC)"
    )
    op.execute(
        "CREATE INDEX idx_mensajes_salientes_cliente_fecha ON mensajes_salientes(id_organizacion,id_cliente,creado_en DESC)"
    )
    op.execute(
        "CREATE INDEX idx_mensajes_salientes_enviando ON mensajes_salientes(envio_iniciado_en) WHERE estado = 'sending'"
    )
    # PostgreSQL asigna nombres automaticos a las referencias simples y a NOT NULL.
    names = {
        "plantillas_mensajes": ("id_organizacion", "organizaciones"),
        "reglas_notificacion": ("id_organizacion", "organizaciones"),
        "eventos_gps": ("id_organizacion", "organizaciones"),
        "mensajes_salientes": ("id_organizacion", "organizaciones"),
    }
    for table, (column, target) in names.items():
        op.execute(
            f'ALTER TABLE "{table}" RENAME CONSTRAINT "{table}_{column}_fkey" TO "cf_{table}_{column}_{target}"'
        )
    op.execute(
        "ALTER TABLE reglas_notificacion RENAME CONSTRAINT reglas_notificacion_creado_por_fkey TO cf_reglas_notificacion_creado_por_usuarios"
    )
    bind = op.get_bind()
    for table in (*names, "destinatarios_reglas"):
        rows = bind.exec_driver_sql(
            "SELECT c.conname, a.attname FROM pg_constraint c JOIN pg_class r ON r.oid=c.conrelid "
            "JOIN pg_attribute a ON a.attrelid=r.oid AND a.attnum=c.conkey[1] "
            "WHERE r.relname=%s AND c.contype='n'",
            (table,),
        )
        for old, column in rows:
            op.execute(f'ALTER TABLE "{table}" RENAME CONSTRAINT "{old}" TO "ob_{table}_{column}"')
    with Session(bind=op.get_bind()) as session:
        ensure_partitions(session, months_ahead=3)
        session.flush()


def downgrade() -> None:
    for table in (
        "mensajes_salientes",
        "eventos_gps",
        "destinatarios_reglas",
        "reglas_notificacion",
        "plantillas_mensajes",
    ):
        op.execute(f"DROP TABLE {table}")
