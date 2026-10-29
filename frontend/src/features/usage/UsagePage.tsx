import { QueryError } from "@/components/QueryError";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api } from "@/lib/api/client";
import { DataTable } from "@/components/DataTable";
import type { components } from "@/lib/api/schema";
import type { LegacyColumnDef } from "@tanstack/react-table/legacy";

type Item = components["schemas"]["UsageItem"];
const columns: LegacyColumnDef<Item>[] = [
  { accessorKey: "date", header: "Fecha" }, { accessorKey: "kind", header: "Tipo" },
  { accessorKey: "category", header: "Categoría" }, { accessorKey: "direction", header: "Dirección" },
  { accessorKey: "quantity", header: "Cantidad" },
];

export function UsagePage() {
  const today = new Date().toISOString().slice(0, 10);
  const [from, setFrom] = useState(`${today.slice(0, 7)}-01`);
  const [to, setTo] = useState(today);
  const [selected, setSelected] = useState("");
  const [cursor, setCursor] = useState("");
  const params = new URLSearchParams({ from, to });
  if (cursor) params.set("cursor", cursor);
  const query = useQuery({ queryKey: ["usage", from, to, cursor], queryFn: () => api<components["schemas"]["UsagePage"]>(`/api/v1/usage/customers?${params}`), retry: false });
  const customer = query.data?.items.find(item => item.customer_id === selected) ?? query.data?.items[0];
  const period = new URLSearchParams({ from, to });
  return <section><div className="page-heading"><div><h1>Consumo y reportes</h1><p>Consulta las cantidades por cliente y periodo.</p></div>{customer && <a className="btn" href={`/api/v1/usage/customers/${customer.customer_id}/export.csv?${period}`} download="consumo.csv">Descargar CSV</a>}</div>
    <div className="filter-bar"><label>Desde<input type="date" value={from} onChange={event => { setFrom(event.target.value); setCursor(""); }} /></label><label>Hasta<input type="date" value={to} onChange={event => { setTo(event.target.value); setCursor(""); }} /></label>
    {query.data?.items.length ? <label>Cliente<select value={customer?.customer_id ?? ""} onChange={event => setSelected(event.target.value)}>{query.data.items.map(item => <option key={item.customer_id} value={item.customer_id}>{item.name}</option>)}</select></label> : null}</div>
    {query.isPending ? <p role="status">Cargando consumo…</p> : query.isError ? <QueryError error={query.error} message="No se pudo cargar el consumo." onRetry={() => void query.refetch()} /> : !customer ? <p>Aún no hay clientes para consultar.</p> : !customer.usage.length ? <p>No hay consumo para este cliente y periodo.</p> : <><div className="chart" aria-hidden="true"><ResponsiveContainer width="100%" height="100%"><BarChart accessibilityLayer={false} data={customer.usage}><CartesianGrid stroke="var(--border)" /><XAxis dataKey="date" /><YAxis /><Tooltip /><Legend /><Bar dataKey="quantity" name="Cantidad" fill="var(--primary)" maxBarSize={56} radius={[4, 4, 0, 0]} /></BarChart></ResponsiveContainer></div><p>La tabla presenta los mismos datos que la gráfica.</p><DataTable data={customer.usage} columns={columns} /></>}
    {query.data?.next_cursor && <button type="button" onClick={() => { setSelected(""); setCursor(query.data.next_cursor ?? ""); }}>Más clientes</button>}
  </section>;
}
