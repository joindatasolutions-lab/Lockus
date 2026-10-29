import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { ReactNode } from "react";
import { RulesPage } from "@/features/rules/RulesPage";
import { TemplatesPage } from "@/features/templates/TemplatesPage";
import { MessagesPage } from "@/features/messages/MessagesPage";
import { ConversationsPage } from "@/features/messages/ConversationsPage";
import { RuleForm } from "@/features/rules/RuleForm";
import { TemplateForm } from "@/features/templates/TemplateForm";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { useState } from "react";

function mount(element: ReactNode) { const client = new QueryClient({ defaultOptions: { queries: { retry: false } } }); return render(<QueryClientProvider client={client}><MemoryRouter>{element}</MemoryRouter></QueryClientProvider>); }
function response(value: unknown, status = 200) { return new Response(JSON.stringify(value), { status }); }
function mock(role: string, kind: "pending" | "empty" | "error") { vi.stubGlobal("fetch", vi.fn((url: string) => { if (url.includes("/auth/me")) return Promise.resolve(response({ user: { role } })); if (kind === "pending") return new Promise(() => {}); if (kind === "error") return Promise.resolve(response({}, 500)); return Promise.resolve(response({ items: [], next_cursor: null })); })); }
afterEach(() => { vi.unstubAllGlobals(); document.cookie = "lockus_csrf=; Max-Age=0"; });
describe("pantallas operativas", () => {
  const pages = [["reglas", <RulesPage />, "Aún no hay reglas."], ["plantillas", <TemplatesPage />, "Aún no hay plantillas."], ["mensajes", <MessagesPage />, "Aún no hay mensajes. Revisa los filtros."], ["conversaciones", <ConversationsPage />, "Aún no hay conversaciones."]] as const;
  for (const [name, page, empty] of pages) {
    it(`${name}: carga`, async () => { mock("admin", "pending"); mount(page); expect(await screen.findByRole("status")).toBeInTheDocument(); });
    it(`${name}: vacío`, async () => { mock("admin", "empty"); mount(page); expect(await screen.findByText(empty)).toBeInTheDocument(); });
    it(`${name}: error y reintento`, async () => { mock("admin", "error"); mount(page); expect(await screen.findByRole("alert")).toHaveTextContent("Reintentar"); });
  }
  it("oculta creación y conversaciones para viewer", async () => { mock("viewer", "empty"); mount(<RulesPage />); await screen.findByText("Aún no hay reglas."); expect(screen.queryByRole("link", { name: "Crear regla" })).not.toBeInTheDocument(); });
  it("envía el cursor recibido", async () => { const fetcher = vi.fn((url: string) => Promise.resolve(response(url.includes("/auth/me") ? { user: { role: "admin" } } : url.includes("cursor=") ? { items: [], next_cursor: null } : { items: [{ id: "r", name: "Regla", event_type: "alarma", template_id: "t", is_active: true }], next_cursor: "siguiente+1" }))); vi.stubGlobal("fetch", fetcher); mount(<RulesPage />); fireEvent.click(await screen.findByRole("button", { name: "Siguiente" })); await waitFor(() => expect(fetcher).toHaveBeenCalledWith(expect.stringContaining("cursor=siguiente%2B1"), expect.anything())); });
});
describe("formularios", () => {
  it("valida la regla antes de enviar", async () => { mock("admin", "empty"); mount(<RuleForm />); fireEvent.click(await screen.findByRole("button", { name: "Guardar" })); expect(await screen.findByText("Escribe el nombre.")).toBeInTheDocument(); expect(vi.mocked(fetch).mock.calls.every(call => String(call[0]).includes("auth/me"))).toBe(true); });
  it("valida la plantilla antes de enviar", async () => { mock("admin", "empty"); mount(<TemplateForm />); fireEvent.click(await screen.findByRole("button", { name: "Guardar" })); expect(await screen.findByText("Escribe el nombre.")).toBeInTheDocument(); });
  it("incluye CSRF al crear plantilla", async () => { document.cookie = "lockus_csrf=prueba"; const fetcher = vi.fn((url: string, _init?: RequestInit) => { void _init; return Promise.resolve(response(url.includes("/auth/me") ? { user: { role: "admin" } } : {}, 200)); }); vi.stubGlobal("fetch", fetcher); mount(<TemplateForm />); fireEvent.change(await screen.findByLabelText("Nombre"), { target: { value: "Aviso" } }); fireEvent.change(screen.getByLabelText("Nombre de Meta"), { target: { value: "aviso" } }); fireEvent.change(screen.getByLabelText("Contenido"), { target: { value: "Hola" } }); fireEvent.click(screen.getByRole("button", { name: "Guardar" })); await waitFor(() => expect(fetcher.mock.calls.some(call => String(call[0]).includes("/templates"))).toBe(true)); const call = fetcher.mock.calls.find(item => String(item[0]).includes("/templates")); const init = call?.[1] as RequestInit; expect(new Headers(init.headers).get("X-CSRF-Token")).toBe("prueba"); });
});
function DialogExample() { const [open, setOpen] = useState(false); return <><button onClick={() => setOpen(true)}>Abrir</button>{open && <ConfirmDialog title="Confirmar acción" onClose={() => setOpen(false)} onConfirm={() => setOpen(false)}><p>¿Continuar?</p></ConfirmDialog>}</>; }
it("mueve y devuelve el foco del diálogo con Escape", async () => { render(<DialogExample />); const opener = screen.getByRole("button", { name: "Abrir" }); opener.focus(); fireEvent.click(opener); expect((await screen.findByRole("dialog")).contains(document.activeElement)).toBe(true); fireEvent.keyDown(screen.getByRole("dialog"), { key: "Escape" }); expect(opener).toHaveFocus(); });
it("oculta el historial de conversaciones para viewer", async () => { mock("viewer", "empty"); mount(<ConversationsPage />); expect(await screen.findByRole("alert")).toHaveTextContent("No tienes acceso"); });


