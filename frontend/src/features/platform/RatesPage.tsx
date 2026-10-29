import { StatusBadge } from "@/components/StatusBadge";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api/client";
import { DataTable } from "@/components/DataTable";
import { RateForm } from "@/features/platform/RateForm";
import type { components } from "@/lib/api/schema";
import type { LegacyColumnDef } from "@tanstack/react-table/legacy";
type Rate = components["schemas"]["RateView"];
const columns: LegacyColumnDef<Rate>[] = [{ accessorKey: "provider", header: "Proveedor" }, { accessorKey: "key", header: "Clave" }, { accessorKey: "price_usd", header: "Precio USD" }, { accessorKey: "status", header: "Estado", cell: ({ getValue }) => <StatusBadge value={String(getValue() ?? "")} /> }, { accessorKey: "effective_from", header: "Vigente desde" }];
export function RatesPage() { const query = useQuery({ queryKey: ["rates"], queryFn: () => api<components["schemas"]["Page_RateView_"]>("/api/v1/rate-cards"), retry: false }); return <section><h1>Tarifas</h1><p>Versiones de tarifas registradas.</p>{query.isPending ? <p role="status">Cargando tarifas…</p> : query.isError ? <div role="alert">No se pudieron cargar las tarifas. <button onClick={() => void query.refetch()}>Reintentar</button></div> : query.data.items.length ? <DataTable data={query.data.items} columns={columns} /> : <p>Aún no hay tarifas.</p>}<RateForm /></section>; }
