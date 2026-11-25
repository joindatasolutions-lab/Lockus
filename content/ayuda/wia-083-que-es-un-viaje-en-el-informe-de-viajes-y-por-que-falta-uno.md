---
titulo: "¿Qué es un viaje en el informe de Viajes y por qué falta uno?"
fuente: "https://help.wialon.com/es/wialon-hosting/user-guide/monitoring-system/reports/report-templates/report-contents/tables/table-types/trips"
audiencia: ambos
activo: true
---

Un viaje es un intervalo de movimiento de la unidad; lo que separa un viaje del siguiente es un estacionamiento. Los criterios de movimiento y de estacionamiento se configuran en la detección de viajes de cada unidad, así que son individuales por unidad.

Si viste un viaje en los mensajes pero no sale en el informe, las causas habituales son: la detección de viajes está mal configurada, un filtro de intervalo lo excluyó, o el rastreador envía mensajes muy espaciados (conviene que reporte cada pocos minutos).

Si el kilometraje sale mal, suele deberse a saltos de coordenadas: revisa el filtrado de ubicación, la distancia máxima entre mensajes, el número mínimo de satélites y el contador de kilometraje.
