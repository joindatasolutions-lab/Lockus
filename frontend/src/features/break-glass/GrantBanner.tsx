import { useQuery } from "@tanstack/react-query";
import type { components } from "@/lib/api/schema";
type Grant = components["schemas"]["BreakGlassView"];
async function allGrants(): Promise<Grant[]> {
  const grants: Grant[] = []; let cursor: string | null = null;
  do {
    const params = new URLSearchParams({ limit: "100" }); if (cursor) params.set("cursor", cursor);
    const response = await fetch(`/api/v1/break-glass?${params}`, { credentials: "same-origin" });
    if (!response.ok) throw new Error("No se pudieron cargar los accesos.");
    grants.push(...await response.json() as Grant[]);
    const next = response.headers.get("X-Next-Cursor");
    if (next && next === cursor) throw new Error("Cursor inválido.");
    cursor = next;
  } while (cursor);
  return grants;
}
export function GrantBanner({ enabled }: { enabled: boolean }) { const query = useQuery({ queryKey: ["break-glass-banner"], queryFn: allGrants, enabled, refetchInterval: 30000, retry: false }); const active = query.data?.filter(item => !item.revoked_at && Date.parse(item.expires_at) > Date.now()) ?? []; return active.length ? <aside className="grant-banner" aria-label="Acceso temporal activo">{active.map(item => <p key={item.id}>Acceso temporal activo para {item.tenant_id}; vence {new Date(item.expires_at).toLocaleString("es-MX")}.</p>)}</aside> : null; }
