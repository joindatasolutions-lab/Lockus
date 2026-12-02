# Notificaciones de Wialon hacia WhatsApp

Estado al 2026-11-25. Documento vivo: se marca cada casilla cuando el elemento queda construido y verificado de punta a punta.

Fuente de los tipos: ayuda oficial de Wialon Hosting, "tipos de condiciones y reglas de combinación" y "configurar acciones de notificación" (leídas el 2026-11-25; páginas truncadas, descripciones inferidas del nombre).

## 1. Qué significa "construida"

Una notificación está construida cuando existen y funcionan las cuatro piezas, y se probó con un evento real:

1. **Plantilla** aprobada por Meta y registrada en Lockus.
2. **Regla** activa en Lockus con `tipo_evento`, unidades, plantilla y destinatarios con `opt_in`.
3. **Notificación en Wialon** con la acción "Enviar una solicitud" hacia el webhook de la integración.
4. **Prueba** de punta a punta: evento en Wialon, mensaje entregado por WhatsApp.

## 2. Infraestructura (ya construida)

- [x] Webhook `POST /webhooks/wialon/{id}` con validación de clave.
- [x] Ingesta y normalización (`rules/ingest.py`), campos configurables con `field_mapping`.
- [x] Motor de reglas: consentimiento, caducidad, deduplicación.
- [x] Cola de salida, worker de mensajería, proveedor Meta, estados por webhook.
- [x] Integración Wialon LOCKUS activa con clave de webhook (sin eventos recibidos hasta hoy).
- [x] Contacto de prueba con `opt_in` vigente.
- [x] Plantillas del lote 1 creadas en Meta el 2026-11-25 (4, estado PENDING de aprobación).
- [ ] Plantillas aprobadas por Meta y dadas de alta en Lockus (hoy 0 en Lockus).
- [ ] Reglas creadas (hoy 0).
- [ ] Notificaciones creadas en Wialon.

## 3. Listado de todas las notificaciones

Columnas: P = plantilla, R = regla, W = notificación en Wialon, T = prueba de punta a punta.
`event_type` es el texto fijo que se escribe en la notificación de Wialon; Lockus lo compara exacto.

### Lote 1 (piloto)

| Estado | Tipo en Wialon | event_type | Plantilla Meta | P | R | W | T |
|---|---|---|---|---|---|---|---|
| Piloto | Rango de velocidad personalizado | `exceso_velocidad` | `alerta_exceso_velocidad` | [x] | [x] | [x] (notificación "prueba lockus", unidades A18-11 y ARS04) | [~] evento real de Wialon recibido y leído (16:56 UTC); WhatsApp entregado a los 2 números con evento POST simulado (17:01 UTC). Falta ver el WhatsApp desde un disparo real de Wialon. |
| Piloto | Entrada a geocerca | `entrada_geocerca` | `aviso_entrada_geocerca` | [ ] | [ ] | [ ] | [ ] |
| Piloto | Salida de geocerca | `salida_geocerca` | `aviso_salida_geocerca` | [ ] | [ ] | [ ] | [ ] |
| Piloto | Alarma | `alarma_unidad` | `alerta_alarma_unidad` | [ ] | [ ] | [ ] | [ ] |

### Pendientes de decidir (sin construir)

Ubicación
- [ ] Dirección (en o cerca de una dirección) · `direccion_cercana`
- [ ] Proximidad de unidad · `proximidad_unidad`

Sensores y parámetros
- [ ] Entrada digital (sirve para ignición o botón de pánico) · `entrada_digital`
- [ ] Estado de parámetro · `estado_parametro`
- [ ] Rango de sensor · `rango_sensor`
- [ ] Valor de sensor · `valor_sensor`

Velocidad y conducción
- [ ] Límite de velocidad de la vía · `limite_via`
- [ ] Inactividad (unidad parada) · `inactividad`
- [ ] Conducción eficiente · `conduccion_eficiente`

Combustible y energía
- [ ] Llenado de combustible · `llenado_combustible`
- [ ] Descarga de combustible · `descarga_combustible`
- [ ] Carga de batería · `carga_bateria`

Conexión y datos
- [ ] Estado de conexión · `estado_conexion`
- [ ] Estado del dispositivo · `estado_dispositivo`
- [ ] Límite de mensajes · `limite_mensajes`
- [ ] SMS · `sms_unidad`

RFID
- [ ] Asignación de conductor · `asignacion_conductor`
- [ ] Asignación de pasajero · `asignacion_pasajero`
- [ ] Asignación de remolque · `asignacion_remolque`
- [ ] Sin conductor asignado · `sin_conductor`
- [ ] Pasajero no desasignado · `pasajero_no_desasignado`

