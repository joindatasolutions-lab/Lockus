# Indice de la ayuda de Wialon Hosting: que hay y hasta donde llegar

Fecha: 2026-11-24. Anexo del blueprint (no es un paso). Sirve para decidir que temas de la ayuda de Wialon se convierten en articulos propios en `content/ayuda/` y cuales no.

## Como se levanto este indice

- Se leyeron SOLO 3 paginas de navegacion de `help.wialon.com/es/wialon-hosting/user-guide` (indice general, `monitoring-system` y `management-system`), una a la vez, mas los dos `robots.txt`. No se abrio ningun articulo.
- `help.wialon.com/robots.txt`: permite todo salvo `/api/`; espera de 1 s entre peticiones. `wialon.com/robots.txt`: bloquea URL con `?` o `&`, busquedas y `*/docs/prices*`.
- El indice general salio cortado (unas 73 entradas de unas 165+). Lo que viene de un resumen y no del texto literal va marcado **[sin verificar]**: no se adivinaron URLs.
- La pagina muestra "Copyright © 2002-2026" y no se vio un aviso de terminos de uso. Poder leerla no da derecho a copiarla.

## Reglas para alimentar al agente

1. **Articulos propios, no copia.** Cada articulo se redacta con palabras de Lockus, en lenguaje de cliente, y cita la URL en `fuente`. Prohibido pegar texto de la pagina.
2. **Nada de `/api/` en `help.wialon.com`.** Robots lo prohibe. La documentacion de la API (tokens, formato de datos) no se lee ni se rastrea; solo se pueden citar los articulos que ya existen.
3. **Lectura manual y de bajo ritmo.** Una pagina a la vez, con al menos 1 s de pausa, un solo acceso por pagina, sin rastreo masivo ni programado. Si hay duda de uso, pedir permiso por escrito a Wialon/Gurtam.
4. **Todo entra como borrador** (`activo: false`) hasta que una persona lo revise y lo marque `activo: true`.
5. **Audiencia** en cada articulo: `contacto` (cliente por WhatsApp), `operador` (panel) o `ambos`. Lo de administracion de cuentas y facturacion de Wialon es `operador` o se excluye.
6. **No inventar datos de equipos**: ni IP, puertos, APN, comandos ni sensores por modelo.

## Lo que ya esta cubierto

60 archivos en `content/ayuda/` (58 articulos). Fuentes que citan hoy: `monitoring` (18), `quick-start` (12), `notifications` (10), `tracks/managing-tracks` (6), `geofences` (5), `monitoring/unit-on-the-map` (3), `quick-start/units` (1) y tres que apuntan a `api/user-guide/data-format/tokens`.
Todos nacen de las 67 FAQ del paquete V2 (el archivo es identico a `docs/base_conocimiento/faq_wialon.csv`). Es decir: **el zip V2 no agrega cobertura nueva**, salvo 4 resumenes.

## Checklist de temas

Prioridad: **P1** = pregunta frecuente del cliente final; **P2** = util, menos frecuente o mas tecnica; **P3** = solo operadores o muy especifica; **NO** = no se incorpora.
Estado: `OK` cubierto, `parcial`, `falta`.

### A. Uso diario (P1, audiencia contacto/ambos)
- [ ] Inicio rapido: primeros pasos, interfaz, parametros de usuario (`quick-start/*`) — parcial
- [x] Seguimiento: opciones, lista de trabajo e informacion adicional (wia-070, 071, 072); unidad en el mapa ya existia
- [x] Miniventanas y Localizador (`monitoring/minimaps`, `monitoring/locator`) — borradores wia-068 y wia-069
- [ ] Recorridos: ver, parametros, gestion (`tracks/*`) — parcial
- [ ] Mensajes de datos, SMS, eventos registrados (`messages/*`) — falta
- [~] Geocercas: crear y propiedades hechas (wia-076, wia-077); faltan grupos y uso
- [ ] Notificaciones: crear, condiciones, acciones, texto, limitaciones (`notifications/*`, **[sin verificar]** las URLs exactas) — parcial
- [~] Informes: crear y ejecutar hechos (wia-078, wia-079); faltan imprimir y exportar
- [~] Interfaz: calendario y filtros/mascaras hechos (wia-073, wia-074); faltan teclas rapidas, barras y mapa (`interface/*`)
- [~] Parametros de usuario: seguridad hecha (wia-075); faltan cuenta, notificaciones, mapas (`user-settings/*`)
- [ ] Dashboard (`monitoring-system/dashboard`) — falta

