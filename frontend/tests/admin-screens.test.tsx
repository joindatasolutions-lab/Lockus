import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { UsersPage } from "@/features/users/UsersPage";
import { OrganizationsPage } from "@/features/platform/OrganizationsPage";
import { IntegrationsPage } from "@/features/integrations/IntegrationsPage";
import type { ReactNode } from "react";

function mount(element: ReactNode, role: string, fail = false) {
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const path = String(input);
    if (path.endsWith("/auth/me")) return Response.json({ user: { role } });
    if (init?.method === "POST" || init?.method === "PATCH") return fail ? new Response("{}", { status: 500 }) : Response.json(path.endsWith("/tenants") ? { id: "org", name: "Acme", slug: "acme", status: "active" } : {});
    if (path.includes("wialon-users")) return Response.json({ items: [], next_cursor: null });
    if (path.includes("wialon-integrations")) return Response.json({ items: [{ id: "w", name: "GPS", base_url: "https://example.com", status: "active" }], next_cursor: null });
    if (path.endsWith("/tenants")) return Response.json([{ id: "org", name: "Acme", slug: "acme", status: "active" }]);
    return Response.json([{ id: "u", display_name: "Ana", email: "ana@example.com", role: "viewer", is_active: true }]);
  });
  vi.stubGlobal("fetch", fetchMock);
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(<QueryClientProvider client={client}><MemoryRouter>{element}</MemoryRouter></QueryClientProvider>);
  return fetchMock;
}
afterEach(() => vi.unstubAllGlobals());

describe("administración del panel", () => {
  it("lista y crea usuarios y valida sus campos", async () => {
    const fetchMock = mount(<UsersPage />, "admin");
    expect(await screen.findByText("Ana")).toBeInTheDocument(); fireEvent.click(screen.getByText("Crear usuario")); fireEvent.click(screen.getByText("Guardar"));
    expect(await screen.findByText("Usa al menos 5 caracteres.")).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Correo"), { target: { value: "nuevo@example.com" } }); fireEvent.change(screen.getByLabelText("Nombre"), { target: { value: "Nuevo" } }); fireEvent.change(screen.getByLabelText("Contraseña inicial"), { target: { value: "12345" } }); fireEvent.click(screen.getByText("Guardar"));
    await waitFor(() => expect(fetchMock).toHaveBeenCalledWith("/api/v1/users", expect.objectContaining({ method: "POST" })));
  });
  it("muestra errores del servidor y deniega usuarios sin rol", async () => {
    const view = mount(<UsersPage />, "viewer"); expect(await screen.findByText("Acceso denegado")).toBeInTheDocument(); expect(view).not.toHaveBeenCalledWith("/api/v1/users", expect.anything());
  });
  it("lista y crea una organización con su primer administrador", async () => {
    const fetchMock = mount(<OrganizationsPage />, "super_admin"); expect(await screen.findByText("Acme")).toBeInTheDocument(); fireEvent.click(screen.getByText("Crear organización")); fireEvent.click(screen.getByText("Guardar")); expect(await screen.findByText("Usa al menos 5 caracteres.")).toBeInTheDocument();
    for (const [label, value] of [["Nombre", "Acme"], ["Slug", "acme"], ["Correo", "admin@example.com"], ["Nombre del administrador", "Ana"], ["Contraseña inicial", "12345"]] as const) fireEvent.change(screen.getByLabelText(label), { target: { value } });
    fireEvent.click(screen.getByText("Guardar")); await waitFor(() => expect(fetchMock).toHaveBeenCalledWith("/api/v1/tenants/org/admins", expect.objectContaining({ method: "POST" })));
  });
  it("muestra errores al guardar usuarios", async () => {
    mount(<UsersPage />, "admin", true); await screen.findByText("Ana"); fireEvent.click(screen.getByText("Crear usuario"));
    fireEvent.change(screen.getByLabelText("Correo"), { target: { value: "nuevo@example.com" } }); fireEvent.change(screen.getByLabelText("Nombre"), { target: { value: "Nuevo" } }); fireEvent.change(screen.getByLabelText("Contraseña inicial"), { target: { value: "12345" } }); fireEvent.click(screen.getByText("Guardar"));
    expect(await screen.findByRole("alert")).toHaveTextContent("No se pudo guardar");
  });
  it("muestra errores al guardar organizaciones", async () => {
    mount(<OrganizationsPage />, "super_admin", true); await screen.findByText("Acme"); fireEvent.click(screen.getByText("Crear organización"));
    for (const [label, value] of [["Nombre", "Acme"], ["Slug", "acme"], ["Correo", "admin@example.com"], ["Nombre del administrador", "Ana"], ["Contraseña inicial", "12345"]] as const) fireEvent.change(screen.getByLabelText(label), { target: { value } });
    fireEvent.click(screen.getByText("Guardar")); expect(await screen.findByRole("alert")).toHaveTextContent("No se pudo guardar");
  });
  it("deniega organizaciones a otros roles", async () => { mount(<OrganizationsPage />, "admin"); expect(await screen.findByText("Acceso denegado")).toBeInTheDocument(); });
  it("lista y crea integraciones y valida referencias", async () => {
    const fetchMock = mount(<IntegrationsPage />, "admin"); expect(await screen.findByText("GPS")).toBeInTheDocument(); fireEvent.click(screen.getByText("Crear integración")); fireEvent.click(screen.getByText("Guardar")); expect(await screen.findByText("Revisa este campo.")).toBeInTheDocument(); fireEvent.change(screen.getByLabelText("Nombre"), { target: { value: "GPS" } }); fireEvent.click(screen.getByText("Guardar")); await waitFor(() => expect(fetchMock).toHaveBeenCalledWith("/api/v1/wialon-integrations", expect.objectContaining({ method: "POST" })));
  });
  it("muestra errores del servidor en integraciones", async () => { mount(<IntegrationsPage />, "admin", true); await screen.findByText("GPS"); fireEvent.click(screen.getByText("Crear integración")); fireEvent.change(screen.getByLabelText("Nombre"), { target: { value: "GPS" } }); fireEvent.click(screen.getByText("Guardar")); expect(await screen.findByRole("alert")).toHaveTextContent("No se pudo guardar"); });
  it("deniega integraciones a operadores", async () => { mount(<IntegrationsPage />, "operator"); expect(await screen.findByText("Acceso denegado")).toBeInTheDocument(); });
});
