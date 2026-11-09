import type { components } from "@/lib/api/schema";

type Problem = components["schemas"]["HTTPValidationError"];
export class ApiError extends Error {
  constructor(public status: number, message: string, public code?: string) { super(message); }
}
export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  const method = (init.method ?? "GET").toUpperCase();
  if (!(["GET", "HEAD", "OPTIONS"].includes(method))) {
    const cookie = document.cookie.split("; ").find((item) => item.startsWith("lockus_csrf="));
    if (cookie) headers.set("X-CSRF-Token", decodeURIComponent(cookie.slice("lockus_csrf=".length)));
  }
  if (init.body) headers.set("Content-Type", "application/json");
  const response = await fetch(path, { ...init, headers, credentials: "same-origin" });
  if (!response.ok) {
    const problem: unknown = await response.json().catch(() => ({} as Problem));
    const detail = typeof problem === "object" && problem !== null && "detail" in problem && typeof problem.detail === "string" ? problem.detail : "No fue posible completar la solicitud.";
    const code = typeof problem === "object" && problem !== null && "code" in problem && typeof problem.code === "string" ? problem.code : undefined;
    throw new ApiError(response.status, detail, code);
  }
  if (response.status === 204) return undefined as T;
  return await response.json() as T;
}
