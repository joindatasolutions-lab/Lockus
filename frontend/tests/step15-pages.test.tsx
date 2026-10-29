import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { UsagePage } from "@/features/usage/UsagePage";
import { UsersPage } from "@/features/users/UsersPage";
import { GrantBanner } from "@/features/break-glass/GrantBanner";
import type { ReactNode } from "react";
function mount(element: ReactNode) { const client = new QueryClient({ defaultOptions: { queries: { retry: false } } }); return render(<QueryClientProvider client={client}><MemoryRouter>{element}</MemoryRouter></QueryClientProvider>); }
afterEach(() => vi.unstubAllGlobals());
describe("consumo y administración", () => {
  it("muestra el estado vacío de consumo", async () => { vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify({ items: [], next_cursor: null })))); mount(<UsagePage />); expect(await screen.findByText("Aún no hay clientes para consultar.")).toBeInTheDocument(); });
  it("permite reintentar el error de usuarios", async () => { vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response("{}", { status: 500 }))); mount(<UsersPage />); expect(await screen.findByRole("alert")).toHaveTextContent("Reintentar"); });
  it("muestra el vencimiento de un acceso activo", async () => { vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify([{ id: "g", tenant_id: "org", expires_at: "2999-01-01T00:00:00Z", revoked_at: null }])))); mount(<GrantBanner enabled />); expect(await screen.findByLabelText("Acceso temporal activo")).toHaveTextContent("org"); });
});
