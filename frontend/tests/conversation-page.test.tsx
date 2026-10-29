import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, expect, it, vi } from "vitest";
import { ConversationPage } from "@/features/messages/ConversationPage";
function mount() { const client = new QueryClient({ defaultOptions: { queries: { retry: false } } }); render(<QueryClientProvider client={client}><MemoryRouter initialEntries={["/conversaciones/abc"]}><Routes><Route path="/conversaciones/:id" element={<ConversationPage />} /></Routes></MemoryRouter></QueryClientProvider>); }
function setup(state: "pending" | "empty" | "error") { vi.stubGlobal("fetch", vi.fn((url: string) => { if (url.includes("auth/me")) return Promise.resolve(new Response(JSON.stringify({ user: { role: "admin" } }), { status: 200 })); if (state === "pending") return new Promise(() => {}); return Promise.resolve(new Response(JSON.stringify(state === "empty" ? { items: [], next_cursor: null } : {}), { status: state === "empty" ? 200 : 500 })); })); }
afterEach(() => vi.unstubAllGlobals());
it("historial: carga", async () => { setup("pending"); mount(); expect(await screen.findByRole("status")).toBeInTheDocument(); });
it("historial: vacío", async () => { setup("empty"); mount(); expect(await screen.findByText("Aún no hay mensajes en esta conversación.")).toBeInTheDocument(); });
it("historial: error", async () => { setup("error"); mount(); expect(await screen.findByRole("alert")).toHaveTextContent("Reintentar"); });
