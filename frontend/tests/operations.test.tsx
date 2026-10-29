import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { CustomersPage } from "@/features/customers/CustomersPage";
import { UnitsPage } from "@/features/units/UnitsPage";
import { ContactsPage } from "@/features/contacts/ContactsPage";
import { ContactForm } from "@/features/contacts/ContactForm";
import { MaskedPhone } from "@/components/MaskedPhone";
import type { ReactNode } from "react";
function mount(page: ReactNode) { const client = new QueryClient({ defaultOptions: { queries: { retry: false } } }); return render(<QueryClientProvider client={client}><MemoryRouter>{page}</MemoryRouter></QueryClientProvider>); }
afterEach(() => { vi.unstubAllGlobals(); document.cookie = "lockus_csrf=; Max-Age=0"; });
describe("listas operativas", () => {
  for (const [name, page, empty] of [["clientes", <CustomersPage />, "Aún no hay clientes."], ["unidades", <UnitsPage />, "Aún no hay unidades. Revisa tus integraciones."], ["contactos", <ContactsPage />, "Aún no hay contactos."]] as const) {
    it(`${name}: muestra carga`, () => { vi.stubGlobal("fetch", vi.fn(() => new Promise(() => {}))); mount(page); expect(screen.getByRole("status")).toBeInTheDocument(); });
    it(`${name}: muestra vacío`, async () => { vi.stubGlobal("fetch", vi.fn().mockImplementation((url: string) => Promise.resolve(new Response(JSON.stringify(url.includes("/auth/me") ? { user: { role: "viewer" } } : { items: [], next_cursor: null }), { status: 200 })))); mount(page); expect(await screen.findByText(empty)).toBeInTheDocument(); });
    it(`${name}: muestra error y reintento`, async () => { vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response("{}", { status: 500 }))); mount(page); expect(await screen.findByRole("alert")).toHaveTextContent("Reintentar"); });
  }
  it("solicita el cursor siguiente", async () => { const fetcher = vi.fn().mockImplementation((url: string) => Promise.resolve(new Response(JSON.stringify(url.includes("/auth/me") ? { user: { role: "admin" } } : url.includes("cursor=") ? { items: [], next_cursor: null } : { items: [{ id: "1", name: "Cliente", status: "active" }], next_cursor: "cursor+1" }), { status: 200 }))); vi.stubGlobal("fetch", fetcher); mount(<CustomersPage />); fireEvent.click(await screen.findByRole("button", { name: "Siguiente" })); await waitFor(() => expect(fetcher).toHaveBeenCalledWith(expect.stringContaining("cursor=cursor%2B1"), expect.anything())); });
});
describe("contactos", () => {
  it("enmascara para viewer y muestra el número a admin", () => { const { rerender } = render(<MaskedPhone phone="+5215512345678" role="viewer" />); expect(screen.getByText("+52xxxxxxx5678")).toBeInTheDocument(); rerender(<MaskedPhone phone="+5215512345678" role="admin" />); expect(screen.getByText("+5215512345678")).toBeInTheDocument(); });
  it("valida E.164 sin enviar", async () => { const fetcher = vi.fn(); vi.stubGlobal("fetch", fetcher); mount(<ContactForm />); fireEvent.change(screen.getByLabelText("Nombre"), { target: { value: "Ana" } }); fireEvent.change(screen.getByLabelText("Teléfono"), { target: { value: "5512345678" } }); fireEvent.click(screen.getByRole("button", { name: "Guardar" })); expect(await screen.findByText("Teléfono inválido (formato E.164, ej. +5215512345678)")).toBeInTheDocument(); expect(fetcher).not.toHaveBeenCalled(); });
  it("envía CSRF al guardar", async () => { document.cookie = "lockus_csrf=prueba"; const fetcher = vi.fn().mockResolvedValue(new Response("{}", { status: 201 })); vi.stubGlobal("fetch", fetcher); mount(<ContactForm />); fireEvent.change(screen.getByLabelText("Nombre"), { target: { value: "Ana" } }); fireEvent.change(screen.getByLabelText("Teléfono"), { target: { value: "+5215512345678" } }); fireEvent.click(screen.getByRole("button", { name: "Guardar" })); await waitFor(() => expect(fetcher).toHaveBeenCalled()); const init = fetcher.mock.calls[0]?.[1] as RequestInit; expect(new Headers(init.headers).get("X-CSRF-Token")).toBe("prueba"); });
});

