import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, expect, it, vi } from "vitest";
import type { ReactNode } from "react";
import { AuditPage } from "@/features/audit/AuditPage";
import { HealthPage } from "@/features/platform/HealthPage";
import { GrantBanner } from "@/features/break-glass/GrantBanner";
function mount(element: ReactNode) { return render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter>{element}</MemoryRouter></QueryClientProvider>); }
afterEach(() => vi.unstubAllGlobals());
it("muestra el estado vacío de auditoría", async () => { vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify({ items: [], next_cursor: null })))); mount(<AuditPage />); expect(await screen.findByText("Aún no hay registros de auditoría.")).toBeInTheDocument(); });
it("muestra error y reintento de salud", async () => { vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response("{}", { status: 500 }))); mount(<HealthPage />); expect(await screen.findByRole("alert")).toHaveTextContent("Reintentar"); });
it("encuentra un permiso activo en una página posterior", async () => { vi.stubGlobal("fetch", vi.fn().mockResolvedValueOnce(new Response("[]", { headers: { "X-Next-Cursor": "page2" } })).mockResolvedValueOnce(new Response(JSON.stringify([{ id: "g", tenant_id: "org", expires_at: "2999-01-01T00:00:00Z", revoked_at: null }])))); mount(<GrantBanner enabled />); expect(await screen.findByLabelText("Acceso temporal activo")).toHaveTextContent("org"); expect(vi.mocked(fetch)).toHaveBeenCalledTimes(2); });
