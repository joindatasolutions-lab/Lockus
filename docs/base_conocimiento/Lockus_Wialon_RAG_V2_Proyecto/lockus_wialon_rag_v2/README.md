# Lockus / Wialon — Base técnica v2 (piloto verificable)

## Estado real

**Construido:** API FastAPI local (`/ask`, `/health`, `/stats`), búsqueda léxica FTS5 con fuentes, 67 FAQ heredadas, 4 resúmenes revisados basados en documentación oficial, **1 modelo de GPS confirmado** (`Teltonika FMB920`), importador manual controlado por robots.txt, pruebas automatizadas, Dockerfile y esquema SQL de referencia para PostgreSQL + pgvector.

**NO construido aún:** un índice vectorial real, extracción masiva de TODO el sitio, un catálogo exhaustivo de hardware, API en vivo autenticada de Wialon, webhooks de WhatsApp, autenticación multi-tenant, LLM generativo, despliegue Cloud Run ni validación extremo a extremo con credenciales reales. No declarar esta versión lista para producción. El modo de respuesta es extractivo: usa el texto almacenado, sin generar respuestas que aparenten tener datos reales.

Los 67 registros originales figuran como `imported_unreviewed`; requieren validación técnica aunque se hayan tomado de un paquete anterior. Los 4 resúmenes creados aquí están marcados `reviewed` con fuentes oficiales consultadas el 2026-11-23.

## Requisitos

Python 3.11+ (se recomienda 3.12). Tener conexión a Internet para instalar dependencias y, opcionalmente, importar fuentes. SQLite con FTS5 (incluido normalmente en Python estándar).

## Windows PowerShell

```powershell
cd lockus_wialon_rag_v2
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m app.seed
python -m pytest -q
uvicorn app.main:app --reload
```

Probar Swagger: `http://127.0.0.1:8000/docs`. Consultar `POST /ask` con:

```json
{"question":"¿Es compatible Teltonika FMB920?"}
```

## Docker

```bash
docker build -t lockus-wialon-rag-v2 .
docker run --rm -p 8080:8080 lockus-wialon-rag-v2
```

La base SQLite dentro del contenedor es **efímera**; utilizar volumen persistente o migrar a PostgreSQL antes de guardar contenidos operativos.

## Importar documentos propios o autorizados

Para importar texto propio de Lockus:

```bash
python -m app.import_sources --text-file docs/mi_procedimiento.txt --source-url https://intranet.ejemplo.com/manual --title "Procedimiento de soporte"
```

Para páginas externas, **solo si tienes derecho a procesar su contenido** y las reglas del sitio lo autorizan:

```bash
python -m app.import_sources --urls-file data/urls_para_revisar.txt --max-pages 6
```

Limitaciones: la importación no realiza crawl automático, rechaza redirecciones y dominios no autorizados y exige robots.txt válido. Si el sitio bloquea la recolección, se debe usar exportación o autorización oficial. Todos los textos nuevos quedan `imported_unreviewed`: revisar y aprobar antes de tratarlos como fuentes de confianza.

**No incluye** acceso al API de Wialon ni extrae datos privados.

## Seguridad y límites de decisión

- Nunca revelar ubicación, trayectos, información de otros clientes o datos de una unidad sin autenticación y autorización por tenant.
- Nunca ejecutar comandos de inmovilización o acciones críticas desde el agente de soporte de este piloto.
- Un modelo no registrado significa **sin información confirmada**, no incompatibilidad.
- Las respuestas de FAQ heredadas indican revisión humana pendiente.
- Antes de exponer `/ask` a Internet: API gateway, autenticación, rate limiting, auditoría y revisión de abuso; el endpoint actual es de demostración.
- No introducir claves o tokens en código ni en Git; usar Secret Manager.

## Próximos hitos para producción

1. Confirmar con Wialon condiciones de uso y vía autorizada de exportación/catálogo de hardware; completar catálogo por modelo y versión.
2. Revisar documentos, eliminar duplicados, segmentar contenido y evaluar calidad de recuperación con al menos 100 preguntas reales.
3. Migrar a Cloud SQL PostgreSQL y conectar un pipeline **real** de embeddings/pgvector y modelo generativo con citas y umbrales de confianza.
4. Implementar conexión a Wialon Hosting mediante un servicio con credenciales propias de mínimo privilegio, sin exponer tokens al cliente.
5. Integrar Meta WhatsApp Business API mediante webhook verificado y controlar consentimientos, sesiones y cuotas.
6. Implementar multi-tenancy, controles de acceso, observabilidad, respaldo, pruebas de carga y seguridad.

## Fuentes oficiales consultadas

- https://help.wialon.com/es/wialon-hosting/user-guide/quick-start
- https://help.wialon.com/en/wialon-hosting/user-guide/monitoring-system/geofences/using-geofences
- https://help.wialon.com/en/wialon-hosting/user-guide/monitoring-system/notifications
- https://help.wialon.com/en/wialon-hosting/user-guide/monitoring-system/reports
- https://help.wialon.com/es/api/user-guide
- https://wialon.com/es/gps-hardware/auto

No se incluyen copias extensas de material propietario sin licencia; se incluyen resúmenes originales, referencias y un importador restringido.
