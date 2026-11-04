# Artículos de ayuda

Esta carpeta espera contenido curado y autorizado que entregue el usuario.
No contiene artículos reales. No inventes contenido de Wialon ni copies
documentación de Gurtam.

Para agregar un artículo, copia `_plantilla.md` a otro archivo `.md` de esta
carpeta. `README.md` y `_plantilla.md` se excluyen de la importación.

El front matter empieza y termina con `---` en su propia línea. Requiere
exactamente cuatro campos escalares, una línea por campo:

- `titulo`: texto único, no vacío, hasta 300 caracteres; es la clave del upsert.
- `fuente`: referencia de texto o URL que se citará, hasta 2000 caracteres.
- `audiencia`: `contacto`, `operador` o `ambos`.
- `activo`: `true` o `false`, sin comillas.

Los textos admiten valores sin comillas, comillas dobles con escapes JSON o
comillas simples (duplica una comilla simple para incluirla). No se admiten
objetos, listas ni valores multilínea en el front matter. El cuerpo Markdown
que sigue es obligatorio, hasta 100000 caracteres. No incluyas secretos,
valores reales de configuración, URLs internas ni datos de clientes.

WhatsApp consulta únicamente artículos activos para `contacto` y `ambos`;
el panel consulta únicamente `operador` y `ambos`.

Desde la raíz del repositorio, ejecuta `lockus seed-ayuda --dry-run` para validar todos los artículos sin
abrir una conexión a la BD. `lockus seed-ayuda` los importa en una transacción,
actualizando cuerpo, fuente, audiencia, activo y fecha de actualización cuando
ya existe el título. Un archivo inválido o un título duplicado cancela todo.
