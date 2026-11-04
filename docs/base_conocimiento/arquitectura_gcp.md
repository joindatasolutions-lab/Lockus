# Arquitectura RAG sugerida en Google Cloud

## Componentes
- WhatsApp Business Platform / webhook autenticado -> Cloud Run (FastAPI).
- Autenticación de contacto -> mapeo `wa_contact_id -> tenant_id -> allowed_wialon_unit_ids` en Cloud SQL. Permisos backend por cada petición y cada herramienta.
- Orquestador IA: clasificación, consultas semánticas y function calling con esquema validado.
- Documentos y FAQ: Cloud Storage para originales versionados; Cloud SQL PostgreSQL + extensión `vector` (pgvector) para chunks y embeddings; índices y filtrado por tenant.
- Integración Wialon Hosting: adaptador con timeout, reintentos acotados, rate limiting, tokens de mínimo privilegio en Secret Manager.
- Auditoría y observabilidad: Cloud Logging (sin credenciales ni coordenadas innecesarias), métricas, trazas y alarmas.
- Cola opcional: Cloud Tasks / Pub/Sub para eventos de alertas y envío fiable de WhatsApp con deduplicación.

## Pipeline de ingestión
1. Revisión de licencias y permisos de uso de documentación externa. Conservar enlaces y fragmentos parafraseados, no copiar manuales completos indiscriminadamente.
2. Ingestar `faq_wialon.jsonl` y documentación interna aprobada; normalizar idioma, versión, publicación y fuente.
3. Separar en fragmentos por pregunta/procedimiento y generar embeddings con un modelo compatible.
4. Almacenar texto, metadata, embeddings, control de accesos y hash de versión.
5. Recuperar con búsqueda vectorial + léxica, filtrar permisos, rerankear y construir contexto acotado.
6. Responder usando citas internas, registrar métricas de calidad y derivar fallos a un humano.

## Consideraciones de diseño
- Índice compartido con contenidos globales (`tenant_id` NULL) e internos por cliente (`tenant_id` específico); no mezclar contenidos privados entre tenants.
- FAQ y telemetría son ámbitos diferentes: jamás indexar ubicación viva como hecho permanente del RAG.
- Reindexación programada, revisión humana para artículos críticos, publicación de versiones, expiración de conocimiento y borrado por tenant.
- Limitar costos por cliente y registrar consultas, tokens, tiempos y resoluciones. No guardar conversaciones completas sin política de retención y consentimiento aplicables.
- Comprobar compatibilidad de la extensión vectorial con la versión de Cloud SQL utilizada, así como cuotas y permisos.

## Esquema lógico de autorización
`tenants(id, wialon_account_id, whatsapp_enabled)`
`contacts(id, tenant_id, phone_e164, verified, active)`
`contact_units(contact_id, wialon_unit_id, can_view_location, can_view_history)`
`kb_documents(id, tenant_id_nullable, category, title, source_uri, status, updated_at)`
`kb_chunks(id, document_id, chunk_text, embedding, metadata)`
`support_tickets(id, tenant_id, contact_id, unit_id_nullable, severity, status)`
`audit_events(id, tenant_id, contact_id, action, object_id, outcome, created_at)`

## Herramientas backend
`list_authorized_units`, `get_unit_last_position`, `get_unit_connection_status`, `get_unit_history`, `get_unit_report`, `get_geofence_events`, `get_unit_alerts`, `create_support_ticket`.
No publicar herramientas destructivas en el agente.
