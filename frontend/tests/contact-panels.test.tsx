import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ConsentPanel } from "@/features/contacts/ConsentPanel";
import { AccessPanel } from "@/features/contacts/AccessPanel";
import type { ReactNode } from "react";
function mount(page: ReactNode) { const client = new QueryClient({ defaultOptions: { queries: { retry: false } } }); render(<QueryClientProvider client={client}><MemoryRouter>{page}</MemoryRouter></QueryClientProvider>); }
function setup(state: "pending" | "empty" | "error") { const fetcher = vi.fn((url: string, init?: RequestInit) => { void url; if (init?.method) return Promise.resolve(new Response("{}", { status: 200 })); if (state === "pending") return new Promise<Response>(() => {}); return Promise.resolve(new Response(JSON.stringify(state === "empty" ? { items: [], next_cursor: null } : {}), { status: state === "empty" ? 200 : 500 })); }); vi.stubGlobal("fetch", fetcher); return fetcher; }
afterEach(() => vi.unstubAllGlobals());
describe("historiales de contacto", () => {
  for (const [name, page, empty] of [["consentimientos", <ConsentPanel id="c" />, "Aún no hay consentimientos."], ["accesos", <AccessPanel id="c" />, "Aún no hay accesos."]] as const) {
    it(`${name}: carga`, () => { setup("pending"); mount(page); expect(screen.getByRole("status")).toBeInTheDocument(); });
    it(`${name}: vacío`, async () => { setup("empty"); mount(page); expect(await screen.findByText(empty, { exact: false })).toBeInTheDocument(); });
    it(`${name}: error y reintento`, async () => { const fetcher = setup("error"); mount(page); fireEvent.click(await screen.findByRole("button", { name: "Reintentar" })); await waitFor(() => expect(fetcher.mock.calls.length).toBeGreaterThanOrEqual(2)); });
  }
  it("valida la evidencia antes de registrar", async () => { const fetcher = setup("empty"); mount(<ConsentPanel id="c" />); fireEvent.change(screen.getByLabelText("Evidencia"), { target: { value: "x".repeat(2001) } }); fireEvent.click(screen.getByRole("button", { name: "Registrar" })); expect(await screen.findByText("Revisa la evidencia.")).toBeInTheDocument(); expect(fetcher.mock.calls.every(([, init]) => !init?.method)).toBe(true); });
});