Otros
- [ ] Actividad de ruta · `actividad_ruta`
- [ ] Mantenimiento · `mantenimiento`

Los nombres `event_type` de esta sección son propuestas; se fijan al decidir cada tipo.

## 4. Plantillas del lote 1 (texto para registrar en Meta)

Categoría: **utility**. Idioma: español (`es`). Los parámetros se llenan en el orden indicado desde las fuentes que ya soporta el motor (`rules/render.py`). Ninguna variable va al inicio ni al final del texto, como exige Meta.

### alerta_exceso_velocidad
- Cuerpo: `Alerta de velocidad: la unidad {{1}} circulaba a {{2}} km/h el {{3}}. Si necesitas apoyo, responde a este mensaje.`
- Fuentes de parámetros: `unit.name`, `event.speed_kmh`, `event.occurred_at`
- `nombres_parametros`: unidad, velocidad, fecha

### aviso_entrada_geocerca
- Cuerpo: `Aviso de geocerca: la unidad {{1}} entró a una zona vigilada el {{2}}. Responde a este mensaje si necesitas más información.`
- Fuentes: `unit.name`, `event.occurred_at`
- `nombres_parametros`: unidad, fecha

### aviso_salida_geocerca
- Cuerpo: `Aviso de geocerca: la unidad {{1}} salió de una zona vigilada el {{2}}. Responde a este mensaje si necesitas más información.`
- Fuentes: `unit.name`, `event.occurred_at`
- `nombres_parametros`: unidad, fecha

### alerta_alarma_unidad
- Cuerpo: `Alarma registrada en la unidad {{1}} el {{2}}. Te recomendamos contactar al conductor o a nuestro equipo de monitoreo.`
- Fuentes: `unit.name`, `event.occurred_at`
- `nombres_parametros`: unidad, fecha

Cada plantilla se registra en Lockus con `estado` pendiente y pasa a aprobada solo cuando Meta la aprueba.

### Plantillas v2 con geocerca (D16, piloto Trasline)

Lockus ya acepta la fuente `event.geofence` (2026-12-02). Si Wialon no manda la geocerca, el parametro sale como `sin nombre`, porque Meta rechaza parametros vacios.

#### aviso_entrada_geocerca_v2
- Cuerpo: `Aviso de geocerca: la unidad {{1}} llegó a la zona {{2}} el {{3}}. Responde a este mensaje si necesitas más información.`
- Fuentes: `unit.name`, `event.geofence`, `event.occurred_at`
- `nombres_parametros`: unidad, geocerca, fecha

#### aviso_salida_geocerca_v2
- Cuerpo: `Aviso de geocerca: la unidad {{1}} salió de la zona {{2}} el {{3}}. Responde a este mensaje si necesitas más información.`
- Fuentes: `unit.name`, `event.geofence`, `event.occurred_at`
- `nombres_parametros`: unidad, geocerca, fecha

## 5. Texto para la notificación de Wialon (acción "Enviar una solicitud")

La URL de destino es el webhook de la integración y su clave; se pegan en Wialon directamente, nunca en el chat ni en este archivo. Texto de la notificación, con los nombres de campo que Lockus lee por defecto (sin `field_mapping`):

La integración ya tiene un mapeo de campos propio (`mapeo_campos`): `tipo`, `unidad`, `hora`, `velocidad`, `ubicacion`; la hora se lee con el formato `%d.%m.%Y %H:%M:%S` en zona `America/Mexico_City`. Por eso el texto de la notificación en Wialon usa esos nombres (corrige la primera versión de este documento, que usaba los nombres por defecto). La unidad se identifica por su nombre exacto (`unidad`), no por id.

```
tipo=exceso_velocidad&unidad=%UNIT%&hora=%MSG_TIME%&velocidad=%SPEED%&ubicacion=%LOCATION%
```

Para las notificaciones de geocerca se agrega la zona (macro `%ZONE%`) y la integración necesita en `mapeo_campos` la entrada `"geofence": "geocerca"`:

```
tipo=entrada_geocerca&unidad=%UNIT%&hora=%MSG_TIME%&velocidad=%SPEED%&ubicacion=%LOCATION%&geocerca=%ZONE%
```

Solo cambia el valor de `tipo` en cada notificación. Método GET o POST: probar cuál acepta Wialon con la URL y verificar con un evento real.

## 6. Registro de decisiones

