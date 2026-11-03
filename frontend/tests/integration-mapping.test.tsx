import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { IntegrationForm } from "@/features/integrations/IntegrationForm";

afterEach(() => vi.unstubAllGlobals());
it("valida y envía el mapeo", async () => {
  const fetchMock = vi.fn().mockResolvedValue(new Response("{}", { status: 200 }));
  vi.stubGlobal("fetch", fetchMock);
  render(<IntegrationForm onDone={vi.fn()} />);
  fireEvent.change(screen.getByLabelText("Nombre"), { target: { value: "Prueba" } });
  const editor = screen.getByLabelText("Mapeo de campos");
  fireEvent.change(editor, { target: { value: '{"unknown":"x"}' } });
  fireEvent.click(screen.getByRole("button", { name: "Guardar" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("campos válidos");
  expect(fetchMock).not.toHaveBeenCalled();
  fireEvent.change(editor, { target: { value: '{"unit_id":"vehiculo"}' } });
  fireEvent.click(screen.getByRole("button", { name: "Guardar" }));
  await waitFor(() => expect(fetchMock).toHaveBeenCalled());
  const options = fetchMock.mock.calls[0]?.[1] as RequestInit;
  expect(JSON.parse(options.body as string).field_mapping).toEqual({ unit_id: "vehiculo" });
});

