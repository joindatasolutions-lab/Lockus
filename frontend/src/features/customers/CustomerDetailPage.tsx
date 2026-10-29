import { StatusBadge } from "@/components/StatusBadge";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link, useParams, useSearchParams } from "react-router";
import { api } from "@/lib/api/client";
import { DataTable } from "@/components/DataTable";
import { CustomerContacts } from "@/features/customers/CustomerContacts";
import type { components } from "@/lib/api/schema";
import type { LegacyColumnDef } from "@tanstack/react-table/legacy";
type Unit = components["schemas"]["UnitView"];
const columns: LegacyColumnDef<Unit>[] = [{ accessorKey: "name", header: "Unidad", cell: ({ row }) => <Link to={`/unidades/${row.original.id}`}>{row.original.name}</Link> }, { accessorKey: "plate", header: "Placa" }, { accessorKey: "status", header: "Estado", cell: ({ getValue }) => <StatusBadge value={String(getValue() ?? "")} /> }];
export function CustomerDetailPage() {
  const { id } = useParams(); const [tab, setTab] = useState("unidades"); const [params, setParams] = useSearchParams(); const cursor = params.get("cursor") ?? "";
  const customer = useQuery({ queryKey: ["customer", id], queryFn: () => api<components["schemas"]["CustomerView"]>(`/api/v1/customers/${id}`), retry: false });
  const summary = useQuery({ queryKey: ["customer-summary", id], queryFn: () => api<components["schemas"]["CustomerSummaryView"]>(`/api/v1/customers/${id}/summary`), retry: false });
  const units = useQuery({ queryKey: ["customer-units", id, cursor], queryFn: () => api<components["schemas"]["Page_UnitView_"]>(`/api/v1/units?customer_id=${encodeURIComponent(id ?? "")}${cursor ? `&cursor=${encodeURIComponent(cursor)}` : ""}`), enabled: tab === "unidades", retry: false });
  if (customer.isPending || summary.isPending) return <p role="status">Cargando cliente…</p>;
  if (customer.isError || summary.isError) return <div role="alert">No se pudo cargar el cliente. <button onClick={() => { void customer.refetch(); void summary.refetch(); }}>Reintentar</button></div>;
  return <section><h1>{customer.data.name}</h1><div className="tab-bar" aria-label="Secciones del cliente">{[["unidades", "Unidades"], ["contactos", "Contactos"], ["consentimientos", "Consentimientos"], ["consumo", "Consumo"]].map(([key, label]) => <button key={key} type="button" aria-pressed={tab === key} onClick={() => setTab(key ?? "unidades")}>{label}</button>)}</div>{tab === "unidades" && <>{units.isPending ? <p role="status">Cargando unidades…</p> : units.isError ? <div role="alert">No se pudieron cargar las unidades. <button onClick={() => void units.refetch()}>Reintentar</button></div> : units.data.items.length ? <><DataTable data={units.data.items} columns={columns} /><button disabled={!units.data.next_cursor} onClick={() => { const next = new URLSearchParams(params); next.set("cursor", units.data.next_cursor ?? ""); setParams(next); }}>Siguiente</button></> : <p>Aún no hay unidades asignadas. <Link to="/unidades">Ver unidades</Link></p>}</>}{tab === "contactos" && <CustomerContacts customerId={id ?? ""} />}{tab === "consentimientos" && <p>Consulta el historial desde cada contacto. <Link to="/contactos">Ver contactos</Link></p>}{tab === "consumo" && (summary.data.usage.length ? <ul>{summary.data.usage.map((item, i) => <li key={`${item.date}-${item.kind}-${i}`}>{item.date} · {item.kind} · {item.category} · {item.quantity}</li>)}</ul> : <p>Aún no hay consumo en este periodo.</p>)}</section>;
}



