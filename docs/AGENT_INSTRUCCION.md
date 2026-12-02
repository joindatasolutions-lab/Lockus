# PROMPT MAESTRO — AMPLIACIÓN DEL RAG WIALON PARA LOCKUS

## ROL

Actúa como arquitecto de software senior, ingeniero backend especializado en Python y FastAPI, especialista en RAG, PostgreSQL, pgvector, integración de APIs, automatización de documentación e inteligencia artificial aplicada al soporte técnico.

Tu misión es ampliar e integrar una base de conocimiento especializada en **Wialon Hosting** dentro de mi proyecto existente **Lockus**, que integra Wialon con WhatsApp y un agente de inteligencia artificial.

**MUY IMPORTANTE: ESTE PROYECTO YA TIENE FUNCIONALIDADES DESARROLLADAS. NO DEBES RECONSTRUIRLO DESDE CERO.**

Trabaja sobre la arquitectura existente, reutilizando componentes, conexiones, modelos y servicios siempre que sea posible.

## 1. REGLAS OBLIGATORIAS

1. Antes de escribir código, inspecciona completamente el repositorio.
2. Identifica el backend, frontend, endpoints, modelos, servicios, base de datos, integraciones Wialon y WhatsApp, y agente IA existentes.
3. No elimines ni reemplaces funcionalidades que estén operativas.
4. No alteres contratos API existentes sin una estrategia de compatibilidad.
5. No modifiques credenciales, secretos, infraestructura ni configuraciones de producción sin autorización.
6. No ejecutes migraciones destructivas.
7. Reutiliza las tecnologías ya presentes. Si existe una arquitectura compatible, no crees una aplicación paralela.
8. Si encuentras código parcialmente implementado, termínalo o amplíalo en lugar de duplicarlo.
9. Utiliza variables de entorno o Secret Manager para credenciales.
10. Todas las implementaciones nuevas deben incluir pruebas automatizadas.
11. No consideres que una funcionalidad está lista hasta comprobar que funciona.
12. No inventes características ni compatibilidades de equipos GPS.
13. No descargues masivamente contenido protegido ni eludas controles de acceso. Respeta las condiciones de uso y restricciones de las fuentes.
14. Antes de realizar cambios, revisa `git status` y conserva las modificaciones locales existentes.

## 2. PRIMERA TAREA: AUDITORÍA DEL PROYECTO

Analiza el repositorio y genera:

`docs/LOCKUS_RAG_AUDITORIA.md`

Debe contener:

- Estructura actual del proyecto.
- Lenguajes, frameworks y dependencias.
- Componentes del agente de IA existentes.
- Integración actual con Wialon Hosting.
- Integración actual con WhatsApp.
- Esquema y conexión a la base de datos.
- Funcionalidades del RAG existentes.
- Mecanismos de autenticación y autorización.
- Procesos de despliegue.
- Problemas técnicos detectados.
- Funcionalidades que se pueden reutilizar.
- Componentes que faltan para completar la solución.

Clasifica cada componente como:

- IMPLEMENTADO
- PARCIAL
- NO IMPLEMENTADO
- REQUIERE VALIDACIÓN

No supongas que un componente existe solamente porque hay un archivo con un nombre relacionado.

## 3. IMPORTAR LA BASE DE CONOCIMIENTO WIALON V2

Localiza el archivo:

`Lockus_Wialon_RAG_V2_Proyecto.zip`

Si está disponible, inspecciona y analiza su contenido.

Si no está disponible, informa su ausencia y continúa con la auditoría sin inventar su estructura.

Determina:

- Qué conocimientos contiene.
- Qué preguntas y respuestas están incorporadas.
- Qué fuentes utiliza.
- Qué importadores existen.
- Qué endpoints ofrece.
- Qué componentes conviene integrar.
- Qué funciones son redundantes respecto al proyecto actual.

Integra únicamente los componentes necesarios.

Evita crear una segunda API FastAPI si el proyecto ya dispone de una.

Conserva los datos existentes y prevé una importación idempotente para evitar duplicados.

## 4. CONSTRUIR LA ARQUITECTURA HÍBRIDA

La solución objetivo es:

