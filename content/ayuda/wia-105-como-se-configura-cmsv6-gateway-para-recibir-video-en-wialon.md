---
titulo: "¿Cómo se configura CMSV6 Gateway para recibir video en Wialon?"
fuente: "https://help.wialon.com/es/wialon-hosting/user-guide/hardware/cmsv6-gateway-unit-configuration-for-receiving-video-data"
audiencia: operador
activo: true
---

En Wialon se crea la unidad con el tipo de dispositivo CMSV6 Gateway y como identificador el número único del dispositivo en CMSV6. Se completan el servidor (IP o dominio del sitio de CMSV6, con el protocolo si la conexión es segura), el puerto si el sitio lo tiene, y la cuenta y contraseña de CMSV6. La zona horaria debe ser la misma en el dispositivo, en CMSV6 y en Wialon.

Para video en directo se crean las cámaras en las propiedades de la unidad y se abre la pestaña Video. Se requiere un servidor proxy del lado de CMSV6 con transmisión por HTTPS; con HTTP solo llegan datos telemáticos. Los archivos multimedia se guardan en CMSV6 y se llevan a Wialon de forma manual o con una notificación.

La opción Prefer Flash Player está obsoleta y no afecta al video. Los valores exactos están en la guía oficial de Wialon y deben verificarse ahí: no los des de memoria.
