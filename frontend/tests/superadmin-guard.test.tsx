import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, expect, it, vi } from "vitest";
import { RequireAuth } from "@/app/guard";
afterEach(() => vi.unstubAllGlobals());
it("niega el acceso cuando un admin intenta abrir costos", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify({ user: { role: "admin", must_change_password: false } }))));
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(<QueryClientProvider client={client}><MemoryRouter initialEntries={["/plataforma/costos"]}><Routes><Route element={<RequireAuth />}><Route path="/" element={<p>Resumen</p>} /><Route path="/plataforma/costos" element={<p>Costos privados</p>} /></Route></Routes></MemoryRouter></QueryClientProvider>);
  expect(await screen.findByText("No tienes acceso a esta sección.")).toBeInTheDocument();
  expect(screen.queryByText("Costos privados")).not.toBeInTheDocument();
});