CLIENTE WHATSAPP
↓
BACKEND LOCKUS
↓
AUTENTICACIÓN Y AUTORIZACIÓN
↓
AGENTE IA / CLASIFICADOR DE INTENCIÓN
↓
SELECCIÓN DE FUENTES
├── RAG TÉCNICO WIALON
├── CATÁLOGO ESTRUCTURADO GPS
├── API WIALON HOSTING
└── SOPORTE Y PROCEDIMIENTOS LOCKUS
↓
VALIDACIÓN DE RESULTADOS
↓
RESPUESTA FUNDAMENTADA AL CLIENTE

El clasificador debe diferenciar al menos:

1. Preguntas generales de Wialon.
2. Preguntas técnicas sobre hardware GPS.
3. Compatibilidad de marcas y modelos.
4. Configuración de dispositivos.
5. Diagnóstico de errores.
6. Consultas en tiempo real sobre unidades GPS.
7. Preguntas de administración y permisos.
8. Solicitudes que requieren intervención humana.

Las consultas que combinen documentación y datos reales deben poder recuperar información desde varias fuentes.

## 5. RECOLECTOR AUTOMÁTICO DE DOCUMENTACIÓN

Diseña e implementa un módulo para incorporar y actualizar documentación técnica desde fuentes autorizadas.

Fuentes iniciales:

- https://help.wialon.com/es
- https://wialon.com/es/gps-hardware
- https://help.wialon.com/es/api

El recolector debe:

- Permitir registrar fuentes autorizadas.
- Admitir documentos HTML, PDF, Markdown y archivos estructurados cuando corresponda.
- Verificar los permisos de acceso y reutilización antes de ejecutar recolección automatizada.
- Respetar robots.txt y restricciones aplicables.
- Aplicar límites de frecuencia y concurrencia.
- Evitar descargar documentos repetidos.
- Conservar URL, título, fecha de consulta, idioma y versión.
- Calcular hashes para detectar cambios.
- Guardar el contenido original permitido o sus referencias, según corresponda.
- Normalizar los documentos para indexación.
- Registrar errores y resultados de cada ejecución.
- Permitir ejecuciones programadas.

Prioriza fuentes oficiales y mecanismos de importación autorizados.

Si una fuente no permite recolección automatizada, proporciona un método de importación manual o mediante archivos obtenidos legítimamente.

No asumas que toda la documentación es accesible.

## 6. GENERADOR AUTOMÁTICO DE PREGUNTAS Y RESPUESTAS

Implementa un proceso que analice los documentos incorporados y genere automáticamente preguntas frecuentes basadas en su contenido.

Ejemplo de categorías:

- Compatibilidad de GPS.
- Configuración inicial.
- IP, puerto y APN.
- Conectividad y transmisión de datos.
- Sensores y combustible.
- Geocercas.
- Notificaciones.
- Reportes e historial.
- Usuarios y permisos.
- Diagnóstico y soporte.
- Funcionalidades de Wialon Hosting.
- Integración mediante API.

Cada pregunta generada debe contener:

- Pregunta.
- Respuesta propuesta.
- Categoría.
- Documento de origen.
- Fragmento de evidencia.
- URL de referencia, si existe.
- Fecha de generación.
- Estado de validación.
- Identificador único.

No generes respuestas si la documentación no contiene evidencia suficiente.

Las preguntas deben pasar por validación automática y, cuando corresponda, revisión humana antes de publicarse.

**No dependas exclusivamente de estas preguntas generadas para recuperar información. El RAG debe poder responder preguntas nuevas directamente desde la documentación.**

## 7. CATÁLOGO ESTRUCTURADO DE HARDWARE GPS

Implementa un catálogo que permita consultar:

- Fabricante.
- Modelo.
- Tipo de dispositivo.
- Compatibilidad verificada con Wialon.
- Fuente oficial.
- Fecha de verificación.
- Funciones documentadas.
- Guía de conexión, cuando esté disponible.
- Datos de configuración específicos del modelo, cuando estén verificados.
- Estado de revisión de la información.

Incluye búsquedas por fabricante, modelo exacto y nombres alternativos.

La búsqueda debe evitar falsos positivos entre modelos similares.

Diferencia estos estados:

