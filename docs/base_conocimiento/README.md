# Lockus — Base de conocimiento RAG para Wialon Hosting

**Versión:** borrador 0.1 — 2026-11-03  
**Cobertura:** 67 preguntas/respuestas en 12 categorías.  
**Estado:** paquete de contenidos y diseño técnico; no es una integración desplegada ni una API activa.

## Archivos
- `faq_wialon.jsonl`: una entrada JSON por pregunta, formato ideal para ingestión RAG.
- `faq_wialon.csv`: revisión humana en Excel / Google Sheets.
- `base_conocimiento.md`: manual legible para soporte y agente.
- `prompt_agente.md`: política y prompt de sistema de referencia.
- `arquitectura_gcp.md`: infraestructura, modelo lógico y pipeline.
- `evaluacion_y_politicas.md`: pruebas y datos pendientes de Lockus.

## Uso
1. Revisar las respuestas con el equipo de soporte antes de publicar.
2. Marcar cada artículo aprobado y asociar documentación propia.
3. Generar embeddings de `question + aliases + answer` y almacenar chunks en pgvector.
4. Restringir consultas por tenant y permisos de unidad antes de invocar Wialon.
5. Conectar adaptador de herramientas Wialon y webhook WhatsApp en Cloud Run.
6. Evaluar con preguntas reales y casos de seguridad; solo entonces habilitar a clientes.

## Fuentes de referencia
- Manual oficial Wialon Hosting: https://help.wialon.com/es/wialon-hosting/user-guide/quick-start
- Seguimiento: https://help.wialon.com/es/wialon-hosting/user-guide/monitoring-system/monitoring
- Geocercas: https://help.wialon.com/en/wialon-hosting/user-guide/monitoring-system/geofences
- Notificaciones: https://help.wialon.com/en/wialon-hosting/user-guide/monitoring-system/notifications
- Recorridos: https://help.wialon.com/en/wialon-hosting/user-guide/monitoring-system/tracks/managing-tracks
- Tokens y permisos: https://help.wialon.com/es/api/user-guide/data-format/tokens

**Nota:** Las respuestas están redactadas como guías operativas, no como transcripciones de los manuales. Las políticas de Lockus se dejan como pendientes en vez de asumirlas.
