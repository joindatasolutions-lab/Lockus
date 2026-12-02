import { useState } from "react";
import type { ReactNode } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, expect, it, vi } from "vitest";
import { CustomerSelector } from "@/features/customers/CustomerSelector";
import { UnitsPage } from "@/features/units/UnitsPage";
import { UnitDetailPage } from "@/features/units/UnitDetailPage";

const customerId = "11111111-1111-4111-8111-111111111111";
const units = [{ id: "u1", name: "Camión Norte", status: "active", current_customer: { id: customerId, name: "Transportes Sol" } },
  { id: "u2", name: "Camión Sur", status: "active", current_customer: null }];
function json(data: unknown, status = 200) { return new Response(JSON.stringify(data), { status }); }
function mount(element: ReactNode) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(<QueryClientProvider client={client}><MemoryRouter initialEntries={["/unidades/u1"]}>
    <Routes><Route path="/unidades/:id" element={element} /></Routes>
  </MemoryRouter></QueryClientProvider>);
}
function SelectorExample() {
  const [id, setId] = useState("");
  return <><CustomerSelector value={id} onChange={setId} /><span aria-label="Cliente elegido">{id}</span></>;
}
function setup(role = "admin", bulkStatus = 200) {
  const fetcher = vi.fn((url: string, init?: RequestInit) => {
    if (url.includes("/auth/me")) return Promise.resolve(json({ user: { role } }));
    if (url.includes("/customers?")) return Promise.resolve(json({ items: [{ id: customerId, name: "Transportes Sol" }], next_cursor: null }));
    if (url.includes("/unit-assignments")) return Promise.resolve(json({ assigned: [{ unit_id: "u2", assignment_id: "a2" }], skipped: [{ unit_id: "u1", code: "overlaps_existing_assignment" }] }, bulkStatus));
    if (init?.method === "POST") return Promise.resolve(json({}));
    if (url.includes("/assignments?")) return Promise.resolve(json({ items: [{ id: "a1", customer_id: customerId, customer_name: "Transportes Sol", valid_from: "2026-11-01T12:00:00Z", valid_to: null }], next_cursor: null }));
    if (url.includes("/units?")) return Promise.resolve(json({ items: units, next_cursor: null }));
    return Promise.resolve(json(units[0]));
  });
  vi.stubGlobal("fetch", fetcher);
  document.cookie = "lockus_csrf=prueba";
  return fetcher;
}
afterEach(() => { vi.unstubAllGlobals(); document.cookie = "lockus_csrf=; Max-Age=0"; });

it("busca clientes con search y devuelve el id de la opción elegida", async () => {
  const fetcher = setup(); mount(<SelectorExample />);
  await screen.findByRole("option", { name: "Transportes Sol" });
  fireEvent.change(screen.getByLabelText("Buscar cliente"), { target: { value: "Sol" } });
  await waitFor(() => expect(fetcher).toHaveBeenCalledWith(expect.stringContaining("search=Sol"), expect.anything()));
  fireEvent.change(screen.getByRole("listbox", { name: "Cliente" }), { target: { value: customerId } });
  expect(screen.getByLabelText("Cliente elegido")).toHaveTextContent(customerId);
});

it("selector: carga accesible", () => {
  vi.stubGlobal("fetch", vi.fn(() => new Promise(() => {}))); mount(<SelectorExample />);
  expect(screen.getByRole("status")).toHaveTextContent("Cargando clientes");
});

it("selector: búsqueda vacía", async () => {
  vi.stubGlobal("fetch", vi.fn(() => Promise.resolve(json({ items: [], next_cursor: null }))));
  mount(<SelectorExample />);
  expect(await screen.findByText("No hay clientes que coincidan con la búsqueda.")).toBeInTheDocument();
});

it("selector: error permite reintentar", async () => {
  const fetcher = vi.fn().mockResolvedValueOnce(json({}, 500)).mockImplementation(() => Promise.resolve(json({ items: [{ id: customerId, name: "Transportes Sol" }], next_cursor: null })));
  vi.stubGlobal("fetch", fetcher); mount(<SelectorExample />);
  expect(await screen.findByRole("alert")).toHaveTextContent("Reintentar");
  fireEvent.click(screen.getByRole("button", { name: "Reintentar" }));
  expect(await screen.findByRole("option", { name: "Transportes Sol" })).toBeInTheDocument();
});

it("selector permite cargar más clientes", async () => {
  const fetcher = vi.fn((url: string) => Promise.resolve(json(url.includes("cursor=") ?
    { items: [{ id: "second", name: "Segundo cliente" }], next_cursor: null } :
    { items: [{ id: customerId, name: "Transportes Sol" }], next_cursor: "next+1" })));
  vi.stubGlobal("fetch", fetcher); mount(<SelectorExample />);
  fireEvent.click(await screen.findByRole("button", { name: "Más clientes" }));
  expect(await screen.findByRole("option", { name: "Segundo cliente" })).toBeInTheDocument();
  expect(screen.getByRole("option", { name: "Transportes Sol" })).toBeInTheDocument();
  expect(fetcher).toHaveBeenCalledWith(expect.stringContaining("cursor=next%2B1"), expect.anything());
});

