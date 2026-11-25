# Catalogo de hardware GPS (borrador)

Catalogo conectado al agente mediante la herramienta de solo lectura `buscar_hardware`, una vez aplicada la migracion `ece2a802c5d3` e importado con `uv run lockus seed-hardware`. Los datos son globales, sin configuracion de clientes ni unidades.

`uv run lockus seed-hardware --dry-run` valida todo el CSV sin abrir una conexion a la BD. Acepta UTF-8 con o sin BOM; rechaza columnas o estados desconocidos y duplicados de fabricante/modelo sin distinguir mayusculas. La importacion es atomica e idempotente y conserva `review_status` (`pendiente_revision` o `revisado`).

La busqueda exige el modelo completo, sin coincidencias por prefijo ni aliases. Una consulta solo por fabricante devuelve hasta 3 modelos e indica el total. Solo se muestran registros activos; los pendientes de revision se identifican como tales. Si no hay coincidencia, el agente indica que no tiene un registro verificado, sin concluir incompatibilidad, y remite a soporte o a https://wialon.com/es/gps-hardware.

Estados (`compat_status`): `compatible_verificado`, `incompatible_con_evidencia`, `no_verificado`. Que un modelo no aparezca aqui NO significa que sea incompatible.

Solo hay 4 filas, todas con evidencia oficial de Wialon. Faltan los equipos que vende o soporta Lockus: hay que pedirle esa lista al usuario y verificar cada modelo contra el listado oficial. Prohibido inventar IP, puertos, APN, comandos o sensores. `review_status` queda en `pendiente_revision` hasta que una persona lo revise.
