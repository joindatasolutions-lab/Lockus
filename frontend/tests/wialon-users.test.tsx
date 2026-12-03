import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { WialonUsers } from "@/features/integrations/WialonUsers";

const customerId = "11111111-1111-4111-8111-111111111111";
const user = { id: "user-id", external_id: "20", account_external_id: "1", name: "Usuario de prueba" };

afterEach(() => {
  vi.unstubAllGlobals();
  document.cookie = "lockus_csrf=; Max-Age=0";
});

it("asocia un usuario pendiente a un cliente y permite quitar la asociación", async () => {
  let customer: string | null = null;
  const fetcher = vi.fn((url: string, init?: RequestInit) => {
    const json = (data: unknown) => Promise.resolve(Response.json(data));
    if (url.includes("/customers?")) {
      return json({ items: [{ id: customerId, name: "Traslados Sol" }], next_cursor: null });
    }
    if (init?.method === "PATCH") {
      customer = JSON.parse(String(init.body)).customer_id;
      return json({ ...user, customer_id: customer });
    }
    return json({ items: [{ ...user, customer_id: customer, last_rejection_reason: "varios_clientes" }], next_cursor: null });
  });
  vi.stubGlobal("fetch", fetcher);
  document.cookie = "lockus_csrf=prueba";
  render(<QueryClientProvider client={new QueryClient()}><WialonUsers /></QueryClientProvider>);
  expect(await screen.findByText("Sin asociación manual")).toBeInTheDocument();
  expect(screen.queryByText("Ve unidades de varios clientes")).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "Asociar cliente" }));
  await screen.findByRole("option", { name: "Traslados Sol" });
  fireEvent.change(screen.getByRole("listbox", { name: "Cliente" }), { target: { value: customerId } });
  fireEvent.click(screen.getByRole("button", { name: "Guardar asociación" }));
  const remove = await screen.findByRole("button", { name: "Quitar asociación" });
  await waitFor(() => expect(remove).toBeEnabled());
  fireEvent.click(remove);
  expect(await screen.findByText("Sin asociación manual")).toBeInTheDocument();
  expect(screen.queryByText("Ve unidades de varios clientes")).toBeNull();
  expect(fetcher.mock.calls.filter(([, init]) => init?.method === "PATCH").map(([, init]) => init?.body))
    .toEqual([JSON.stringify({ customer_id: customerId }), JSON.stringify({ customer_id: null })]);
});
