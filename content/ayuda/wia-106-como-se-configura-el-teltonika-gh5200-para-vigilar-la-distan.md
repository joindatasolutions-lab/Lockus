---
titulo: "¿Cómo se configura el Teltonika GH5200 para vigilar la distancia social?"
fuente: "https://help.wialon.com/es/wialon-hosting/user-guide/hardware/teltonika-gh5200-sonfiguration-for-monitoring-social-distancing"
audiencia: operador
activo: true
---

La guía oficial describe un uso especial del GH5200: detectar cercanía entre personas con Bluetooth. En el dispositivo se activa la detección de proximidad y se configuran los parámetros de Bluetooth. Los valores concretos aparecen en la guía solo como imágenes.

En Wialon se crea una unidad por persona (tipo Persona, dispositivo Teltonika GH5200), un sensor de tipo pasajeros con el parámetro que indica la guía, y un campo personalizado con la dirección MAC. Después se crea un grupo de unidades, un pasajero por unidad, una lista de asignación automática, una notificación de actividad de pasajero que registre un evento como infracción, y un informe de grupo con la tabla de infracciones.

La guía no indica el servidor, el protocolo, el puerto, el APN ni la distancia que se controla. No los inventes: pídelos a soporte o a la guía oficial.