### B. Informes y datos (P2)
- [ ] Tipos de tablas relevantes para el cliente: Viajes, Paradas, Estacionamientos, Excesos de velocidad, Geocercas, Eventos, Problemas de conexion, Horas de motor, Resumen (`.../tables/table-types/<slug>`; hay 46 tipos) — falta
- [ ] Combustible en informes: llenados, descargas, consumo, preparacion de datos (`data-in-reports/fuel/*`) — parcial (solo las FAQ)
- [ ] Plantillas de informes, graficas, estadisticas (`report-templates/*`) — falta
- [ ] Informes avanzados por grupos, conductores, remolques, geocercas (`advanced-reports/*`) — falta (P3)

### C. Flotas y operacion (P2)
- [ ] Rutas, horarios, rutinas (`routes/*`) — falta
- [ ] Conductores y tiempos de conduccion/descanso (`drivers/*`) — falta
- [ ] Remolques y pasajeros (`trailers/*`, `passengers/*`) — falta (P3)
- [ ] Asuntos/tareas (`tasks/*`) — falta (P3)
- [ ] Video (transmision en vivo, archivo, grabacion) — falta (P3) **[sin verificar]**
- [ ] Comandos (`monitoring/commands`): solo explicar que existen; el agente NUNCA ejecuta ni guia comandos criticos — falta (P2, con aviso de seguridad)

### D. Dispositivos GPS (P2, con cuidado)
- [ ] Conexion de dispositivos, concepto general (`hardware/connecting-hardware`) — falta
- [ ] Guias por modelo en la ayuda: JC400, CMSV6 Gateway, Teltonika GH5200 (`hardware/*`) — falta. Solo lo que diga la guia, sin extrapolar a otros modelos.
- [ ] Catalogo de hardware (`wialon.com/es/gps-hardware`): sus reglas bloquean URL con parametros, asi que el listado completo puede no ser accesible. Se arma a mano o con exportacion autorizada, no con rastreo.
- [ ] Teltonika FMB920: 1 registro verificado en el zip V2 (`official_listing`, 2026-11-23). Es lo unico hoy.

### E. Administracion (P3, audiencia operador)
- [ ] Derechos de acceso (recursos, usuarios, unidades, grupos, rutas, preajustes) (`management-system/access-rights/*`) — falta
- [ ] Usuarios: crear, propiedades, sesiones (`users/*`) — falta
- [ ] Cuentas y recursos, servicios, restricciones (`accounts-and-resources/*`) — falta
- [ ] Planes de facturacion (`billing-plans/*`) — NO para el cliente final (informacion comercial de Wialon, no de Lockus)
- [ ] Requisitos y limitaciones del sistema (`requirements-and-limitations/*`) — falta (P2)
- [ ] Agente de IA de Wialon (`management-system/ai-agent`) — NO por ahora: puede confundirse con nuestro agente
- [ ] Wialon en moviles, Aplicaciones, Integraciones, SDK (`management-system/...`) — NO / **[sin verificar]**

### F. No se incorpora
- [ ] Todo `help.wialon.com/*/api/*` (robots lo prohibe)
- [ ] Precios y planes (`*/docs/prices*` esta bloqueado en `wialon.com`)
- [ ] Articulos de blog y casos de estudio de `wialon.com`
- [ ] Informacion de otro cliente o de cuentas reales (no es documentacion)

## Hasta donde se puede llegar

| Nivel | Alcance | Riesgo |
|---|---|---|
| 1. Hoy | 58 articulos + 4 resumenes del zip V2 | Bajo |
| 2. Recomendado | Tema A y B-P2 completos: unos 40 a 60 articulos propios mas, a mano, de 1 pagina cada uno | Bajo; es redaccion propia con cita |
| 3. Con catalogo | Nivel 2 + catalogo de hardware con 3 estados (compatible verificado / incompatible con evidencia / no verificado) | Medio; depende de la lista de GPS que vendan |
| 4. Rastreo automatico | Recolector programado de la ayuda completa | **Alto; no recomendado** sin permiso por escrito de Wialon/Gurtam |

