import { describe, expect, it, vi } from "vitest";
import { api, ApiError } from "@/lib/api/client";
describe("cliente API", () => {
  it("envía CSRF en mutaciones y credenciales del mismo origen", async () => {
    document.cookie = "lockus_csrf=abc123; path=/";
    const fetchMock = vi.fn().mockResolvedValue(new Response(null, { status: 204 })); vi.stubGlobal("fetch", fetchMock);
    await api("/api/v1/auth/logout", { method: "POST" });
    const options = fetchMock.mock.calls[0]?.[1] as RequestInit;
    expect(options.credentials).toBe("same-origin"); expect(new Headers(options.headers).get("X-CSRF-Token")).toBe("abc123");
    vi.unstubAllGlobals(); document.cookie = "lockus_csrf=; Max-Age=0; path=/";
  });
  it("convierte problem+json en ApiError", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify({ code: "consent_required", detail: "Error de prueba" }), { status: 409, headers: { "Content-Type": "application/problem+json" } })));
    await expect(api("/api/v1/auth/me")).rejects.toMatchObject({ status: 409, code: "consent_required", message: "Error de prueba" }); vi.unstubAllGlobals();
    expect(new ApiError(403, "Sin acceso")).toBeInstanceOf(ApiError);
  });
});
