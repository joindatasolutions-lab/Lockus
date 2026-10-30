import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api/client";
import { useRole } from "@/app/useRole";
import { AccessDenied } from "@/components/AccessDenied";
import { QueryError } from "@/components/QueryError";
import { DataTable } from "@/components/DataTable";
import { OrganizationForm } from "@/features/platform/OrganizationForm";
import type { components } from "@/lib/api/schema";
import type { LegacyColumnDef } from "@tanstack/react-table/legacy";
type Tenant = components["schemas"]["TenantView"];
export function OrganizationsPage() {
  const { role, session } = useRole(); const client = useQueryClient(); const [form, setForm] = useState<Tenant | "new" | null>(null);
  const query = useQuery({ queryKey: ["tenants"], queryFn: () => api<Tenant[]>("/api/v1/tenants"), enabled: role === "super_admin", retry: false });
  const columns: LegacyColumnDef<Tenant>[] = [{ accessorKey: "name", header: "Nombre" }, { accessorKey: "slug", header: "Slug" }, { accessorKey: "status", header: "Estado" }, { id: "actions", header: "Acciones", cell: ({ row }) => <button onClick={() => setForm(row.original)}>Editar</button> }];
  if (session.isPending) return <p role="status">Cargando sesión…</p>;
  if (session.isError) return <QueryError error={session.error} message="No se pudo cargar la sesión." onRetry={() => void session.refetch()} />;
  if (role !== "super_admin") return <AccessDenied message="Solo superadministración puede administrar organizaciones." />;
  return <section><div className="page-heading"><h1>Organizaciones</h1><button onClick={() => setForm("new")}>Crear organización</button></div>{query.isPending ? <p role="status">Cargando organizaciones…</p> : query.isError ? <QueryError error={query.error} message="No se pudieron cargar las organizaciones." onRetry={() => void query.refetch()} /> : query.data.length ? <DataTable data={query.data} columns={columns} /> : <p>Aún no hay organizaciones.</p>}{form && <OrganizationForm tenant={form === "new" ? undefined : form} onDone={() => { setForm(null); void client.invalidateQueries({ queryKey: ["tenants"] }); }} />}</section>;
}
