import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { fileURLToPath, URL } from "node:url";
import { defineConfig } from "vite";

// Convencion de resolucion de TypeScript: alias "@/..." -> frontend/src/... (ver tsconfig.json "paths").
export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) },
  },
  // Sin recursos en data: URI: la politica de seguridad (default-src self) los bloquea, tambien las fuentes.
  build: { outDir: "dist", emptyOutDir: true, assetsInlineLimit: 0 },
  server: {
    port: 5173,
    proxy: { "/api": "http://127.0.0.1:8000" },
    watch: { ignored: ["**/blueprints/**"] },
  },
});
