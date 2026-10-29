import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, expect, it, vi } from "vitest";
import { MessagesPage } from "@/features/messages/MessagesPage";
function mount(role: string) { vi.stubGlobal("fetch", vi.fn((url: string) => Promise.resolve(new Response(JSON.stringify(url.includes("auth/me") ? { user: { role } } : { items: [{ id: "1", phone_e164: "+5215512345678", status: "sent", kind: "text", created_at: "2026-01-01", body_rendered: "contenido privado" }], next_cursor: null }), { status: 200 })))); const client = new QueryClient({ defaultOptions: { queries: { retry: false } } }); render(<QueryClientProvider client={client}><MemoryRouter><MessagesPage /></MemoryRouter></QueryClientProvider>); }
afterEach(() => vi.unstubAllGlobals());
// La pantalla se redibuja al llegar el rol: se espera la aserción completa, no un nodo que React puede reemplazar.
it("viewer ve teléfono enmascarado y no ve el cuerpo", async () => { mount("viewer"); await waitFor(() => expect(screen.getByText("+52xxxxxxx5678")).toBeInTheDocument()); expect(screen.queryByText("contenido privado")).not.toBeInTheDocument(); });
it("admin ve teléfono y contenido", async () => { mount("admin"); await waitFor(() => { expect(screen.getByText("+5215512345678")).toBeInTheDocument(); expect(screen.getByText("contenido privado")).toBeInTheDocument(); }); });
