---
titulo: "¿Cómo se miden las horas de motor de una unidad?"
fuente: "https://help.wialon.com/es/wialon-hosting/user-guide/monitoring-system/reports/report-templates/report-contents/tables/table-types/engine-hours"
audiencia: ambos
activo: true
---

El informe de horas de motor muestra cuánto tiempo funcionó el motor, cuánto se desplazó y cuánto combustible consumió en esos intervalos. Requiere que la unidad tenga un sensor de ignición o de horas de motor y un contador de horas asignado.

Cada intervalo va del encendido al apagado según el sensor. Para descartar intervalos inválidos se usan el tiempo de espera del sensor y el intervalo máximo entre mensajes de la unidad; si se configuran ambos, se aplica el menor. El tiempo en ralentí solo se puede calcular si el dispositivo envía velocidad.

Si las horas salen mal, revisa el sensor de ignición y que el intervalo máximo no sea demasiado bajo. Si la unidad no tiene ignición, hay que pedir a soporte un sensor virtual.
