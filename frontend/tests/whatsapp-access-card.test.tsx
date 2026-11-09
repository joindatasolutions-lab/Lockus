import { cleanup, fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { active, credential, empty, json, mount, password, path, problem, setup } from "./whatsapp-access-helpers";

const clipboard = vi.fn<() => Promise<void>>();
const showModalDescriptor = Object.getOwnPropertyDescriptor(HTMLDialogElement.prototype, "showModal");
beforeEach(() => {
  clipboard.mockResolvedValue(undefined);
  vi.stubGlobal("navigator", Object.assign(Object.create(navigator), { clipboard: { writeText: clipboard } }));
  Object.defineProperty(HTMLDialogElement.prototype, "showModal", {
    configurable: true, value: function (this: HTMLDialogElement) { this.setAttribute("open", ""); },
  });
});
afterEach(() => {
  cleanup(); vi.restoreAllMocks(); vi.unstubAllGlobals(); clipboard.mockReset();
  if (showModalDescriptor) Object.defineProperty(HTMLDialogElement.prototype, "showModal", showModalDescriptor);
  else Reflect.deleteProperty(HTMLDialogElement.prototype, "showModal");
  document.cookie = "lockus_csrf=; Max-Age=0; path=/";
});

describe("Acceso por WhatsApp", () => {
  it("anuncia la carga", async () => {
    setup({ handler: url => url === path ? new Promise<Response>(() => {}) : undefined }); mount();
    expect(await screen.findByRole("status")).toHaveTextContent("Cargando acceso por WhatsApp…");
  });

  it("muestra el vacío con usuario sugerido editable", async () => {
    setup(); mount();
    expect(await screen.findByText("Sin credencial")).toBeInTheDocument();
    expect(screen.getByLabelText("Usuario")).toHaveValue(empty.suggested_username);
    expect(screen.getByRole("button", { name: "Generar acceso" })).toBeEnabled();
    expect(screen.queryByRole("button", { name: "Ver contraseña" })).not.toBeInTheDocument();
  });

  it("muestra error de estado y permite reintentar", async () => {
    let failed = true;
    const fetcher = setup({ handler: url => url === path && failed ? problem("unavailable", 500) : undefined }); mount();
    expect(await screen.findByRole("alert")).toHaveTextContent("No se pudo cargar");
    failed = false; fireEvent.click(screen.getByRole("button", { name: "Reintentar" }));
    expect(await screen.findByText("Sin credencial")).toBeInTheDocument();
    expect(fetcher.mock.calls.filter(([url]) => url === path)).toHaveLength(2);
  });

  it("genera con el usuario elegido, CSRF y actualiza el estado", async () => {
    let generated = false;
    document.cookie = "lockus_csrf=synthetic-csrf; path=/";
    const fetcher = setup({ handler: (url, init) => {
      if (url === `${path}/credential` && init?.method === "POST") { generated = true; return json(credential, 201); }
      if (url === path && generated) return json(active);
    } }); mount();
    fireEvent.change(await screen.findByLabelText("Usuario"), { target: { value: "ana.operaciones" } });
    fireEvent.click(screen.getByRole("button", { name: "Generar acceso" }));
    expect(await screen.findByText("Credencial vigente")).toBeInTheDocument();
    const request = fetcher.mock.calls.find(([, init]) => init?.method === "POST")?.[1];
    expect(JSON.parse(request?.body as string)).toEqual({ username: "ana.operaciones" });
    expect(new Headers(request?.headers).get("X-CSRF-Token")).toBe("synthetic-csrf");
    expect(fetcher.mock.calls.some(([url]) => url.endsWith("/password"))).toBe(false);
  });

  for (const username of ["ab", "Ana", "nombre con espacios", "a".repeat(31)]) {
    it(`rechaza usuario inválido: ${username}`, async () => {
      const fetcher = setup(); mount();
      const field = await screen.findByLabelText("Usuario");
      fireEvent.change(field, { target: { value: username } });
      fireEvent.click(screen.getByRole("button", { name: "Generar acceso" }));
      expect(await screen.findByRole("alert")).toHaveTextContent("Usa de 3 a 30 caracteres");
      expect(field).toHaveFocus(); expect(field).toHaveAttribute("aria-invalid", "true");
      expect(fetcher.mock.calls.some(([, init]) => init?.method === "POST")).toBe(false);
    });
  }

  for (const [code, message] of [["consent_required", "Registra primero el consentimiento vigente"], ["usuario_en_uso", "Este usuario ya está en uso. Elige otro."]] as const) {
    it(`asocia el 409 ${code} al campo y conserva el usuario`, async () => {
      setup({ handler: (_, init) => init?.method === "POST" ? problem(code) : undefined }); mount();
      const field = await screen.findByLabelText("Usuario");
      fireEvent.click(screen.getByRole("button", { name: "Generar acceso" }));
      const error = await screen.findByRole("alert");
      expect(error).toHaveTextContent(message); expect(field).toHaveFocus();
      expect(field.getAttribute("aria-describedby")).toContain(error.id);
      expect(field).toHaveValue(empty.suggested_username);
    });
  }

  it("permite reintentar un fallo al generar", async () => {
    const fetcher = setup({ handler: (_, init) => init?.method === "POST" ? problem("unavailable", 500) : undefined }); mount();
    fireEvent.click(await screen.findByRole("button", { name: "Generar acceso" }));
    fireEvent.click(await screen.findByRole("button", { name: "Reintentar" }));
    await waitFor(() => expect(fetcher.mock.calls.filter(([, init]) => init?.method === "POST")).toHaveLength(2));
  });

  it("muestra vigencia y sesión con teléfono enmascarado", async () => {
    setup({ state: active }); mount();
    expect(await screen.findByText("Vigente hasta")).toBeInTheDocument();
    expect(screen.getByText("Sesión activa desde", { exact: false })).toBeInTheDocument();
    expect(screen.getByText(active.session?.masked_phone ?? "")).toHaveClass("phone");
    expect(screen.getByText(/^Hasta/)).toBeInTheDocument();
  });

  it("revela usuario, contraseña, texto y wa.me; oculta y elimina la caché al cerrar", async () => {
    const fetcher = setup({ state: active }); const { client } = mount();
    const trigger = await screen.findByRole("button", { name: "Ver contraseña" });
    trigger.focus();
    fireEvent.click(trigger);
    const dialog = await screen.findByRole("dialog");
    expect(await within(dialog).findByText(password.password)).toBeInTheDocument();
    expect(within(dialog).getByText(password.username)).toBeInTheDocument();
    expect(within(dialog).getByText(password.access_text)).toBeInTheDocument();
    expect(within(dialog).getByRole("link", { name: "Abrir en WhatsApp" })).toHaveAttribute("href", password.whatsapp_url);
    expect(fetcher.mock.calls.find(([url]) => url.endsWith("/password"))?.[1]?.cache).toBe("no-store");
    expect(localStorage.length).toBe(0);
    fireEvent.click(within(dialog).getByRole("button", { name: "Ocultar contraseña" }));
    expect(screen.queryByText(password.password)).not.toBeInTheDocument(); expect(trigger).toHaveFocus();
    await waitFor(() => expect(client.getQueryData(["whatsapp-password", "contact-id"])).toBeUndefined());
    fireEvent.click(trigger); expect(await screen.findByText(password.password)).toBeInTheDocument();
    expect(fetcher.mock.calls.filter(([url]) => url.endsWith("/password"))).toHaveLength(2);
  });

  it("oculta al cancelar con Escape y al desmontar", async () => {
    setup({ state: active }); const { client, unmount } = mount();
    fireEvent.click(await screen.findByRole("button", { name: "Ver contraseña" }));
    await screen.findByText(password.password);
    fireEvent(screen.getByRole("dialog"), new Event("cancel", { cancelable: true }));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Ver contraseña" }));
    await screen.findByText(password.password); unmount();
    await waitFor(() => expect(client.getQueryCache().findAll({ queryKey: ["whatsapp-password"] })).toHaveLength(0));
  });

  it("cancela la lectura pendiente al cerrar", async () => {
    let signal: AbortSignal | null | undefined;
    setup({ state: active, handler: (url, init) => {
      if (url.endsWith("/password")) { signal = init?.signal; return new Promise<Response>(() => {}); }
    } }); const { client } = mount();
    fireEvent.click(await screen.findByRole("button", { name: "Ver contraseña" }));
    expect(await screen.findByText("Cargando contraseña…")).toHaveAttribute("role", "status");
    fireEvent.click(screen.getByRole("button", { name: "Ocultar contraseña" }));
    expect(signal?.aborted).toBe(true);
    await waitFor(() => expect(client.getQueryData(["whatsapp-password", "contact-id"])).toBeUndefined());
  });

  it("muestra error de contraseña y permite reintentar", async () => {
    let failed = true;
    setup({ state: active, handler: url => url.endsWith("/password") && failed ? problem("password_not_available", 404) : undefined }); mount();
    fireEvent.click(await screen.findByRole("button", { name: "Ver contraseña" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Puede haber vencido o sido revocada");
    failed = false; fireEvent.click(screen.getByRole("button", { name: "Reintentar" }));
    expect(await screen.findByText(password.password)).toBeInTheDocument();
  });

  it("copia desde la tarjeta sin conservar el secreto ni revelarlo", async () => {
    const fetcher = setup({ state: active }); const { client } = mount();
    fireEvent.click(await screen.findByRole("button", { name: "Copiar enlace" }));
    expect(await screen.findByText("Enlace copiado.")).toHaveAttribute("role", "status");
    expect(clipboard).toHaveBeenCalledWith(password.whatsapp_url);
    expect(fetcher.mock.calls.filter(([url]) => url.endsWith("/password"))).toHaveLength(1);
    expect(screen.queryByText(password.password)).not.toBeInTheDocument();
    expect(JSON.stringify(client.getQueryCache().getAll().map(query => query.state.data))).not.toContain(password.password);
    expect(client.getMutationCache().getAll()).toHaveLength(0); expect(localStorage.length).toBe(0);
  });

  it("copia desde el diálogo y anuncia fallos del portapapeles", async () => {
    setup({ state: active }); mount(); clipboard.mockRejectedValueOnce(new Error("denied"));
    fireEvent.click(await screen.findByRole("button", { name: "Ver contraseña" }));
    const dialog = await screen.findByRole("dialog"); await within(dialog).findByText(password.password);
    fireEvent.click(within(dialog).getByRole("button", { name: "Copiar enlace" }));
    expect(await within(dialog).findByRole("alert")).toHaveTextContent("No se pudo copiar");
    fireEvent.click(within(dialog).getByRole("button", { name: "Reintentar" }));
    expect(await within(dialog).findByText("Enlace copiado.")).toBeInTheDocument();
  });

  it("explica la falta del número público sin crear un enlace inválido", async () => {
    setup({ state: active, handler: url => url.endsWith("/password") ? json({ ...password, whatsapp_url: null }) : undefined }); mount();
    fireEvent.click(await screen.findByRole("button", { name: "Copiar enlace" }));
    expect(await screen.findByText(/Falta configurar el número público/)).toBeInTheDocument(); expect(clipboard).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Ver contraseña" }));
    const dialog = await screen.findByRole("dialog"); await within(dialog).findByText(password.password);
    expect(within(dialog).queryByRole("link")).not.toBeInTheDocument();
  });

  for (const [target, label, notice] of [["credential", "Revocar", "Acceso revocado."], ["session", "Cerrar sesión", "Sesión cerrada."]] as const) {
    it(`${label}: confirma, permite cancelar y actualiza el estado`, async () => {
      let deleted = false;
      const fetcher = setup({ state: active, handler: (url, init) => {
        if (url === `${path}/${target}` && init?.method === "DELETE") { deleted = true; return new Response(null, { status: 204 }); }
        if (url === path && deleted) return json(target === "credential" ? { ...empty, session: active.session } : { ...active, session: null });
      } }); mount();
      fireEvent.click(await screen.findByRole("button", { name: label }));
      expect(screen.getByRole("dialog")).toBeInTheDocument();
      expect(fetcher.mock.calls.some(([, init]) => init?.method === "DELETE")).toBe(false);
      fireEvent.click(screen.getByRole("button", { name: "Cancelar" }));
      fireEvent.click(screen.getByRole("button", { name: label }));
      fireEvent.click(screen.getByRole("button", { name: "Confirmar" }));
      expect(await screen.findByText(notice)).toBeInTheDocument();
      expect(await screen.findByText(target === "credential" ? "Sin credencial" : "Sin sesión activa.")).toBeInTheDocument();
      expect(fetcher.mock.calls.filter(([url, init]) => url === `${path}/${target}` && init?.method === "DELETE")).toHaveLength(1);
    });
  }

  it("reintenta una revocación fallida con una nueva confirmación", async () => {
    const fetcher = setup({ state: active, handler: (_, init) => init?.method === "DELETE" ? problem("unavailable", 500) : undefined }); mount();
    fireEvent.click(await screen.findByRole("button", { name: "Revocar" }));
    fireEvent.click(screen.getByRole("button", { name: "Confirmar" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("No se pudo revocar");
    fireEvent.click(screen.getByRole("button", { name: "Reintentar" }));
    expect(screen.getByRole("dialog")).toBeInTheDocument();
    expect(fetcher.mock.calls.filter(([, init]) => init?.method === "DELETE")).toHaveLength(1);
  });

  for (const role of ["viewer", "operator"] as const) {
    it(`${role} no ve la tarjeta ni consulta el acceso`, async () => {
      const fetcher = setup({ role }); mount(role === "viewer");
      await waitFor(() => expect(fetcher).toHaveBeenCalled());
      if (role === "viewer") expect(await screen.findByRole("heading", { level: 1 })).toHaveTextContent("Ana Pérez");
      expect(screen.queryByRole("heading", { name: "Acceso por WhatsApp" })).not.toBeInTheDocument();
      expect(fetcher.mock.calls.some(([url]) => url.includes("whatsapp-access"))).toBe(false);
    });
  }

  it("oculta la tarjeta si el servidor devuelve 403", async () => {
    const fetcher = setup({ handler: url => url === path ? problem("forbidden", 403) : undefined }); mount();
    await waitFor(() => expect(fetcher.mock.calls.some(([url]) => url === path)).toBe(true));
    await waitFor(() => expect(screen.queryByRole("heading", { name: "Acceso por WhatsApp" })).not.toBeInTheDocument());
  });

  it("oculta el diálogo y la tarjeta si se pierde el permiso al revelar", async () => {
    setup({ state: active, handler: url => url.endsWith("/password") ? problem("forbidden", 403) : undefined }); const { client } = mount();
    fireEvent.click(await screen.findByRole("button", { name: "Ver contraseña" }));
    await waitFor(() => expect(screen.queryByRole("heading", { name: "Acceso por WhatsApp" })).not.toBeInTheDocument());
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    await waitFor(() => expect(client.getQueryData(["whatsapp-password", "contact-id"])).toBeUndefined());
  });

  it("super_admin muestra la tarjeta cuando la API autoriza el grant", async () => {
    setup({ role: "super_admin" }); mount();
    expect(await screen.findByRole("button", { name: "Generar acceso" })).toBeInTheDocument();
  });
});
