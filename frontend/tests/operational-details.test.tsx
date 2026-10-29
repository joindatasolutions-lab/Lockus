import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { CustomerDetailPage } from "@/features/customers/CustomerDetailPage";
import { ContactDetailPage } from "@/features/contacts/ContactDetailPage";
import { UnitDetailPage } from "@/features/units/UnitDetailPage";
import type { ReactNode } from "react";
function json(value: unknown, status = 200) { return new Response(JSON.stringify(value), { status }); }
function mount(page: ReactNode) { const client = new QueryClient({ defaultOptions: { queries: { retry: false } } }); return render(<QueryClientProvider client={client}><MemoryRouter initialEntries={["/item/test-id"]}><Routes><Route path="/item/:id" element={page} /></Routes></MemoryRouter></QueryClientProvider>); }
function fetchMock(role: string, state: "pending" | "empty" | "error") { vi.stubGlobal("fetch", vi.fn((url: string, _init?: RequestInit) => { void _init; if (url.includes("/auth/me")) return Promise.resolve(json({ user: { role } })); if (state === "pending") return new Promise(() => {}); if (state === "error") return Promise.resolve(json({}, 500)); if (url.includes("/summary")) return Promise.resolve(json({ contacts: 0, units: 0, usage: [] })); if (url.includes("/assignments") || url.includes("/consents") || url.includes("/access-grants") || url.includes("/units?")) return Promise.resolve(json({ items: [], next_cursor: null })); if (url.includes("/contacts/")) return Promise.resolve(json({ id: "test-id", full_name: "Ana", phone_e164: "+5215512345678", status: "active" })); return Promise.resolve(json({ id: "test-id", name: "Ejemplo", status: "active" })); })); }
afterEach(() => { vi.unstubAllGlobals(); document.cookie = "lockus_csrf=; Max-Age=0"; });
describe("detalles", () => {
  for (const [name, page, empty] of [["cliente", <CustomerDetailPage />, "Aún no hay unidades asignadas."], ["unidad", <UnitDetailPage />, "Aún no hay asignaciones. Asigna la unidad a un cliente."], ["contacto", <ContactDetailPage />, "Aún no hay consentimientos. Registra la decisión del contacto."]] as const) {
    it(`${name}: carga`, () => { fetchMock("admin", "pending"); mount(page); expect(screen.getByRole("status")).toBeInTheDocument(); });
    it(`${name}: vacío`, async () => { fetchMock("admin", "empty"); mount(page); expect(await screen.findByText(empty, { exact: false })).toBeInTheDocument(); });
    it(`${name}: error`, async () => { fetchMock("admin", "error"); mount(page); expect(await screen.findByRole("alert")).toHaveTextContent("Reintentar"); });
  }
  it("viewer ve el teléfono oculto y no ve acciones privadas", async () => { fetchMock("viewer", "empty"); mount(<ContactDetailPage />); expect(await screen.findByText("+52xxxxxxx5678")).toBeInTheDocument(); expect(screen.queryByText("Registrar decisión")).not.toBeInTheDocument(); expect(screen.queryByText("Otorgar acceso")).not.toBeInTheDocument(); });
  it("operator ve el teléfono completo pero no administra accesos", async () => { fetchMock("operator", "empty"); mount(<ContactDetailPage />); expect(await screen.findByText("+5215512345678")).toBeInTheDocument(); expect(screen.queryByText("Otorgar acceso")).not.toBeInTheDocument(); });
  it("valida la asignación sin enviar", async () => { fetchMock("admin", "empty"); mount(<UnitDetailPage />); fireEvent.change(await screen.findByLabelText("ID del cliente"), { target: { value: "inválido" } }); fireEvent.click(screen.getByRole("button", { name: "Asignar" })); expect(await screen.findByText("Escribe un ID de cliente válido.")).toBeInTheDocument(); expect(vi.mocked(fetch).mock.calls.every(call => (call[1] as RequestInit | undefined)?.method !== "POST")).toBe(true); });
  it("registra consentimiento con CSRF", async () => { document.cookie = "lockus_csrf=prueba"; fetchMock("admin", "empty"); mount(<ContactDetailPage />); fireEvent.click(await screen.findByRole("button", { name: "Registrar" })); await waitFor(() => expect(vi.mocked(fetch).mock.calls.some(call => (call[1] as RequestInit | undefined)?.method === "POST")).toBe(true)); const call = vi.mocked(fetch).mock.calls.find(item => (item[1] as RequestInit | undefined)?.method === "POST"); expect(new Headers((call?.[1] as RequestInit).headers).get("X-CSRF-Token")).toBe("prueba"); });
});

