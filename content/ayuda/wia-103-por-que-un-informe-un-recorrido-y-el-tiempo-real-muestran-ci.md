---
titulo: "¿Por qué un informe, un recorrido y el tiempo real muestran cifras distintas?"
fuente: "https://help.wialon.com/es/wialon-hosting/user-guide/monitoring-system/data-processing-in-wialon"
audiencia: ambos
activo: true
---

Wialon procesa los datos de dos maneras: en tiempo real (para el seguimiento, el dashboard y algunas notificaciones) y bajo demanda (al ejecutar un informe o construir un recorrido, a partir de los mensajes guardados). Por eso las cifras pueden diferir.

Causas frecuentes: mensajes de caja negra con más de 8 días, cambios en las propiedades de la unidad hechos hace menos de 5 minutos, mensajes antiguos importados, y distintos métodos de movimiento o de kilometraje. Si el kilometraje se detecta por un sensor de odómetro, sigue ese sensor y no el GPS.

Tras cambiar propiedades, espera unos 5 minutos para que el tiempo real se actualice. Los cambios en sensores recalculan los últimos 14 días.
