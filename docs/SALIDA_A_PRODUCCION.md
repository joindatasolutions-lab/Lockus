# Lista manual de salida a producción

- [ ] Verificar tags de todos los pasos y archivos obligatorios rastreados y no ignorados.
- [ ] Verificar `.gitignore` desde el primer commit y que las credenciales no estén rastreadas.
- [ ] Confirmar artefactos exactos y reconciliación de valores en §19.6; repetir Bootstrap.
- [ ] Regenerar OpenAPI y tipos sin diferencias; confirmar que no se implementaron Non-Goals.
- [ ] Verificar secretos en Secret Manager y ausencia en repositorio.
- [ ] Confirmar cuenta y número Meta, handshake, plantilla aprobada y envío de prueba entregado.
- [ ] Cargar tarifas oficiales MX y verificar que ya no estén pendientes.
- [ ] Validar proyecto GCP aislado, facturación, identidad, APIs, políticas, proxy y humo cloud.
- [ ] Revisar plan, presupuesto, alertas, Scheduler, backups, PITR, protección y aprobación de despliegue.
- [ ] Confirmar Wialon real de solo lectura, jerarquía, payload, replay y evento GPS.
- [ ] Verificar herramientas OpenAI autorizadas y denegadas, antigüedad y tool-calling.
- [ ] Validar aviso de privacidad y consentimiento con el área legal.
- [ ] Ensayar rollback y alertas, Sentry, teclado y lector de pantalla; firmar esta lista.
- [ ] Ejecutar recorridos críticos E2E con fakes y después con proveedores habilitados.

Si `credential_whatsapp.env` o cualquier credencial real se compartió, tratarla como
comprometida: crear credenciales nuevas en el proveedor, cargarlas como versiones en
Secret Manager, actualizar los servicios y comprobarlos; después revocar las anteriores.
No copiar ni publicar el archivo ni sus valores.
