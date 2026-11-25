---
titulo: "¿Cómo se calcula el tiempo de estacionamiento de una unidad?"
fuente: "https://help.wialon.com/es/wialon-hosting/user-guide/monitoring-system/reports/report-templates/report-contents/tables/table-types/parkings"
audiencia: ambos
activo: true
---

El informe de estacionamientos muestra los periodos en que la unidad estuvo detenida: inicio, fin, duración, ubicación, conductor y remolque. Cuenta como estacionamiento cuando la velocidad se mantiene baja durante al menos la duración mínima configurada; si no llega, es una parada.

El estacionamiento termina cuando se detecta un viaje. Para calcular la duración la unidad debe enviar al menos dos mensajes con velocidad baja; si no hay ubicación durante el estacionamiento, se usa la del inicio del siguiente viaje.

Si en el mapa ves una nube de puntos pequeños (estrellitas), es la imprecisión normal del GPS con el vehículo detenido; se limpia usando el detector de viajes.
