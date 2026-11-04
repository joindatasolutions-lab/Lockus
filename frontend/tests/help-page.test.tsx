import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, expect, it, vi } from "vitest";
import { HelpPage } from "@/features/help/HelpPage";

function mount(path = "/ayuda") {
  return render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter initialEntries={[path]}><HelpPage /></MemoryRouter></QueryClientProvider>);
}
function submit(value: string) {
  fireEvent.change(screen.getByRole("searchbox"), { target: { value } });
  fireEvent.click(screen.getByRole("button", { name: "Buscar" }));
}
afterEach(() => vi.unstubAllGlobals());

it("espera una consulta y rechaza consultas vacías o demasiado largas", async () => {
  const fetchMock = vi.fn(); vi.stubGlobal("fetch", fetchMock); mount();
  expect(screen.getByText("Escribe una consulta para encontrar artículos de ayuda.")).toBeInTheDocument();
  submit("   ");
  expect(await screen.findByRole("alert")).toHaveTextContent("Escribe lo que quieres buscar.");
  expect(screen.getByRole("searchbox")).toHaveFocus();
  submit("x".repeat(301));
  expect(await screen.findByRole("alert")).toHaveTextContent("Usa hasta 300 caracteres.");
  expect(fetchMock).not.toHaveBeenCalled();
});

it("busca la consulta recortada y muestra el extracto y la fuente como texto", async () => {
  const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify({ items: [{ titulo: "Artículo sintético", extracto: "Extracto de prueba.", fuente: "javascript:alert(1)" }] })));
  vi.stubGlobal("fetch", fetchMock); mount(); submit("  prueba & guía  ");
  expect(await screen.findByRole("heading", { name: "Artículo sintético" })).toBeInTheDocument();
  expect(screen.getByText("Extracto de prueba.")).toBeInTheDocument();
  expect(screen.getByText(/javascript:alert/)).toHaveTextContent("Fuente: javascript:alert(1)");
  expect(screen.queryByRole("link")).not.toBeInTheDocument();
  expect(fetchMock.mock.calls[0]?.[0]).toBe(`/api/v1/help?${new URLSearchParams({ q: "prueba & guía" })}`);
});

it("muestra la carga y luego el estado sin resultados desde una URL compartida", async () => {
  let resolveResponse!: (response: Response) => void;
  vi.stubGlobal("fetch", vi.fn().mockImplementation(() => new Promise<Response>(resolve => { resolveResponse = resolve; })));
  mount("/ayuda?q=sintético");
  expect(screen.getByRole("status")).toHaveTextContent("Buscando artículos…");
  expect(screen.getByRole("button", { name: "Buscando…" })).toBeDisabled();
  resolveResponse(new Response(JSON.stringify({ items: [] })));
  expect(await screen.findByText(/No encontramos artículos/)).toBeInTheDocument();
  expect(screen.getByRole("searchbox")).toHaveValue("sintético");
});

it("permite reintentar tras un error", async () => {
  const fetchMock = vi.fn().mockResolvedValueOnce(new Response("{}", { status: 500 })).mockResolvedValueOnce(new Response(JSON.stringify({ items: [] })));
  vi.stubGlobal("fetch", fetchMock); mount("/ayuda?q=prueba");
  expect(await screen.findByRole("alert")).toHaveTextContent("No se pudo buscar en la ayuda.");
  fireEvent.click(screen.getByRole("button", { name: "Reintentar" }));
  expect(await screen.findByText(/No encontramos artículos/)).toBeInTheDocument();
  await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(2));
});
