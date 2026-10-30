import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router";
import { api } from "@/lib/api/client";
import { DataTable } from "@/components/DataTable";
import { AccessDenied } from "@/components/AccessDenied";
import type { Session } from "@/app/guard";
import { QueryError } from "@/components/QueryError";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { UserForm } from "@/features/users/UserForm";
import type { components } from "@/lib/api/schema";
import type { LegacyColumnDef } from "@tanstack/react-table/legacy";
type User = components["schemas"]["UserView"];
type Action = { user: User; kind: "toggle" | "revoke" | "reset" | "reveal" };
export function UsersPage() {
  const session = useQuery({ queryKey: ["session"], queryFn: () => api<Session>("/api/v1/auth/me"), retry: false });
  const role = session.data?.user.role;
  const [tenantId, setTenantId] = useState("");
  const grants = useQuery({ queryKey: ["user-grants"], queryFn: () => api<components["schemas"]["BreakGlassView"][]>("/api/v1/break-glass"), enabled: role === "super_admin", retry: false });
  const headers = tenantId ? { "X-Tenant-Id": tenantId } : undefined;
  const query = useQuery({ queryKey: ["users", tenantId], queryFn: () => api<User[]>("/api/v1/users", { headers }), enabled: role === "admin" || (role === "super_admin" && !!tenantId), retry: false });
  const client = useQueryClient(); const [form, setForm] = useState<User | "new" | null>(null); const [action, setAction] = useState<Action | null>(null); const [message, setMessage] = useState(""); const [error, setError] = useState("");
  async function perform() {
    if (!action) return; const { user, kind } = action; setAction(null); setError(""); setMessage("");
    try {
      if (kind === "toggle") await api(`/api/v1/users/${user.id}`, { method: "PATCH", headers, body: JSON.stringify({ is_active: !user.is_active }) });
      if (kind === "revoke") await api(`/api/v1/users/${user.id}/revoke-sessions`, { method: "POST", headers });
      if (kind === "reset") { const result = await api<{ temporary_password: string }>(`/api/v1/users/${user.id}/reset-password`, { method: "POST", headers, body: "{}" }); setMessage(`Contraseña temporal: ${result.temporary_password}`); }
      if (kind === "reveal") { const result = await api<{ password: string }>(`/api/v1/users/${user.id}/password`, { headers }); setMessage(`Contraseña: ${result.password}`); }
      await client.invalidateQueries({ queryKey: ["users"] });
    } catch { setError("No se pudo completar la acción. Inténtalo de nuevo."); }
  }
  const columns: LegacyColumnDef<User>[] = [{ accessorKey: "display_name", header: "Nombre" }, { accessorKey: "email", header: "Correo" }, { accessorKey: "role", header: "Rol" }, { accessorKey: "is_active", header: "Activo", cell: ({ row }) => row.original.is_active ? "Sí" : "No" }, { id: "actions", header: "Acciones", cell: ({ row }) => <div className="toolbar"><button onClick={() => setForm(row.original)}>Editar</button>{(["toggle", "reset", "revoke", "reveal"] as const).map(kind => <button key={kind} onClick={() => setAction({ user: row.original, kind })}>{kind === "toggle" ? (row.original.is_active ? "Desactivar" : "Activar") : kind === "reset" ? "Restablecer contraseña" : kind === "revoke" ? "Revocar sesiones" : "Ver contraseña"}</button>)}</div> }];
  if (session.isPending) return <p role="status">Cargando sesión…</p>;
  if (session.isError) return <QueryError error={session.error} message="No se pudo cargar la sesión." onRetry={() => void session.refetch()} />;
  if (role !== "admin" && role !== "super_admin") return <AccessDenied message="Solo administradores pueden gestionar usuarios." />;
  return <section><div className="page-heading"><div><h1>Usuarios</h1><p>Usuarios de la organización.</p></div><button disabled={role === "super_admin" && !tenantId} onClick={() => setForm("new")}>Crear usuario</button></div>{role === "super_admin" && <><p>Selecciona un acceso temporal de <Link to="/plataforma/break-glass">break-glass</Link> para administrar usuarios.</p>{grants.isPending ? <p role="status">Cargando accesos…</p> : grants.isError ? <QueryError error={grants.error} message="No se pudieron cargar los accesos." onRetry={() => void grants.refetch()} /> : <label>Organización <select value={tenantId} onChange={event => { setTenantId(event.target.value); setForm(null); setMessage(""); }}><option value="">Selecciona una organización</option>{grants.data.filter(grant => !grant.revoked_at && Date.parse(grant.expires_at) > Date.now()).map(grant => <option key={grant.id} value={grant.tenant_id}>{grant.tenant_id}</option>)}</select></label>}</>}{error && <div role="alert">{error}</div>}{message && <p role="status">{message} <button onClick={() => setMessage("")}>Ocultar</button></p>}{role === "super_admin" && !tenantId ? <p>Selecciona una organización para ver sus usuarios.</p> : query.isPending ? <p role="status">Cargando usuarios…</p> : query.isError ? <QueryError error={query.error} message="No se pudieron cargar los usuarios." onRetry={() => void query.refetch()} /> : query.data.length ? <DataTable data={query.data} columns={columns} /> : <p>Aún no hay usuarios.</p>}{form && <UserForm tenantId={tenantId || undefined} user={form === "new" ? undefined : form} onDone={() => { setForm(null); void client.invalidateQueries({ queryKey: ["users"] }); }} />}{action && <ConfirmDialog title="Confirmar acción" onClose={() => setAction(null)} onConfirm={() => void perform()}><p>{action.kind === "reveal" ? "La consulta de la contraseña queda registrada." : "¿Deseas continuar?"} Usuario: {action.user.display_name}.</p></ConfirmDialog>}</section>;
}