| # | Fecha | Decisión | Motivo |
|---|---|---|---|
| D1 | 2026-11-25 | Una notificación de Wialon, una regla y una plantilla por cada tipo de evento. | Lockus compara `tipo_evento` exacto; cada tipo lleva texto y parámetros propios. |
| D2 | 2026-11-25 | `event_type` es texto fijo escrito en cada notificación de Wialon, con nombres propios en snake_case. | Wialon no envía un nombre de tipo utilizable; así el nombre es estable. |
| D3 | 2026-11-25 | El envío lo hace Lockus. No se usa la acción nativa de WhatsApp (Twilio) de Wialon. | Lockus aplica consentimiento, presupuesto, modo prueba, auditoría y consumo por cliente. |
| D4 | 2026-11-25 | Piloto con 4 tipos: velocidad, entrada y salida de geocerca, alarma. | Son los más comunes en flotas y limitan el costo. El resto queda en lista. |
| D5 | 2026-11-25 | Pánico e ignición no son tipos propios en Wialon. Se tratan como alarma, entrada digital o estado de parámetro. | La ayuda oficial no los lista como condición independiente. |
| D6 | 2026-11-25 | Las plantillas v1 no incluyen la dirección ni el nombre de la geocerca. | Meta rechaza parámetros vacíos y la dirección puede llegar vacía; el nombre de la geocerca no es una fuente soportada hoy. Se añadirán con valor por defecto en una versión 2. |
| D7 | 2026-11-25 | Las alertas no se activan para las 830 unidades; empiezan con unidades de prueba. | Cada alerta es un mensaje con costo y requiere consentimiento del destinatario. |
| D8 | 2026-11-25 | Los datos del webhook (URL y clave) se pegan en Wialon sin pasar por chat ni por archivos del repositorio. | Regla de secretos del proyecto. |

| D9 | 2026-11-25 | Las plantillas se crean en Meta con `scripts/crear_plantillas_meta.sh`, ejecutado por una persona. Por defecto solo muestra los textos; `--enviar` crea y `--estado` consulta. Yo (Claude) no uso el token de Meta. | Enviar plantillas a Meta es una acción externa y difícil de deshacer; los secretos de Meta los maneja una persona. |
| D10 | 2026-11-25 | Las plantillas del lote 1 se crearon en la cuenta WABA de Join Data Solutions (`2195464388064692`), que contiene el número Lockus +57 300 1281238 (verificado por API: el ID del número coincide con el configurado en Lockus). Estado en Meta: PENDING. La cuenta "petalops" (`4580947792226054`) es la del número de prueba y no se usa. | El token no tenía problema de permisos; el primer intento falló por usar la cuenta equivocada. |
| D11 | 2026-11-25 | Prueba piloto con evento simulado al webhook real (`exceso_velocidad`, unidad `000_GS8`, 95 km/h). Se dieron de alta 4 plantillas aprobadas (idioma `es`, igual que en Meta), un segundo contacto de prueba con `opt_in` (origen admin_import, evidencia: número aportado por el responsable del proyecto), 2 números de prueba y la regla "Piloto: exceso de velocidad". | Probar toda la cadena antes de configurar Wialon. |
| D12 | 2026-11-25 | Una unidad debe estar asignada a un cliente (`asignaciones_unidades`) para que el motor genere mensajes; estar en la regla (`ids_unidades`) no basta. Se asignó A18-11 al "Cliente de prueba". | El primer evento real de A18-11 llegó y se procesó, pero el motor lo descartó por no tener cliente. |
| D13 | 2026-11-25 | La hora de Wialon (`%MSG_TIME%`, formato `dd.mm.aaaa hh:mm:ss`, UTC-6) se lee bien con el mapeo existente. Rango de velocidad de Wialon = valores permitidos: dispara fuera del rango; para alertar por exceso se usa 0 hasta el límite. | Confirmado con el evento real de las 16:56 UTC y el reloj de Wialon (-06). |

## 6.1 Piloto con el cliente Trasline (2026-12-01)

Trasline es el primer cliente real: es a quien más le urge recibir por WhatsApp las notificaciones de Wialon. Ya existe como cliente en Lockus, el responsable conoce los tipos de alerta que quiere y las plantillas de Meta ya están aprobadas. Esto es operación (datos y configuración), no código nuevo: usa la cadena ya construida (D1 a D13).

| # | Fecha | Decisión | Motivo |
|---|---|---|---|
| D14 | 2026-12-01 | Trasline es el primer cliente real de las notificaciones de Wialon. Se prueba con pocas unidades antes de abrir todas. | Es la urgencia del cliente; D7 sigue vigente (cada alerta cuesta y exige consentimiento). |

