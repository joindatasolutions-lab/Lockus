import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api/client";
import { DataTable } from "@/components/DataTable";
import type { components } from "@/lib/api/schema";
import type { LegacyColumnDef } from "@tanstack/react-table/legacy";
type Entry = components["schemas"]["AuditItem"];
const columns: LegacyColumnDef<Entry>[] = [{ accessorKey: "created_at", header: "Fecha", cell: ({ row }) => new Date(row.original.created_at).toLocaleString("es-MX") }, { accessorKey: "action", header: "Acción" }, { accessorKey: "actor_role", header: "Rol" }, { accessorKey: "entity_type", header: "Entidad" }, { accessorKey: "entity_id", header: "Identificador" }];
export function AuditPage() { const [cursor, setCursor] = useState(""); const query = useQuery({ queryKey: ["audit", cursor], queryFn: () => api<components["schemas"]["AuditPage"]>(`/api/v1/audit-log?${new URLSearchParams(cursor ? { cursor } : {})}`), retry: false }); return <section><h1>Auditoría</h1><p>Registro de acciones de la plataforma.</p>{query.isPending ? <p role="status">Cargando auditoría…</p> : query.isError ? <div role="alert">No se pudo cargar la auditoría. <button onClick={() => void query.refetch()}>Reintentar</button></div> : query.data.items.length ? <><DataTable data={query.data.items} columns={columns} /><button disabled={!query.data.next_cursor} onClick={() => setCursor(query.data.next_cursor ?? "")}>Siguiente</button></> : <p>Aún no hay registros de auditoría.</p>}</section>; }