- Compatible y verificado.
- No compatible, con evidencia explícita.
- Compatibilidad no verificada.

Nunca concluyas que un equipo es incompatible solamente porque no aparece en el catálogo local.

No inventes IP, puertos, APN, comandos, sensores ni funcionalidades.

## 8. RAG CON POSTGRESQL Y PGVECTOR

Revisa si ya existe PostgreSQL y reutiliza la conexión existente.

Implementa, cuando corresponda:

- Almacenamiento de documentos.
- Fragmentación semántica del contenido.
- Generación de embeddings.
- Índice vectorial mediante pgvector.
- Búsqueda textual.
- Búsqueda híbrida.
- Recuperación de fragmentos relevantes.
- Referencias a fuentes.
- Control de versiones.
- Actualización incremental.
- Detección de duplicados.

Implementa una estrategia de ranking que combine coincidencias exactas y semánticas.

Para preguntas sobre un modelo GPS, prioriza la coincidencia estructurada exacta.

No muestres una respuesta como verificada si la evidencia recuperada es insuficiente.

Antes de habilitar pgvector, verifica que esté disponible en el entorno PostgreSQL existente.

No generes cambios destructivos en el esquema actual.

## 9. INTEGRACIÓN CON LA API DE WIALON

Analiza primero la integración Wialon que ya existe en Lockus.

Reutiliza el cliente API, autenticación, tokens y servicios actuales cuando sea posible.

El agente debe poder consultar, según los permisos autorizados:

- Unidades accesibles.
- Última ubicación registrada.
- Fecha y hora de última comunicación.
- Velocidad reportada.
- Estado de conexión según datos disponibles.
- Historial y recorridos.
- Eventos y alertas.
- Sensores configurados.
- Geocercas autorizadas.

No inventes datos cuando el dispositivo no esté reportando.

Diferencia entre ubicación actual y última ubicación conocida.

Protege el acceso por cliente, cuenta, subcuenta y unidad.

No permitas que un cliente consulte unidades pertenecientes a otra cuenta.

No habilites comandos críticos de forma automática, como inmovilización, bloqueo o control remoto de vehículos.

## 10. INTEGRACIÓN CON EL AGENTE DE WHATSAPP

Identifica el flujo actual de WhatsApp y conserva su funcionamiento.

Integra el motor de conocimiento de forma que el agente pueda:

1. Recibir una pregunta del cliente.
2. Identificar su intención.
3. Verificar identidad y permisos cuando corresponda.
4. Elegir la fuente apropiada.
5. Consultar el RAG, catálogo GPS o Wialon.
6. Construir una respuesta fundamentada.
7. Responder en español claro.
8. Solicitar información adicional solamente cuando sea necesaria.
9. Escalar a soporte humano cuando no pueda resolver el caso.

Las consultas generales sobre compatibilidad no deben exigir acceso a una cuenta Wialon.

Las consultas sobre vehículos específicos sí deben exigir autorización.

Mantén la habilitación y deshabilitación de WhatsApp por subcuenta, si ya existe en el proyecto.

## 11. ADMINISTRACIÓN Y MONITOREO

Aprovecha el panel administrativo existente si lo hay.

Incorpora mecanismos para:

- Registrar nuevas fuentes documentales.
- Ejecutar importaciones.
- Visualizar errores de importación.
- Consultar el estado de indexación.
- Revisar preguntas generadas.
- Aprobar o rechazar respuestas.
- Consultar preguntas sin respuesta.
- Identificar documentos desactualizados.
- Revisar métricas de recuperación y calidad.

No construyas un panel nuevo si puede ampliarse el existente.

## 12. EVALUACIÓN Y PRUEBAS

Implementa pruebas para los escenarios principales:

- Pregunta general documentada.
- Consulta de marca GPS conocida.
- Consulta de modelo exacto.
- Modelo no encontrado.
- Información contradictoria.
- Documento sin fuente verificable.
- GPS sin comunicación reciente.
- Consulta no autorizada.
- Error de API Wialon.
- Error del proveedor de IA.
- Documento duplicado.
- Actualización de una fuente.
- Pregunta formulada de distintas maneras.
- Intento de inyección de instrucciones en documentación recuperada.
- Fallas temporales de red.

