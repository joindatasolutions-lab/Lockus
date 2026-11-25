---
titulo: "¿Cómo se configura el rastreador JC400 para Wialon?"
fuente: "https://help.wialon.com/es/wialon-hosting/user-guide/hardware/jc400-configuration-and-use-in-wialon"
audiencia: operador
activo: true
---

Según la guía oficial de Wialon para el JC400: primero se actualiza el firmware del equipo. Después se configura por SMS el servidor (usando la dirección que aparece en las propiedades de la unidad en Wialon) y el APN de la SIM, y se envía antes un comando previo que indica la guía. La guía afirma que no se requieren más ajustes.

El modelo JC400D permite recibir videos de eventos: hay que activar la recepción automática de archivos en la pestaña Video de la unidad y enviar el comando de carga con la dirección que muestra Wialon.

Limitaciones documentadas: la transmisión en directo de dos cámaras a la vez requiere firmware 4.3.2 o superior; la reproducción y descarga funcionan con una cámara a la vez; los videos históricos se guardan en archivos de 1 minuto y el equipo devuelve el archivo completo aunque se pidan menos segundos.

Los valores exactos están en la guía oficial de Wialon y deben verificarse ahí: no los des de memoria. El APN depende del operador de la SIM.
