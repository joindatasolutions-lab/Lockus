import { Link } from "react-router";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api/client";
import { useRole } from "@/app/useRole";
import type { components } from "@/lib/api/schema";
export function DashboardPage() {
  const { role } = useRole();
  const query = useQuery({ queryKey: ["dashboard-summary"], queryFn: () => api<components["schemas"]["DashboardSummary"]>("/api/v1/dashboard/summary"), enabled: !!role && role !== "super_admin", retry: false });
  return <section><h1>Resumen</h1><p>Actividad y salud de la organización.</p>{role === "super_admin" ? <p>Consulta la <Link to="/plataforma/salud">salud de plataforma</Link>.</p> : query.isPending ? <p role="status">Cargando resumen…</p> : query.isError ? <div role="alert">No se pudo cargar el resumen. <button onClick={() => void query.refetch()}>Reintentar</button></div> : <><div className="kpis">{[[query.data.messages_today, "Mensajes hoy"], [query.data.failed_today, "Mensajes fallidos hoy"], [query.data.dead, "Eventos en cola agotados"], [query.data.messages_consumed_month, "Mensajes consumidos este mes"], [query.data.events_24h, "Eventos en 24 horas"], [query.data.health, "Salud"]].map(([value, label]) => <div key={label}><strong>{value}</strong><span>{label}</span></div>)}</div><h2>Presupuestos consumidos</h2>{query.data.budgets.length ? <ul>{query.data.budgets.map(budget => <li key={budget.id}>{budget.metric} · {budget.period}: {budget.consumed} de {budget.limit_value}</li>)}</ul> : <p>No hay presupuestos activos de cantidades.</p>}</>}</section>;
}