## Avance

Lote 1 (2026-11-24): 12 paginas leidas, 12 borradores nuevos `wia-068` a `wia-079` en `content/ayuda/` con `activo: false`. `lockus seed-ayuda --dry-run` valida 70 articulos. No se importaron a la BD. Los datos salieron de resumenes generados al leer las paginas, no del texto literal: una persona debe revisarlos contra la ayuda oficial antes de activarlos.

Lote 2 (2026-11-24): 12 paginas leidas, 12 borradores nuevos `wia-080` a `wia-091` (notificaciones, recorridos, tablas de Viajes, Paradas, Estacionamientos, Excesos, Eventos, Problemas de conexion, Horas de motor, uso de geocercas, mensajes de datos). Dry-run: 82 articulos validos. Mismas reservas: revisar contra la ayuda oficial antes de activar. Las URL hijas de Notificaciones siguen sin verificar.

Lote 3 (2026-11-24): 12 paginas leidas, 12 borradores `wia-092` a `wia-103`: rutas (crear, horarios, rutinas, seguimiento), conductores (crear, asignar, tiempos de conduccion y descanso), remolques, pasos genericos para conectar un GPS (sin datos de ningun modelo), limites de la plataforma, requisitos de navegador y por que difieren las cifras entre informe, recorrido y tiempo real. Dry-run: 94 articulos validos. Mismas reservas de revision. No se leyeron guias por modelo (JC400, GH5200, CMSV6), video, pasajeros ni tareas.

Lote 4 (2026-11-24): 12 paginas leidas y 12 borradores `wia-104` a `wia-115`: guias de modelo (JC400, CMSV6 Gateway, GH5200), pasajeros, asuntos, derechos de acceso a unidades, conceder derechos, crear usuarios, sesiones/tokens, grupos de usuarios, cuentas y recursos, unidades en el sistema de gestion. Dry-run: 106 articulos validos. Los articulos de hardware NO copian comandos, IP, puertos ni APN: remiten a la guia oficial. Tambien se creo `content/hardware/catalogo.csv` (4 filas, no conectado a nada).

### Ramas del indice que faltaban (URL tomadas del menu, no visitadas)
Base `https://help.wialon.com/es/wialon-hosting/user-guide/management-system/`
- `units/unit-deactivation`, `units/transferring-units-from-one-account-to-another`
- `video/` con `purchasing-traffic-packages`, `video-traffic-report`, `custom-video-storages`, `guidelines-for-configuring-s3-compatible-storage`, `statistics`
- `retranslators/creating-retranslators`
- `map-management/` con `how-to-add-google-maps-to-the-monitoring-system`, `how-to-add-custom-mapbox-maps-to-the-monitoring-system`, `how-to-add-address-information-to-openstreetmap`, `how-to-add-speed-limits-to-openstreetmap`, `how-to-add-address-information-and-speed-limits-to-here`
- `import-and-export/` con `import-from-wlp`, `import-from-kml-and-kmz`, `import-from-csv-xlsx`, `export-to-wlp`, `export-to-kml-and-kmz`, `export-to-csv`
- `measurement-system-and-conversion`, `service-hierarchy`, `activating-modules`, `apps`, `configuring-gis-subsystem`, `user-groups/user-group-properties`
Decision: estas ramas son de administracion del servicio de Wialon (mapas de terceros, almacenamiento de video, modulos, GIS). No se redactan articulos: no son preguntas de un cliente final. Se redactan solo si el usuario lo pide.

Leyenda extra: `[x]` hecho, `[~]` parcial.

## Pendientes de este indice

- Volver a leer el indice general para completar las ramas que salieron cortadas (Grupos de usuarios, Unidades, Grupos de unidades, Video, Repetidores, Mapas, Importacion/exportacion, Medidas, Jerarquia, Apps, GIS) y confirmar las URLs marcadas **[sin verificar]**.
- Decidir si se pide autorizacion a Wialon/Gurtam.
- Decidir los temas y el orden: se sugiere A, luego B-P2, luego D.
