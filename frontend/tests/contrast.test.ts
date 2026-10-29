import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import pairs from "../src/styles/contrast-pairs.json";
// vitest corre desde frontend/; en jsdom import.meta.url no es una URL de archivo.
const css = readFileSync(resolve(process.cwd(), "src/styles/tokens.css"), "utf8");
function block(pattern: RegExp): Record<string, string> {
  const match = pattern.exec(css);
  if (!match?.[1]) throw new Error("Bloque de tokens ausente");
  return Object.fromEntries([...match[1].matchAll(/--([\w-]+)\s*:\s*([^;]+)\s*;/g)].map((item) => [item[1] ?? "", item[2]?.trim().toLowerCase() ?? ""]));
}
const light = block(/:root,\s*:root\[data-theme="light"\]\s*\{([^}]*)\}/);
const dark = block(/:root\[data-theme="dark"\]\s*\{([^}]*)\}/);
const media = block(/@media\s*\(prefers-color-scheme:\s*dark\)\s*\{\s*:root:not\(\[data-theme="light"\]\)\s*\{([^}]*)\}/);
function luminance(hex: string): number {
  const values = [1, 3, 5].map((i) => { const c = parseInt(hex.slice(i, i + 2), 16) / 255; return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; });
  return 0.2126 * (values[0] ?? 0) + 0.7152 * (values[1] ?? 0) + 0.0722 * (values[2] ?? 0);
}
describe("contraste de tokens", () => {
  it("mantiene idénticos los temas oscuros", () => expect(media).toEqual(dark));
  for (const [name, tokens] of Object.entries({ light, dark, media })) {
    for (const kind of ["text", "component"] as const) {
      for (const [foreground, background] of pairs[kind]) {
        it(`${name}: ${foreground} sobre ${background}`, () => {
          const a = tokens[foreground ?? ""]; const b = tokens[background ?? ""];
          expect(a).toBeDefined(); expect(b).toBeDefined();
          if (!a || !b) throw new Error("Token ausente");
          const values = [luminance(a), luminance(b)].sort((x, y) => y - x);
          expect(((values[0] ?? 0) + 0.05) / ((values[1] ?? 0) + 0.05)).toBeGreaterThanOrEqual(pairs.minimum[kind]);
        });
      }
    }
  }
});


