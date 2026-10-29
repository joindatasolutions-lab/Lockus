"""Rebuild daily usage aggregates with a PostgreSQL upsert."""

from sqlalchemy import text
from sqlalchemy.orm import Session


def rollup_usage(db: Session) -> int:
    db.execute(
        text("""
        DELETE FROM resumenes_consumo_diario r WHERE NOT EXISTS (
          SELECT 1 FROM eventos_consumo e
          WHERE e.id_organizacion = r.id_organizacion
            AND e.id_cliente IS NOT DISTINCT FROM r.id_cliente
            AND (e.ocurrido_en AT TIME ZONE 'UTC')::date = r.fecha_consumo
            AND e.tipo = r.tipo AND coalesce(e.categoria, '') = r.categoria
            AND coalesce(e.direccion, '') = r.direccion
        )
    """)
    )
    result = db.execute(
        text("""
        INSERT INTO resumenes_consumo_diario
          (id_organizacion, id_cliente, fecha_consumo, tipo, categoria, direccion,
           cantidad, costo_estimado_usd, cantidad_pendiente, tokens_total)
        SELECT id_organizacion, id_cliente, (ocurrido_en AT TIME ZONE 'UTC')::date,
          tipo, coalesce(categoria, ''), coalesce(direccion, ''), sum(cantidad),
          sum(costo_estimado_usd),
          coalesce(sum(cantidad) FILTER (WHERE estado_costo = 'pending_official_rate'), 0),
          sum(coalesce(tokens_entrada, 0) + coalesce(tokens_cache, 0) + coalesce(tokens_salida, 0))
        FROM eventos_consumo
        GROUP BY id_organizacion, id_cliente, (ocurrido_en AT TIME ZONE 'UTC')::date,
          tipo, coalesce(categoria, ''), coalesce(direccion, '')
        ON CONFLICT (id_organizacion,
          (coalesce(id_cliente, '00000000-0000-0000-0000-000000000000'::uuid)),
          fecha_consumo, tipo, categoria, direccion)
        DO UPDATE SET cantidad = excluded.cantidad,
          costo_estimado_usd = excluded.costo_estimado_usd,
          cantidad_pendiente = excluded.cantidad_pendiente, tokens_total = excluded.tokens_total,
          calculado_en = now()
        RETURNING id
    """)
    )
    return len(result.all())
