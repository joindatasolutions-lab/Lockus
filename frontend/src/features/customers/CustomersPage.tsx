import { StatusBadge } from "@/components/StatusBadge";
import type { LegacyColumnDef } from "@tanstack/react-table/legacy";
import { Link } from "react-router";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api/client";
import type { Session } from "@/app/guard";
import { ListPage } from "@/components/ListPage";
import type { components } from "@/lib/api/schema";
type Customer = components["schemas"]["CustomerView"];
const columns: LegacyColumnDef<Customer>[] = [{ accessorKey: "name", header: "Nombre", cell: ({ row }) => <Link to={`/clientes/${row.original.id}`}>{row.original.name}</Link> }, { accessorKey: "external_ref", header: "Referencia" }, { accessorKey: "status", header: "Estado", cell: ({ getValue }) => <StatusBadge value={String(getValue() ?? "")} /> }];
export function CustomersPage() { const session = useQuery({ queryKey: ["session"], queryFn: () => api<Session>("/api/v1/auth/me") }); const canEdit = session.data?.user.role === "admin" || session.data?.user.role === "operator"; return <ListPage title="Clientes" resource="customers" columns={columns} action={canEdit ? <Link className="btn btn-primary" to="/clientes/nuevo">Crear cliente</Link> : null} empty="Aún no hay clientes." />; }


