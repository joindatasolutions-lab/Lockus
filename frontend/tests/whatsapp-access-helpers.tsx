import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { vi } from "vitest";
import { WhatsAppAccessCard } from "@/features/contacts/WhatsAppAccessCard";
import { ContactDetailPage } from "@/features/contacts/ContactDetailPage";
import type { components } from "@/lib/api/schema";

export const path = "/api/v1/contacts/contact-id/whatsapp-access";
export const credential: components["schemas"]["CredentialView"] = {
  username: "ana.perez", expires_at: new Date(Date.now() + 86_400_000).toISOString(),
};
export const empty: components["schemas"]["AccessStatus"] = {
  credential_status: "missing", credential: null, session: null, suggested_username: "ana.perez",
};
export const active: components["schemas"]["AccessStatus"] = {
  ...empty, credential_status: "valid", credential,
  session: { started_at: new Date().toISOString(), expires_at: credential.expires_at, masked_phone: "+52xxxxxxx5678" },
};
export const password: components["schemas"]["PasswordView"] = {
  ...credential, password: "Synthetic9", access_text: "ACCESO ana.perez Synthetic9",
  whatsapp_url: "https://wa.me/525555555555?text=ACCESO%20ana.perez%20Synthetic9",
};
export function json(data: unknown, status = 200) {
  return new Response(JSON.stringify(data), { status, headers: { "Content-Type": "application/json" } });
}
export function problem(code: string, status = 409) {
  return new Response(JSON.stringify({ code, detail: "Solicitud rechazada." }), { status, headers: { "Content-Type": "application/problem+json" } });
}
export function setup({ state = empty, role = "admin", handler }: {
  state?: components["schemas"]["AccessStatus"];
  role?: components["schemas"]["UserView"]["role"];
  handler?: (url: string, init?: RequestInit) => Response | Promise<Response> | undefined;
} = {}) {
  const fetcher = vi.fn(async (url: string, init?: RequestInit) => {
    if (url === "/api/v1/auth/me") return json({ user: { role } });
    const handled = handler?.(url, init);
    if (handled) return handled;
    if (url === path) return json(state);
    if (url === `${path}/password`) return json(password);
    if (url === "/api/v1/contacts/contact-id") return json({ id: "contact-id", full_name: "Ana Pérez", phone_e164: "+525555555555", status: "active" });
    throw new Error(`Solicitud inesperada: ${url}`);
  });
  vi.stubGlobal("fetch", fetcher);
  return fetcher;
}
export function mount(detail = false) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const view = render(<QueryClientProvider client={client}><MemoryRouter initialEntries={["/contactos/contact-id"]}>
    <Routes><Route path="/contactos/:id" element={detail ? <ContactDetailPage /> : <WhatsAppAccessCard id="contact-id" />} /></Routes>
  </MemoryRouter></QueryClientProvider>);
  return { ...view, client };
}
