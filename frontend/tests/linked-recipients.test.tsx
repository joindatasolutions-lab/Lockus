import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { CustomerContacts } from "@/features/customers/CustomerContacts";
import { RecipientsPage } from "@/features/rules/RecipientsPage";
import { RuleForm } from "@/features/rules/RuleForm";
import type { ReactNode } from "react";
const one = "11111111-1111-4111-8111-111111111111";
const two = "22222222-2222-4222-8222-222222222222";
const contact = { id: one, full_name: "Ana", phone_e164: "+5215512345678", status: "active" };
const rule = { id: "rule-id", name: "Alarma", customer_id: one, event_type: "alarm", template_id: two, unit_ids: null, param_bindings: [], stale_after_seconds: 1800, cooldown_seconds: 0, is_active: true };
function response(value: unknown, status = 200) { return new Response(status === 204 ? null : JSON.stringify(value), { status }); }
function mount(element: ReactNode) { const client = new QueryClient({ defaultOptions: { queries: { retry: false } } }); return render(<QueryClientProvider client={client}><MemoryRouter initialEntries={["/reglas/rule-id"]}><Routes><Route path="/reglas/:id" element={element} /></Routes></MemoryRouter></QueryClientProvider>); }
function setup(role: string, state: "pending" | "empty" | "error" | "data") {
  const fetcher = vi.fn((url: string, init?: RequestInit) => {
    if (url.includes("/auth/me")) return Promise.resolve(response({ user: { role } }));
    if (init?.method) return Promise.resolve(response({}, init.method === "DELETE" || init.method === "PUT" ? 204 : 200));
    if (url.endsWith("/rules/rule-id")) return Promise.resolve(response(rule));
    if (state === "pending") return new Promise<Response>(() => {});
    if (state === "error") return Promise.resolve(response({}, 500));
    return Promise.resolve(response({ items: state === "data" ? [contact] : [], next_cursor: null }));
  }); vi.stubGlobal("fetch", fetcher); return fetcher;
}
afterEach(() => { vi.unstubAllGlobals(); document.cookie = "lockus_csrf=; Max-Age=0"; });
describe("contactos vinculados", () => {
  it("muestra carga", () => { setup("admin", "pending"); mount(<CustomerContacts customerId="c" />); expect(screen.getByRole("status")).toBeInTheDocument(); });
  it("guía cuando está vacío", async () => { setup("admin", "empty"); mount(<CustomerContacts customerId="c" />); expect(await screen.findByText(/Aún no hay contactos vinculados/)).toBeInTheDocument(); });
  it("permite reintentar un error", async () => { setup("admin", "error"); mount(<CustomerContacts customerId="c" />); expect(await screen.findByRole("alert")).toHaveTextContent("Reintentar"); });
  it("viewer ve máscara y no puede desvincular", async () => { setup("viewer", "data"); mount(<CustomerContacts customerId="c" />); await waitFor(() => expect(screen.getByText("+52xxxxxxx5678")).toBeInTheDocument()); expect(screen.queryByRole("button", { name: "Desvincular" })).not.toBeInTheDocument(); expect(screen.queryByRole("link", { name: "Vincular contacto" })).not.toBeInTheDocument(); });
  it("admin confirma y envía CSRF al desvincular", async () => { document.cookie = "lockus_csrf=prueba"; const fetcher = setup("admin", "data"); mount(<CustomerContacts customerId="c" />); await screen.findByText("Ana"); await waitFor(() => expect(screen.getByRole("button", { name: "Desvincular" })).toBeInTheDocument()); fireEvent.click(screen.getByRole("button", { name: "Desvincular" })); expect(fetcher.mock.calls.some(call => call[1]?.method === "DELETE")).toBe(false); fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Confirmar" })); await waitFor(() => expect(fetcher.mock.calls.some(call => call[1]?.method === "DELETE")).toBe(true)); const init = fetcher.mock.calls.find(call => call[1]?.method === "DELETE")?.[1]; expect(new Headers(init?.headers).get("X-CSRF-Token")).toBe("prueba"); });
});
describe("destinatarios", () => {
  for (const [state, expected] of [["pending", "status"], ["error", "alert"]] as const) it(`muestra ${state}`, async () => { setup("viewer", state); mount(<RecipientsPage />); expect(await screen.findByRole(expected)).toBeInTheDocument(); });
  it("guía cuando no hay destinatarios", async () => { setup("viewer", "empty"); mount(<RecipientsPage />); expect(await screen.findByText("Aún no hay destinatarios para esta regla.")).toBeInTheDocument(); });
  it("enmascara para viewer", async () => { setup("viewer", "data"); mount(<RecipientsPage />); await waitFor(() => expect(screen.getByText("+52xxxxxxx5678")).toBeInTheDocument()); });
  it("precarga y confirma el vaciado con CSRF", async () => { document.cookie = "lockus_csrf=prueba"; const fetcher = setup("admin", "data"); mount(<RuleForm />); const field = await screen.findByLabelText("Reemplazar destinatarios (IDs separados por coma)"); await waitFor(() => expect(field).toHaveValue(one)); expect(screen.getByText(/Ana/)).toBeInTheDocument(); fireEvent.change(field, { target: { value: "" } }); fireEvent.click(screen.getByRole("button", { name: "Guardar" })); const dialog = await screen.findByRole("dialog"); expect(fetcher.mock.calls.some(call => call[1]?.method === "PUT")).toBe(false); fireEvent.click(within(dialog).getByRole("button", { name: "Confirmar" })); await waitFor(() => expect(fetcher.mock.calls.some(call => call[1]?.method === "PUT")).toBe(true)); const init = fetcher.mock.calls.find(call => call[1]?.method === "PUT")?.[1]; expect(new Headers(init?.headers).get("X-CSRF-Token")).toBe("prueba"); expect(JSON.parse(String(init?.body))).toEqual({ contact_ids: [] }); });
  it("viewer no puede editar", async () => { setup("viewer", "data"); mount(<RuleForm />); expect(await screen.findByRole("alert")).toHaveTextContent("No tienes permiso"); expect(screen.queryByRole("button", { name: "Guardar" })).not.toBeInTheDocument(); });
});

it("precarga destinatarios de todas las páginas", async () => {
  const fetcher = vi.fn((url: string) => {
    if (url.includes("auth/me")) return Promise.resolve(response({ user: { role: "admin" } }));
    if (url.endsWith("/rules/rule-id")) return Promise.resolve(response(rule));
    if (url.includes("cursor=")) return Promise.resolve(response({ items: [{ ...contact, id: two, full_name: "Luis" }], next_cursor: null }));
    return Promise.resolve(response({ items: [contact], next_cursor: "opaque+1" }));
  }); vi.stubGlobal("fetch", fetcher); mount(<RuleForm />);
  const field = await screen.findByLabelText("Reemplazar destinatarios (IDs separados por coma)");
  await waitFor(() => expect(field).toHaveValue(`${one}, ${two}`));
  expect(fetcher.mock.calls.some(([url]) => url.includes("cursor=opaque%2B1"))).toBe(true);
});
it("impide editar si falla la carga de destinatarios", async () => { setup("admin", "error"); mount(<RuleForm />); expect(await screen.findByRole("alert")).toHaveTextContent("Reintentar"); expect(screen.queryByRole("button", { name: "Guardar" })).not.toBeInTheDocument(); });
it("solicita la siguiente página de contactos vinculados", async () => {
  const fetcher = vi.fn((url: string) => Promise.resolve(response(url.includes("auth/me") ? { user: { role: "viewer" } } : url.includes("cursor=") ? { items: [], next_cursor: null } : { items: [contact], next_cursor: "cursor+1" })));
  vi.stubGlobal("fetch", fetcher); mount(<CustomerContacts customerId="c" />);
  fireEvent.click(await screen.findByRole("button", { name: "Siguiente" }));
  await waitFor(() => expect(fetcher.mock.calls.some(([url]) => url.includes("cursor=cursor%2B1"))).toBe(true));
});
