import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, expect, it, vi } from "vitest";
import type { ReactNode } from "react";
import { CustomerForm } from "@/features/customers/CustomerForm";
import { LinkContactForm } from "@/features/customers/LinkContactForm";
import { UnitDetailPage } from "@/features/units/UnitDetailPage";
import { AccessPanel } from "@/features/contacts/AccessPanel";
import { RuleForm } from "@/features/rules/RuleForm";
import { TemplateForm } from "@/features/templates/TemplateForm";
import { EditorGate } from "@/app/EditorGate";
const uuid = "11111111-1111-4111-8111-111111111111";
function mount(page: ReactNode, path = "/item/test-id") { const client = new QueryClient({ defaultOptions: { queries: { retry: false } } }); render(<QueryClientProvider client={client}><MemoryRouter initialEntries={[path]}><Routes><Route path="/item/:id" element={page} /><Route path="/new" element={page} /></Routes></MemoryRouter></QueryClientProvider>); }
function setup(role = "admin") {
  const fetcher = vi.fn((url: string, init?: RequestInit) => {
    if (url.includes("auth/me")) return Promise.resolve(new Response(JSON.stringify({ user: { role } })));
    if (init?.method) return Promise.resolve(new Response(JSON.stringify({}), { status: 200 }));
    if (url.includes("/customers?")) return Promise.resolve(new Response(JSON.stringify({ items: [{ id: uuid, name: "Cliente" }], next_cursor: null })));
    if (url.includes("/assignments")) return Promise.resolve(new Response(JSON.stringify({ items: [{ id: "assignment", customer_id: uuid, valid_from: "2026-01-01", valid_to: null }], next_cursor: null })));
    if (url.includes("/access-grants")) return Promise.resolve(new Response(JSON.stringify({ items: [{ id: "grant", unit_id: uuid, revoked_at: null }], next_cursor: null })));
    if (url.includes("/templates?")) return Promise.resolve(new Response(JSON.stringify({ items: [{ id: "test-id", name: "Aviso", meta_template_name: "aviso", language: "es_MX", category: "utility", body_preview: "Hola", param_names: [] }], next_cursor: null })));
    return Promise.resolve(new Response(JSON.stringify({ id: "test-id", name: "Unidad" })));
  }); vi.stubGlobal("fetch", fetcher); document.cookie = "lockus_csrf=prueba"; return fetcher;
}
afterEach(() => { vi.unstubAllGlobals(); document.cookie = "lockus_csrf=; Max-Age=0"; });
async function csrf(fetcher: ReturnType<typeof setup>, method: string, path: string) { await waitFor(() => expect(fetcher.mock.calls.some(([url, init]) => url.includes(path) && init?.method === method)).toBe(true)); const call = fetcher.mock.calls.find(([url, init]) => url.includes(path) && init?.method === method); expect(new Headers(call?.[1]?.headers).get("X-CSRF-Token")).toBe("prueba"); }
it("valida y crea cliente con CSRF", async () => { const f = setup(); mount(<CustomerForm />, "/new"); fireEvent.click(screen.getByRole("button", { name: "Guardar" })); expect(await screen.findByText("Escribe el nombre.")).toBeInTheDocument(); fireEvent.change(screen.getByLabelText("Nombre"), { target: { value: "Cliente" } }); fireEvent.click(screen.getByRole("button", { name: "Guardar" })); await csrf(f, "POST", "/customers"); });
it("valida y vincula contacto con CSRF", async () => { const f = setup(); mount(<LinkContactForm />); const input = await screen.findByLabelText("ID de contacto"); fireEvent.change(input, { target: { value: "no" } }); fireEvent.click(screen.getByRole("button", { name: "Vincular" })); expect(await screen.findByText("Escribe un ID de contacto válido.")).toBeInTheDocument(); fireEvent.change(input, { target: { value: uuid } }); fireEvent.click(screen.getByRole("button", { name: "Vincular" })); await csrf(f, "POST", "/customers/test-id/contacts"); });
it("viewer no ve formulario de vínculo", async () => { setup("viewer"); mount(<LinkContactForm />); expect(await screen.findByRole("alert")).toHaveTextContent("No tienes permiso"); expect(screen.queryByRole("button", { name: "Vincular" })).not.toBeInTheDocument(); });
it("guardia oculta creación directa a viewer", async () => { setup("viewer"); mount(<EditorGate><CustomerForm /></EditorGate>, "/new"); expect(await screen.findByRole("alert")).toHaveTextContent("No tienes permiso"); expect(screen.queryByRole("button", { name: "Guardar" })).not.toBeInTheDocument(); });
it("asigna una unidad con CSRF", async () => { const f = setup(); mount(<UnitDetailPage />); await screen.findByRole("option", { name: "Cliente" }); fireEvent.change(screen.getByLabelText("Cliente"), { target: { value: uuid } }); fireEvent.click(screen.getByRole("button", { name: "Asignar" })); await csrf(f, "POST", "/units/test-id/assignments"); });
it("confirma cierre de asignación con CSRF", async () => { const f = setup(); mount(<UnitDetailPage />); fireEvent.click(await screen.findByRole("button", { name: "Cerrar asignación" })); expect(f.mock.calls.some(([url]) => url.includes("/assignments/assignment/close"))).toBe(false); fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Confirmar" })); await csrf(f, "POST", "/assignments/assignment/close"); });
it("valida y otorga acceso con CSRF", async () => { const f = setup(); mount(<AccessPanel id={uuid} />); const input = screen.getByLabelText("ID de unidad"); fireEvent.change(input, { target: { value: "no" } }); fireEvent.click(screen.getByRole("button", { name: "Otorgar" })); expect(await screen.findByText("Escribe un ID de unidad válido.")).toBeInTheDocument(); fireEvent.change(input, { target: { value: uuid } }); fireEvent.click(screen.getByRole("button", { name: "Otorgar" })); await csrf(f, "POST", "/access-grants"); });
it("confirma revocación con CSRF", async () => { const f = setup(); mount(<AccessPanel id={uuid} />); fireEvent.click(await screen.findByRole("button", { name: "Revocar" })); fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Confirmar" })); await csrf(f, "POST", "/access-grants/grant/revoke"); });
it("crea regla con CSRF", async () => { const f = setup(); mount(<RuleForm />, "/new"); fireEvent.change(await screen.findByLabelText("Nombre"), { target: { value: "Regla" } }); fireEvent.change(screen.getByLabelText("Tipo de evento"), { target: { value: "alarm" } }); fireEvent.change(screen.getByLabelText("ID de cliente"), { target: { value: uuid } }); fireEvent.change(screen.getByLabelText("ID de plantilla aprobada"), { target: { value: uuid } }); fireEvent.click(screen.getByRole("button", { name: "Guardar" })); await csrf(f, "POST", "/rules"); });
it("edita plantilla con CSRF", async () => { const f = setup(); mount(<TemplateForm />); const name = await screen.findByLabelText("Nombre"); await waitFor(() => expect(name).toHaveValue("Aviso")); fireEvent.change(name, { target: { value: "Aviso editado" } }); fireEvent.click(screen.getByRole("button", { name: "Guardar" })); await csrf(f, "PATCH", "/templates/test-id"); });
it("viewer no ve las acciones de asignación", async () => { setup("viewer"); mount(<UnitDetailPage />); expect(await screen.findByText("Unidad")).toBeInTheDocument(); expect(screen.queryByRole("button", { name: "Asignar" })).not.toBeInTheDocument(); expect(screen.queryByRole("button", { name: "Cerrar asignación" })).not.toBeInTheDocument(); });
it("viewer no puede editar una plantilla", async () => { setup("viewer"); mount(<TemplateForm />); expect(await screen.findByRole("alert")).toHaveTextContent("No tienes permiso"); expect(screen.queryByRole("button", { name: "Guardar" })).not.toBeInTheDocument(); });
