---
titulo: "¿Cómo funcionan los horarios de una ruta?"
fuente: "https://help.wialon.com/es/wialon-hosting/user-guide/monitoring-system/routes/schedules"
audiencia: operador
activo: true
---

Un horario fija la hora prevista de llegada (y opcionalmente de salida) en cada punto de la ruta. Una ruta puede tener varios horarios, por ejemplo para distintos días.

Hay tres tipos: relativo al día (las horas cuentan desde medianoche y sirve para cualquier día), relativo a la activación (cuentan desde que arranca la rutina) y absoluto (para una fecha concreta, solo con rutinas manuales). El orden de los puntos puede ser estricto, con saltos permitidos o libre.

La desviación es el margen alrededor de la hora prevista antes de considerar la llegada temprana o tardía. La caducidad es el tiempo tras el cual una rutina sin terminar se cancela; por defecto, 24 horas. Las horas después de medianoche se escriben sumando 24 (25:45 equivale a la 1:45 del día siguiente).

La creación automática de rutinas solo existe para el tipo relativo al día y requiere elegir unidades. Si hay varias unidades asignadas, cuenta la que primero sale de la geocerca de inicio.
