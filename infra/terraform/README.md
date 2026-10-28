# Infraestructura del entorno único — paso 3

Entorno único: Cloud SQL PostgreSQL 18 (`lockus-db`) con una sola base de aplicación `lockus`,
cuatro servicios Cloud Run privados con imagen pública de ejemplo, Artifact
Registry, cuatro topics Pub/Sub, Secret Manager y permisos del runtime.
El despliegue de la aplicación corresponde al paso 4; Scheduler, alertas
y presupuestos se agregan al mismo entorno en el paso 17.

Los límites de Cloud Run y de conexiones salen de `../connection_budget.json`.
Cloud SQL acepta únicamente conectores con IAM; no hay redes autorizadas.
La instancia tiene protección contra borrado, backups automáticos y PITR.
La alta disponibilidad regional es opcional mediante `db_high_availability`.
Las pruebas usan un PostgreSQL temporal separado; Terraform no crea `lockus_test`
ni otra instancia en GCP. Nunca se ejecutan pruebas destructivas sobre `lockus`.
Compute API se habilita para crear la cuenta de servicio predeterminada que
utilizan Cloud Build y Cloud Run. Secret Accessor se concede solo sobre el
secreto de la contraseña, no sobre todos los secretos del proyecto.

## Preparación

Desde la raíz del proyecto, con Git Bash, `gcloud` autenticado y credenciales
ADC (`gcloud auth application-default login`), usar un proyecto nuevo con
facturación y las APIs Service Usage y Cloud Resource Manager habilitadas.
`flora-471805` se rechaza. La persona configura `GCP_PROJECT_ID` y
`GCP_REGION` en su entorno local ignorado; no se imprimen ni versionan secretos.

```bash
bash scripts/tools_install.sh
bash scripts/tf.sh init
bash scripts/tf.sh fmt
bash scripts/tf.sh validate
bash scripts/tf.sh plan
bash scripts/tf.sh apply
bash scripts/tf.sh output
bash scripts/proxy_up.sh
bash scripts/smoke_db.sh  # SELECT de solo lectura sobre lockus
# Desde PowerShell: gate completo con PostgreSQL temporal local
powershell.exe -NoProfile -File scripts/test.ps1
```

Terraform 1.17.0 y Google 8.9.0 siguen el blueprint. Random 3.9.1 se
verificó en https://releases.hashicorp.com/terraform-provider-random/.
Se versiona `.terraform.lock.hcl`; no se versionan `.terraform/`, estado,
planes guardados ni archivos de variables locales. El estado local contiene
la contraseña generada: mantenerlo privado, como las credenciales locales.
La contraseña no se expone mediante outputs y los scripts la transfieren
desde Secret Manager sin imprimirla.

El tier inicial es `db-g1-small`. Si GCP rechaza ese tier para PG18,
repetir plan/apply con `TF_VAR_db_tier=db-custom-1-3840`, el respaldo
documentado, y actualizar el tier de `infra/connection_budget.json`.
No reducir la versión de PostgreSQL.

## Final de sesión

```bash
bash scripts/proxy_down.sh
```

El proxy local se puede detener sin interrumpir Cloud Run. Apagar la
instancia con `bash scripts/db_stop.sh` deja todo el sistema sin BD;
solo se hace antes del lanzamiento. Almacenamiento e IP siguen cobrando.
Para reanudar: `bash scripts/db_start.sh` seguido de
`bash scripts/proxy_up.sh`. Terraform conserva esta decisión de encendido.
No se crea otro entorno para el lanzamiento.
