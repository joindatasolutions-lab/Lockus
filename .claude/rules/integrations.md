---
description: Integraciones (Wialon, Meta, Pub/Sub), cola y motor de reglas
paths:
  - "src/lockus/integrations/**"
  - "src/lockus/messaging/**"
  - "src/lockus/queue/**"
  - "src/lockus/rules/**"
---

# Integraciones, cola y reglas

- Capas: `integrations/wialon/{client,fake,redact}.py` solo importan `core`; `{discovery,sync,replay}.py` importan `core`, `db`, `queue` y `domain.clients`; `messaging`→`finops`,`ai` y `ai`→`finops` estan permitidos; solo `queue/internal_auth.py` importa `fastapi`.
- Cada servicio externo va detras de un protocolo con fake: `WialonClient`, `WhatsAppProvider`, `AIClient`, `Publisher`. El codigo de negocio depende del protocolo; las pruebas y el modo local usan el fake.
- HTTP: solo `httpx2` con `transport` inyectable. Prohibido `httpx`, `requests` y `respx`. Las pruebas jamas tocan la red.
- Wialon es SOLO LECTURA: `ALLOWED_SERVICES` es una lista blanca; no hay escrituras ni comandos hacia Wialon.
- Meta: firma `X-Hub-Signature-256` sobre el cuerpo crudo; el `wamid` es la clave de idempotencia; fuera de la ventana de 24 h solo plantillas `approved`.
- Antes de encolar: consentimiento `opt_in` vigente. Orden de decisiones al enviar: kill switch (antes de reclamar la fila) → consentimiento → ventana/plantilla → presupuesto → modo prueba → proveedor.
- Politica stale: un evento mas antiguo que `stale_after_seconds` (default 1800) queda `expired` y no se envia.
- Reintentos: full jitter (`random.uniform(0, min(cap, base * 2**attempt))`), maximo `OUTBOX_MAX_ATTEMPTS`, luego `dead` y DLQ. Nada de colas en memoria ni hilos de larga vida: la cola es Postgres.
- Todo mensaje o llamada de IA genera un `usage_events` idempotente por `(source_type, source_id)`.
- El token de Wialon y las llaves de Meta/OpenAI nunca se guardan en BD ni en logs: `secret_ref` es el nombre de una variable de entorno.
