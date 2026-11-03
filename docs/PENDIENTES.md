# Pendientes

Última revisión: 3 de noviembre de 2026.

## Producto

### 1. Alertas por WhatsApp (de un evento de Wialon a un mensaje al cliente)
Después de comprobar al agente, el siguiente paso es el camino de las alertas por WhatsApp: una plantilla aprobada por Meta, una regla de alerta en el panel y el contacto con consentimiento. Es lo que hace que un evento de Wialon llegue como mensaje a un cliente.

Estado: no probado. Ya funciona la parte de entrada (Wialon envía avisos, Lockus los guarda como eventos GPS) y el agente que responde preguntas. Falta:
- Crear la plantilla en Lockus y enviarla a aprobar a Meta (fuera de la ventana de 24 horas solo se envían plantillas aprobadas).
- Crear la regla en el panel (tipo de evento, plantilla, destinatarios).
- Una notificación de Wialon por cada tipo de alerta, con su `tipo=...` fijo en el texto (Wialon no tiene una etiqueta de tipo de evento).
- Preferir "cuando cambia de estado" a "para cada mensaje" en las alertas reales.

### 2. Nuevas funcionalidades del agente (pedidas por el equipo)
1. Responder preguntas de la base de conocimiento de Wialon: funcionalidades, configuraciones, preguntas frecuentes.
2. Que el cliente se autentique **por WhatsApp** y pueda preguntar por el estado de sus vehículos (por ejemplo, cuántos están en línea), con respuestas que incluyan gráficas, como hace la aplicación de ChatGPT de Wialon.

Notas de diseño:
- El punto 1 choca con un No-objetivo del proyecto (RAG). Hay que decidir si se levanta. Una alternativa sin RAG es poner un conjunto pequeño de preguntas frecuentes curadas en las instrucciones del agente.
- El punto 2 necesita que el agente consulte a Wialon en vivo (solo lectura), porque "en línea" no se puede saber solo con los eventos que Wialon envía. Cada consulta debe seguir pasando por la autorización por unidad.
- Las gráficas requieren enviar imágenes por WhatsApp (subida de medios a Meta) y generar la imagen; puede implicar una dependencia nueva.
- A diferencia de la aplicación de ChatGPT, el cliente nunca entrega credenciales de Wialon: Lockus usa su propio token y filtra por las unidades asignadas a cada cliente.

## Infraestructura y cuentas
- Aplicar Terraform (Scheduler, alertas, presupuesto). Antes, importar la cuenta `lockus-scheduler` creada por `configurar_pubsub.sh` (comando en el encabezado del script) y definir `TF_VAR_billing_account_id` y `TF_VAR_notification_channel_id`.
- Cargar las tarifas oficiales de OpenAI y de WhatsApp MX. Sin ellas, el tope de gasto en dólares no frena nada (actúa el tope por número de ejecuciones).
- Cambiar la contraseña del super_admin (se compartió en una conversación).
- Corregir el nombre visible de WhatsApp, que Meta rechazó ("Lockus"): Administrador de WhatsApp, Números de teléfono, Revisar pautas.
- Apagar la notificación de prueba de Wialon ("prueba lockus") cuando termine la prueba: envía un aviso por cada mensaje de la unidad.
- Recordar que una rotación de la clave del webhook de Wialon tarda hasta 5 minutos en aplicarse.

## Calidad y documentación
- Ampliar `docs/COSTOS.md`, `docs/RUNBOOKS.md` y `docs/SALIDA_A_PRODUCCION.md`, que son breves.
- Traducir al español los valores técnicos que el panel muestra en Consumo y Usuarios (`outbound`, `whatsapp_message`, `admin`, `viewer`).
- Decidir si se versionan las skills (`.claude/skills/`, `.agents/`, `skills-lock.json`).
- La prueba `tests/wialon/test_replay_spike.py` falló una vez en la suite completa por carga de la máquina; pasa en aislado.
