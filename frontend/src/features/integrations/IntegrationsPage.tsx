import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router";
import { api } from "@/lib/api/client";
import { useRole } from "@/app/useRole";
import { AccessDenied } from "@/components/AccessDenied";
import { QueryError } from "@/components/QueryError";
import { DataTable } from "@/components/DataTable";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { WialonUsers } from "@/features/integrations/WialonUsers";
import { IntegrationForm } from "@/features/integrations/IntegrationForm";
import type { components } from "@/lib/api/schema";
import type { LegacyColumnDef } from "@tanstack/react-table/legacy";
type Integration = components["schemas"]["IntegrationView"];
export function IntegrationsPage() {
  const { role, session } = useRole(); const client = useQueryClient(); const [form, setForm] = useState<Integration | "new" | null>(null); const [disable, setDisable] = useState<Integration | null>(null); const [message, setMessage] = useState(""); const [error, setError] = useState(""); const [busy, setBusy] = useState(false); const [cursor, setCursor] = useState("");
  const query = useQuery({ queryKey: ["wialon-integrations", cursor], queryFn: () => api<components["schemas"]["Page_IntegrationView_"]>(`/api/v1/wialon-integrations${cursor ? `?cursor=${encodeURIComponent(cursor)}` : ""}`), enabled: role === "admin", retry: false });
  async function act(item: Integration, discovery: boolean) { setError(""); setMessage(""); setBusy(true); try { await api(`/api/v1/wialon-integrations/${item.id}${discovery ? "/discovery" : ""}`, { method: discovery ? "POST" : "PATCH", ...(discovery ? {} : { body: JSON.stringify({ status: "paused" }) }) }); setMessage(discovery ? `Descubrimiento completado: ${item.name}.` : "Integración pausada."); await client.invalidateQueries({ queryKey: ["wialon-integrations"] }); } catch { setError("No se pudo completar la acción. Inténtalo de nuevo."); } finally { setBusy(false); setDisable(null); } }
  const columns: LegacyColumnDef<Integration>[] = [{ accessorKey: "name", header: "Nombre" }, { accessorKey: "base_url", header: "URL base" }, { accessorKey: "status", header: "Estado" }, { id: "discovery", header: "Último descubrimiento", cell: () => "No disponible" }, { id: "webhook", header: "Webhook", cell: ({ row }) => <span>POST y GET: <code>{`https://<ingress>/webhooks/wialon/${row.original.id}`}</code></span> }, { id: "actions", header: "Acciones", cell: ({ row }) => <div className="toolbar"><button onClick={() => setForm(row.original)}>Editar</button><button disabled={busy} onClick={() => void act(row.original, true)}>Descubrir unidades</button><button disabled={busy || row.original.status === "paused"} onClick={() => setDisable(row.original)}>Pausar</button></div> }];
  if (session.isPending) return <p role="status">Cargando sesión…</p>;
  if (session.isError) return <QueryError error={session.error} message="No se pudo cargar la sesión." onRetry={() => void session.refetch()} />;
  if (role === "super_admin") return <section><h1>Integraciones Wialon</h1><p role="alert">La API solo permite administrar integraciones a usuarios admin de la organización. <Link to="/plataforma/break-glass">Acceso temporal</Link>.</p></section>;
  if (role !== "admin") return <AccessDenied message="Solo administradores pueden gestionar integraciones." />;
  return <section><div className="page-heading"><h1>Integraciones Wialon</h1><button onClick={() => setForm("new")}>Crear integración</button></div>{error && <div role="alert">{error}</div>}{message && <p role="status">{message}</p>}{query.isPending ? <p role="status">Cargando integraciones…</p> : query.isError ? <QueryError error={query.error} message="No se pudieron cargar las integraciones." onRetry={() => void query.refetch()} /> : query.data.items.length ? <><DataTable data={query.data.items} columns={columns} /><div className="pager"><button disabled={!cursor} onClick={() => setCursor("")}>Primera página</button><button disabled={!query.data.next_cursor} onClick={() => setCursor(query.data.next_cursor ?? "")}>Siguiente</button></div></> : <p>Aún no hay integraciones.</p>}{form && <IntegrationForm integration={form === "new" ? undefined : form} onDone={() => { setForm(null); void client.invalidateQueries({ queryKey: ["wialon-integrations"] }); }} />}{disable && <ConfirmDialog title="Pausar integración" onClose={() => setDisable(null)} onConfirm={() => void act(disable, false)}><p>¿Pausar {disable.name}?</p></ConfirmDialog>}<WialonUsers /></section>;
}

