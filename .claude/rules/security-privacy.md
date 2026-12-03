---
description: Seguridad, privacidad y autorizacion
paths:
  - "src/lockus/security/**"
  - "src/lockus/api/**"
  - "src/lockus/domain/**"
  - "src/lockus/ai/**"
---

# Seguridad y privacidad

- La autorizacion se comprueba SIEMPRE en el servidor mediante dependencias (`require_role`, `tenant_context`); ocultar un boton no es un permiso.
- El tenant sale de la sesion o del grant break-glass vigente; se ignora cualquier `tenant_id` del cliente. Un id de otro tenant responde 404.
- `super_admin` no tiene `tenant_id` y no lee conversaciones ni telefonos sin `break_glass_grants` activo (motivo ≥ 10 caracteres, ≤ 60 minutos, auditado).
- Contrasenas: argon2id; sesiones: token aleatorio, solo el sha256 en BD; cookies `HttpOnly`, `Secure`, `SameSite=Lax`; CSRF por doble envio (`X-CSRF-Token`).
- Logs: JSON, sin secretos ni cuerpos de mensaje; telefonos siempre con `mask_phone` (`+52xxxxxxx5678`).
- Webhooks: verificar firma/clave ANTES de parsear el cuerpo; comparar en tiempo constante (`hmac.compare_digest`).
- Herramientas de IA: solo lectura (`SET TRANSACTION READ ONLY`), todas detras de `authorize_unit_access` (deny-by-default), todas auditadas en `ai_tool_executions`. El modelo recibe alias `unit_ref`, nunca ids internos.
- Identidad por WhatsApp: el numero del remitente sirve para dirigir los mensajes. La identidad se acredita con una sesion de Lockus o, en el flujo del paso 23, con Wialon. Sin sesion solo se envian los mensajes fijos de acceso (pedir usuario, pedir contrasena, error generico), identicos exista o no el usuario; nunca herramienta, modelo ni cuerpo guardado. La contrasena existe como hash argon2id (verificacion) y copia cifrada Fernet (para que el admin la vea, cada vista auditada): nunca en claro en BD, logs, `audit_log` ni `inbox_events`.
- Nada de lectura/impresion de `.env` ni `credential_whatsapp.env`. Los secretos se resuelven con `resolve_secret(ref)` desde variables de entorno.
- Sin dependencias nuevas sin motivo en el commit; los errores devuelven `application/problem+json` sin trazas.

- Paso 23: el enlace dura 10 minutos, se vincula al estado de acceso de la conversacion y se consume de forma atomica antes de llamar a Wialon. Solo se conserva la huella SHA-256 del nonce en la tabla de enlaces, sin nonce ni credencial en auditoria. El navegador acepta la credencial exclusivamente en el fragmento, lo elimina y envia la credencial por POST. Nunca se guarda ni se registra el token. Solo se permiten servicios de lectura de Wialon. La resolucion de cliente y el alcance de unidades son deny-by-default.
