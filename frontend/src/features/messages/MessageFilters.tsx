import { useSearchParams } from "react-router";
export function MessageFilters() {
  const [params, setParams] = useSearchParams();
  function change(key: string, value: string) { const next = new URLSearchParams(params); if (value) next.set(key, value); else next.delete(key); next.delete("cursor"); setParams(next); }
  return <div className="filter-bar"><label>Estado <select value={params.get("status") ?? ""} onChange={e => change("status", e.target.value)}><option value="">Todos</option>{["queued", "sending", "sent", "delivered", "read", "failed", "expired", "blocked_by_budget"].map(value => <option key={value} value={value}>{value}</option>)}</select></label><label>Cliente (ID) <input value={params.get("customer_id") ?? ""} onChange={e => change("customer_id", e.target.value)} /></label><label>Contacto (ID) <input value={params.get("contact_id") ?? ""} onChange={e => change("contact_id", e.target.value)} /></label><label>Desde <input type="date" value={(params.get("from") ?? "").slice(0, 10)} onChange={e => change("from", e.target.value ? `${e.target.value}T00:00:00Z` : "")} /></label><label>Hasta <input type="date" value={(params.get("to") ?? "").slice(0, 10)} onChange={e => change("to", e.target.value ? `${e.target.value}T23:59:59Z` : "")} /></label></div>;
}