it("selecciona filas, envía el lote con CSRF y presenta las omitidas en español", async () => {
  const fetcher = setup(); mount(<UnitsPage />);
  const first = await screen.findByRole("checkbox", { name: "Seleccionar Camión Norte" });
  const all = screen.getByRole("checkbox", { name: "Seleccionar las de esta página" });
  fireEvent.click(first); expect(all).toBePartiallyChecked();
  fireEvent.click(all); expect(screen.getByRole("checkbox", { name: "Seleccionar Camión Sur" })).toBeChecked();
  const opener = screen.getByRole("button", { name: "Asignar seleccionadas a un cliente" });
  opener.focus(); fireEvent.click(opener);
  const dialog = await screen.findByRole("dialog");
  expect(dialog).toHaveTextContent("2 unidades seleccionadas");
  expect(dialog.contains(document.activeElement)).toBe(true);
  const confirm = within(dialog).getByRole("button", { name: "Confirmar" });
  confirm.focus(); fireEvent.keyDown(dialog, { key: "Tab" });
  expect(within(dialog).getByLabelText("Buscar cliente")).toHaveFocus();
  fireEvent.keyDown(dialog, { key: "Tab", shiftKey: true }); expect(confirm).toHaveFocus();
  await screen.findByRole("option", { name: "Transportes Sol" });
  fireEvent.change(within(dialog).getByLabelText("Cliente"), { target: { value: customerId } });
  fireEvent.click(within(dialog).getByRole("button", { name: "Confirmar" }));
  expect(await screen.findByText("Se asignaron 1 unidades. Se omitieron 1.")).toBeInTheDocument();
  expect(screen.getByRole("list", { name: "Unidades omitidas" })).toHaveTextContent("Camión Norte: Ya tiene una asignación que se solapa con la nueva");
  const call = fetcher.mock.calls.find(([url]) => url.includes("/unit-assignments"));
  expect(call?.[0]).toBe(`/api/v1/customers/${customerId}/unit-assignments`);
  expect(JSON.parse(String(call?.[1]?.body))).toEqual({ unit_ids: ["u1", "u2"] });
  expect(new Headers(call?.[1]?.headers).get("X-CSRF-Token")).toBe("prueba");
  expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
});

it("limpia selección al cambiar filtros y envía search y unassigned", async () => {
  const fetcher = setup(); mount(<UnitsPage />);
  fireEvent.click(await screen.findByRole("checkbox", { name: "Seleccionar las de esta página" }));
  fireEvent.change(screen.getByLabelText("Buscar por nombre"), { target: { value: "Norte" } });
  fireEvent.click(screen.getByRole("checkbox", { name: "Solo sin asignar" }));
  await waitFor(() => expect(fetcher).toHaveBeenCalledWith(expect.stringMatching(/search=Norte.*unassigned=true/), expect.anything()));
  expect(screen.getByRole("button", { name: "Asignar seleccionadas a un cliente" })).toBeDisabled();
});

it("viewer ve el cliente actual y no ve selección ni acción masiva", async () => {
  setup("viewer"); mount(<UnitsPage />);
  expect(await screen.findByText("Transportes Sol")).toBeInTheDocument();
  expect(screen.getByText("Sin asignar")).toBeInTheDocument();
  expect(screen.queryByRole("checkbox", { name: "Seleccionar Camión Norte" })).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Asignar seleccionadas a un cliente" })).not.toBeInTheDocument();
});

it("el diálogo valida cliente y permite cancelar con Escape", async () => {
  const fetcher = setup(); mount(<UnitsPage />);
  fireEvent.click(await screen.findByRole("checkbox", { name: "Seleccionar Camión Norte" }));
  fireEvent.click(screen.getByRole("button", { name: "Asignar seleccionadas a un cliente" }));
  fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Confirmar" }));
  expect(await screen.findByText("Selecciona un cliente.")).toBeInTheDocument();
  expect(fetcher.mock.calls.some(([url]) => url.includes("/unit-assignments"))).toBe(false);
  fireEvent.keyDown(screen.getByRole("dialog"), { key: "Escape" });
  expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
});

it("detalle muestra el nombre del cliente en la tabla", async () => {
  setup(); mount(<UnitDetailPage />);
  const table = await screen.findByRole("table");
  expect(table).toHaveTextContent("Transportes Sol");
  expect(table).not.toHaveTextContent(customerId);
  expect(screen.queryByLabelText("ID del cliente")).not.toBeInTheDocument();
});

it("el lote fallido conserva el cliente y permite reintentar", async () => {
  const fetcher = setup("admin", 500); mount(<UnitsPage />);
  fireEvent.click(await screen.findByRole("checkbox", { name: "Seleccionar Camión Norte" }));
  fireEvent.click(screen.getByRole("button", { name: "Asignar seleccionadas a un cliente" }));
  await screen.findByRole("option", { name: "Transportes Sol" });
  fireEvent.change(screen.getByLabelText("Cliente"), { target: { value: customerId } });
  fireEvent.click(screen.getByRole("button", { name: "Confirmar" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("Reintentar");
  expect(screen.getByLabelText("Cliente")).toHaveValue(customerId);
  fireEvent.click(screen.getByRole("button", { name: "Reintentar" }));
  await waitFor(() => expect(fetcher.mock.calls.filter(([url]) => url.includes("/unit-assignments"))).toHaveLength(2));
});
