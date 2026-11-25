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

### 2. Base de conocimiento de ayuda (paso 19)
En construcción. Búsqueda de texto de PostgreSQL, sin RAG ni embeddings, con la herramienta `buscar_ayuda` para el agente y una pantalla "Ayuda" en el panel. Cada artículo tiene una audiencia (`contacto`, `operador` o `ambos`).

Pendiente de contenido: el contenido real (preguntas frecuentes, funcionalidades, configuración de Wialon) lo entrega el equipo. No se copia documentación de Gurtam sin su permiso: conviene escribirle a Gurtam para preguntar si hay un paquete oficial o autorización de uso. Los manuales públicos de `help.wialon.com` pueden estar desactualizados respecto de Wialon Hosting.

- Catálogo de hardware: aplicar la migración `ece2a802c5d3`, ejecutar `lockus seed-hardware` y revisar las cuatro filas pendientes de `content/hardware/catalogo.csv`; `buscar_hardware` queda conectado tras esos pasos.

### 3. Autenticación del cliente por WhatsApp y consulta del estado de su flota
Pedido del equipo: que el cliente se autentique por WhatsApp y pueda preguntar por el estado de sus vehículos (por ejemplo, cuántos están en línea), con respuestas que incluyan gráficas, como hace la aplicación de ChatGPT de Wialon.

Paso 20: el backend resuelve la identidad por sesión de usuario y contraseña, desde cualquier número. Al desplegar, cada contacto existente necesita una credencial generada por un administrador antes de conversar con el agente. Las alertas conservan el teléfono registrado; `test_numbers` se aplica al destino efectivo, incluidos los mensajes de acceso. Los mensajes Meta se cifran temporalmente para reintentos y se redactan al procesarlos; Scheduler ejecuta `purge-whatsapp-access` cada cinco minutos para eliminar estados sin actividad durante 24 h. Verificación con PostgreSQL y despliegue pendientes; `seed-dev` prepara credencial cifrada y sesión ficticias. Qué falta:
- Estado en vivo de la flota: herramientas de solo lectura sobre la API de Wialon (resumen de unidades en línea, en movimiento, detenidas y sin señal, y estado en vivo de una unidad). Cada consulta debe seguir pasando por la autorización por unidad, con caché corta y tope de uso. Hoy el agente solo conoce los eventos que Wialon envía, y con eso no puede saber cuántas unidades están en línea.
- Gráficas: generar la imagen y enviarla por WhatsApp (subida de medios a Meta). Puede implicar una dependencia nueva. Se propone empezar con texto bien formado y dejar las gráficas para una segunda fase.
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