| D15 | 2026-12-01 | Trasline usa 4 notificaciones de Wialon, todas de geocerca: LLEGADA LIBERTY, LLEGADA PPG, SALIDA LIBERTY y SALIDA PPG (captura del usuario). Corresponden a los tipos `entrada_geocerca` y `salida_geocerca` del lote 1. | Es lo que Trasline necesita para el piloto. |

| D16 | 2026-12-01 | Para Trasline las plantillas de geocerca pasan a v2 e incluyen la geocerca (el usuario pidió identificarla por su nombre o número). Se mantienen los tipos `entrada_geocerca` y `salida_geocerca`; la geocerca viaja como un campo más del evento. | Las v1 no la incluyen (D6), y «llegada a Liberty» y «llegada a PPG» dirían lo mismo. |

Consecuencias de D16. Construido el 2026-12-02 (código desplegado en producción el mismo día): `mapeo_campos` acepta `geofence`, el evento guarda la geocerca en `eventos_gps.geocerca` (migración `64d37c9a5f12`) y las plantillas aceptan la fuente `event.geofence`, con `sin nombre` si llega vacía. Falta: agregar `"geofence": "geocerca"` al mapeo de la integración LOCKUS, poner `geocerca=%ZONE%` en las notificaciones de Wialon (sección 5) y registrar las plantillas v2 (sección 4) en Meta para su aprobación.

Destinatarios de Trasline: 4 números de México aportados por el responsable (no se guardan en este archivo). El cuarto trae solo 9 dígitos y un número mexicano lleva 10, así que hay que confirmarlo antes de darlo de alta. Cada uno necesita `opt_in` con evidencia.

Lista de trabajo, en orden. Cada casilla se marca solo con evidencia.

- [x] **Alcance:** 4 notificaciones de geocerca (D15): llegada y salida de Liberty y de PPG.
- [ ] **Plantillas:** dar de alta en Lockus las plantillas aprobadas de esos tipos (hoy había 1 usada en la prueba; verificar con `bash scripts/crear_plantillas_meta.sh --estado`, que ejecuta una persona).
- [ ] **Unidades:** elegir 2 o 3 unidades de Trasline para empezar y asignarlas al cliente en `asignaciones_unidades` (D12: sin cliente el motor las descarta).
- [ ] **Destinatarios:** contactos de Trasline con número y `opt_in` vigente (consentimiento con evidencia). Sin `opt_in` no se encola nada.
- [ ] **Modo prueba:** mientras esté activo, solo reciben los números de `test_numbers`. Decidir con el responsable cuándo se apaga para que lleguen a los números reales de Trasline.
- [ ] **Reglas:** una regla por tipo para Trasline con sus unidades, plantilla y destinatarios (D1).
- [ ] **Wialon:** crear en Wialon una notificación por tipo con la acción «Enviar una solicitud» hacia el webhook y el texto de la sección 5. La URL y la clave se pegan directamente en Wialon, sin chat ni archivos (D8).
- [ ] **Prueba de punta a punta:** disparar un evento real de una unidad de Trasline y ver el WhatsApp entregado a un contacto real (cierra el pendiente de la sección 3).
- [ ] **Ampliar:** con la prueba aprobada, sumar el resto de unidades de Trasline por tandas.

Pendiente de decidir antes de ampliar: la zona horaria de Trasline (riesgo de la sección 7) y el tope de presupuesto del cliente.

## 7. Riesgos abiertos

- **Zona horaria.** `rules/render.py` formatea la hora fija en `America/Mexico_City`. El número de WhatsApp de la empresa es colombiano (+57, UTC-5) y México es UTC-6 sin horario de verano: la hora mostrada podría ir una hora atrasada para clientes en Colombia. Hay que decidir si la zona sale de la organización o del cliente.
- **Formato de `%MSG_TIME%`.** No está confirmado qué formato envía Wialon. Lockus acepta epoch, ISO o un formato configurable (`_time_format`); se confirma con el primer evento real.
- **Método de la solicitud (GET o POST).** La ayuda oficial no detalla la estructura; se confirma en la interfaz de Wialon.
- **Sin evento recibido.** La integración está activa pero no ha recibido ningún evento: aún no se ha probado el camino real desde Wialon.
- **Aprobación de Meta.** La aprobación de plantillas puede tardar y puede ser rechazada; no controlamos ese plazo.

## 8. Siguiente paso

1. Registrar las 4 plantillas en el administrador de WhatsApp de Meta con los textos de la sección 4.
2. Decidir el riesgo de zona horaria (sección 7).
3. Con la aprobación de Meta: crear las plantillas y las reglas en Lockus sobre unidades de prueba.
4. Crear las notificaciones en Wialon y hacer la primera prueba de punta a punta.
