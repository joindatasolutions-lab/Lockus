# Runbooks operativos

Registrar incidente, hora, impacto y responsable. Confirmar recuperación con métricas
y comunicar el resultado por los canales operativos autorizados.

## Base de datos
Comprobar `/readyz`, conexiones y estado de Cloud SQL. Si falla la persistencia tras
autenticación, comprobar el topic de respaldo y preservar sus mensajes para replay.
Si falla la autenticación contra BD el ingreso responde 503 para que el emisor reintente.
Restablecer conectividad y comprobar colas y duplicados antes de cerrar.

## Meta
Revisar errores del proveedor, salud de Meta y estados de salida. Mantener reintentos;
investigar filas dead y reprocesar solo después de confirmar causa y consentimiento.

## Wialon
Comprobar conectividad, credencial y estado de integración. Revisar descubrimiento y
eventos de entrada; tras recuperar, ejecutar sincronización de solo lectura y replay.
La rotación de la clave del webhook puede tardar hasta `INGRESS_AUTH_CACHE_SECONDS`
en aplicarse en cada proceso; una entrada vencida puede usarse hasta una hora adicional
solo si falla la BD, para enviar el cuerpo al topic de respaldo.

## OpenAI
Revisar errores y límites del proveedor. Confirmar respuesta de cortesía y derivación
humana; recuperar servicio y probar una consulta autorizada con número de prueba.

## DLQ no vacía
Identificar origen y motivo sin exponer contenidos sensibles; corregir causa y
reprocesar con idempotencia. Comprobar conteos y confirmar que la DLQ quede vacía.

## Silencio de Wialon
Revisar `silence_alerts`, última recepción, configuración y estado de Wialon. Verificar
una notificación nueva y el despeje de la alerta.

## Kill switch
Activar desde ajustes ante envíos inseguros; verificar que el worker no reclame salida.
Corregir causa, revisar cola y consentimiento, desactivar y observar el drenaje.

## Rotación de secretos
Crear credencial nueva en el proveedor y una versión nueva en Secret Manager; actualizar
referencia, desplegar, comprobar con el número de prueba y revocar la credencial anterior.
No registrar los valores en tickets ni logs.

## Restauración PITR
Elegir punto anterior al incidente, restaurar a una instancia separada y verificar datos,
esquema y auditoría. Coordinar el cambio de conexión y la reconciliación de eventos con
el responsable; verificar funcionamiento antes de reanudar envíos.

## Revertir despliegue Cloud Run
Identificar la revisión sana y ejecutar por un operador autorizado:
`gcloud run services update-traffic lockus-<servicio> --to-revisions=<revision>=100`.
Comprobar salud, tráfico y errores; evaluar compatibilidad de migraciones por separado.
