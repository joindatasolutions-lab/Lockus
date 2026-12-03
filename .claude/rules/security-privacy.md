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
- Identidad por WhatsApp: el número del remitente sirve para dirigir los mensajes. La identidad se acredita con una sesión de Lockus o, en el flujo del paso 23, con Wialon. Sin sesión solo se envían mensajes fijos de acceso, como el menú, el enlace de Wialon, los errores y la confirmación. Se encolan dentro de la ventana de 24 h del remitente, sin tope diario. El atajo administrativo de Lockus conserva una respuesta genérica ante los fallos y aplica un bloqueo de 30 minutos al alcanzar `WHATSAPP_ACCESS_MAX_ATTEMPTS` dentro de `WHATSAPP_ACCESS_WINDOW_MINUTES`. El flujo mantiene fuera las herramientas, los modelos y el almacenamiento del cuerpo del mensaje. La contraseña se verifica con un hash argon2id y tiene una copia cifrada con Fernet para la vista del administrador, que se audita en cada consulta. La contraseña en claro queda fuera de la BD, los logs, `audit_log` e `inbox_events`.
- Nada de lectura/impresion de `.env` ni `credential_whatsapp.env`. Los secretos se resuelven con `resolve_secret(ref)` desde variables de entorno.
- Sin dependencias nuevas sin motivo en el commit; los errores devuelven `application/problem+json` sin trazas.

- Paso 23. Cada solicitud de acceso a Wialon emite un enlace de un solo uso que vence en 10 minutos. La vista previa valida el enlace y el GET de retorno consume el nonce de forma atomica antes de canjear el AuthHash con `core/use_auth_hash`. Solo se conserva la huella SHA-256 del nonce en la tabla de enlaces. El AuthHash dura dos minutos hasta su primer uso. Los registros HTTP administrados por Cloud Run pueden incluir la consulta con el hash ya consumido tras un canje exitoso. En retornos rechazados antes del canje puede seguir vigente hasta su expiracion. Wialon devuelve el AuthHash en `access_hash` y usa `svc_error=0` para indicar exito. La aplicacion redacta `access_hash` y los nombres de respaldo `authHash`, `auth_hash` y `access_token`. Ignora `wialon_sdk_url` y usa `WIALON_BASE_URL` para el canje. El AuthHash y el token quedan fuera de BD y auditoria.
- El acceso con cliente resuelto y unidades autorizadas registra `opt_in` de origen `wialon_login` para respuestas del chat en ese numero. La evidencia contiene los IDs del usuario Wialon y del enlace. Las alertas requieren destinatario de regla y consentimiento para alertas. BAJA registra `opt_out` de origen `whatsapp_reply`, revoca la sesion e invalida los enlaces del numero. La confirmacion fija usa la excepcion de autenticacion.
- Cada autorizacion cruza el inventario visible al entrar con las asignaciones vigentes del cliente resuelto.
- Decisión del 2026-12-03. El acceso por Wialon resuelve el cliente por asociación explícita del usuario, luego por cuenta asociada vía `bact` y finalmente por las asignaciones vigentes de sus unidades visibles en la organización. El último paso exige exactamente un cliente activo y se recalcula en cada inicio de sesión. Las dos asociaciones administrativas tienen prioridad. El alcance cruza las unidades visibles con las unidades activas asignadas al cliente y se verifica en cada autorización. Se rechaza el acceso si el alcance queda vacío. El panel muestra el motivo del rechazo de los usuarios sin asociación manual y WhatsApp conserva la respuesta genérica.
