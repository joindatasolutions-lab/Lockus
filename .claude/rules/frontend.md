---
description: Panel React, tokens de diseno y accesibilidad
paths:
  - "frontend/**"
---

# Panel (React + Vite + TypeScript)

- Idioma de la UI: es-MX. Una sola paleta de marca; cero temas por cliente.
- Colores y espacios solo desde `src/styles/tokens.css` (variables CSS). Ningun hex ni px arbitrario en componentes. Cambiar un hex exige pasar `tests/contrast.test.ts`.
- Alias `@/` → `src/`. Tipos del API unicamente desde `src/lib/api/schema.d.ts` (generado); si falta un campo se corrige el backend y se regenera.
- Estado del servidor con `@tanstack/react-query`; formularios con `react-hook-form` + `zod`; sin store global salvo la sesion.
- Cada lista y superficie asincrona implementa los tres estados: carga (`role="status"`), vacio y error (`role="alert"` + "Reintentar").
- Mutaciones: header `X-CSRF-Token` tomado de la cookie `lockus_csrf` (lo hace `lib/api/client.ts`); nunca guardar tokens en `localStorage`.
- Telefonos con `MaskedPhone` (viewer ve `+52xxxxxxx5678`). Los costos reales de JOIN solo se renderizan para `super_admin`.
- Accesibilidad WCAG 2.2 AA: teclado completo, foco visible (`--focus-ring`), objetivos ≥ 24 px, errores como texto asociado al campo, `prefers-reduced-motion`.
- Prohibido `any`; `consistent-type-imports`; un componente por archivo, ≤ 200 lineas.
- Antes de construir pantallas o componentes del panel (pasos 13 a 15), consulta la skill `ui-ux-pro-max` para layout, jerarquia, estados e interaccion. Su paleta, fuentes y estilos NO reemplazan los de la marca: manda `tokens.css`.