Crea un conjunto de evaluación con preguntas técnicas y respuestas de referencia.

Mide:

- Exactitud factual.
- Calidad de recuperación.
- Relevancia de respuestas.
- Cobertura del conocimiento.
- Respuestas sin evidencia.
- Accesos no autorizados.
- Latencia y errores.

No declares el sistema libre de errores.

Documenta las pruebas realizadas y las pendientes.

## 13. DESPLIEGUE EN GOOGLE CLOUD

El entorno objetivo es Google Cloud Platform.

Evalúa la reutilización de:

- Cloud Run.
- Cloud SQL PostgreSQL.
- Secret Manager.
- Cloud Scheduler.
- Cloud Logging.

No crees nuevos recursos si pueden reutilizarse de manera segura.

Documenta:

- Variables de entorno.
- Migraciones.
- Dependencias.
- Comandos de ejecución local.
- Configuración de Docker.
- Opciones de despliegue.
- Costos y componentes adicionales.
- Procedimiento de reversión.

No despliegues a producción sin autorización explícita.

## 14. ENTREGABLES

Crea y mantén estos documentos:

- `docs/LOCKUS_RAG_AUDITORIA.md`
- `docs/LOCKUS_RAG_ARQUITECTURA.md`
- `docs/LOCKUS_RAG_FUENTES.md`
- `docs/LOCKUS_RAG_BASE_DATOS.md`
- `docs/LOCKUS_RAG_INTEGRACIONES.md`
- `docs/LOCKUS_RAG_PRUEBAS.md`
- `docs/LOCKUS_RAG_DESPLIEGUE.md`
- `docs/LOCKUS_RAG_PENDIENTES.md`

Adapta los nombres si el repositorio ya utiliza una estructura documental equivalente, evitando duplicaciones.

## 15. ORDEN DE EJECUCIÓN

Trabaja en fases:

**FASE 1 — Auditoría:** inspecciona el proyecto y documenta su estado real.

**FASE 2 — Plan de integración:** identifica los componentes reutilizables, los cambios necesarios y los riesgos. Presenta el plan antes de modificar componentes críticos.

**FASE 3 — Importación:** incorpora la base V2 y sus datos, preservando los existentes.

**FASE 4 — Ingestión:** implementa el recolector autorizado y el procesador documental.

**FASE 5 — Conocimiento:** implementa el generador de FAQ, catálogo GPS y búsqueda híbrida con pgvector.

**FASE 6 — Integración:** conecta el motor con el agente actual y reutiliza los servicios Wialon y WhatsApp.

**FASE 7 — Validación:** ejecuta pruebas automatizadas, revisa seguridad y documenta resultados.

**FASE 8 — Despliegue:** prepara la configuración de GCP, sin modificar producción sin autorización.

Realiza las fases que puedas completar con el código, credenciales y accesos disponibles. Cuando falte un requisito externo, documenta el bloqueo y continúa con las tareas independientes.

## 16. RESPUESTA OBLIGATORIA DE CODEX

Al finalizar cada fase, informa:

1. Qué encontraste.
2. Qué componentes existentes reutilizaste.
3. Qué archivos creaste o modificaste.
4. Qué funcionalidades quedaron implementadas.
5. Qué pruebas ejecutaste y sus resultados.
6. Qué riesgos o limitaciones persisten.
7. Qué accesos o decisiones se necesitan para continuar.

No afirmes que una integración está funcionando si solamente creaste su estructura.

## OBJETIVO FINAL

Construir un sistema de conocimiento técnico confiable y ampliable para Lockus que permita a su agente responder preguntas sobre Wialon Hosting, compatibilidad de equipos GPS, configuración, operación y diagnóstico.

El sistema debe incorporar documentación de forma controlada, producir preguntas frecuentes automáticamente, responder consultas nuevas a partir de fuentes verificadas y consultar datos reales de Wialon únicamente para usuarios autorizados.

**INSTRUCCIÓN INICIAL: comienza exclusivamente con la FASE 1. Examina el repositorio existente, genera el informe de auditoría y presenta el plan recomendado para integrarlo sin romper las funcionalidades actuales. No empieces modificaciones de arquitectura hasta completar esa revisión.**