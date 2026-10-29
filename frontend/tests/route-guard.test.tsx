import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { describe, expect, it, vi } from "vitest";
import { RequireAuth } from "@/app/guard";
function Location() { return <span>{useLocation().pathname + useLocation().search}</span>; }
function mount() { const client = new QueryClient({ defaultOptions: { queries: { retry: false } } }); return render(<QueryClientProvider client={client}><MemoryRouter initialEntries={["/clientes"]}><Routes><Route path="/login" element={<Location />} /><Route element={<RequireAuth />}><Route path="/clientes" element={<p>Panel</p>} /></Route></Routes></MemoryRouter></QueryClientProvider>); }
describe("guardia", () => {
  it("redirige sin sesión", async () => { vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify({ detail: "No autorizado" }), { status: 401 }))); mount(); await waitFor(() => expect(screen.getByText("/login?next=%2Fclientes")).toBeInTheDocument()); vi.unstubAllGlobals(); });
  it("muestra el panel con sesión", async () => { vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify({ user: { role: "admin", must_change_password: false } }), { status: 200 }))); mount(); expect(await screen.findByText("Panel")).toBeInTheDocument(); vi.unstubAllGlobals(); });
});
