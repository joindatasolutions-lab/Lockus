import { QueryError } from "@/components/QueryError";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api/client";
import { DataTable } from "@/components/DataTable";
import type { components } from "@/lib/api/schema";
import type { LegacyColumnDef } from "@tanstack/react-table/legacy";
type User = components["schemas"]["UserView"];
const columns: LegacyColumnDef<User>[] = [{ accessorKey: "display_name", header: "Nombre" }, { accessorKey: "email", header: "Correo" }, { accessorKey: "role", header: "Rol" }, { accessorKey: "is_active", header: "Activo", cell: ({ row }) => row.original.is_active ? "Sí" : "No" }];
export function UsersPage() { const query = useQuery({ queryKey: ["users"], queryFn: () => api<User[]>("/api/v1/users"), retry: false }); return <section><h1>Usuarios</h1><p>Usuarios de la organización.</p>{query.isPending ? <p role="status">Cargando usuarios…</p> : query.isError ? <QueryError error={query.error} message="No se pudieron cargar los usuarios." onRetry={() => void query.refetch()} /> : query.data.length ? <DataTable data={query.data} columns={columns} /> : <p>Aún no hay usuarios.</p>}</section>; }
