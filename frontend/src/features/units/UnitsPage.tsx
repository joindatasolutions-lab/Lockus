import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useSearchParams } from "react-router";
import { useRole } from "@/app/useRole";
import { api } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";
import { UnitsTable } from "@/features/units/UnitsTable";
import { BulkAssignmentDialog } from "@/features/units/BulkAssignmentDialog";
import { BulkAssignmentSummary } from "@/features/units/BulkAssignmentSummary";
export function UnitsPage() {
  const [params, setParams] = useSearchParams();
  const { canEdit } = useRole();
  const client = useQueryClient();
  const [selection, setSelection] = useState<{ page: string; ids: string[] }>({ page: params.toString(), ids: [] });
  const selected = selection.page === params.toString() ? selection.ids : [];
  function setSelected(ids: string[]) { setSelection({ page: params.toString(), ids }); }
  const [open, setOpen] = useState(false);
  const [summary, setSummary] = useState<{ result: components["schemas"]["BulkAssignmentResult"]; names: Map<string, string> }>();
  const query = useQuery({ queryKey: ["units", params.toString()],
    queryFn: () => api<components["schemas"]["Page_UnitView_"]>(`/api/v1/units?${params}`), retry: false });
  function filter(key: string, value: string) {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value); else next.delete(key);
    if (key !== "cursor") next.delete("cursor");
    if (key === "search") next.delete("q");
    setSelected([]); setParams(next);
  }
  function assigned(result: components["schemas"]["BulkAssignmentResult"]) {
    setSummary({ result, names: new Map(query.data?.items.map(item => [item.id, item.name])) });
    setOpen(false); setSelected([]);
    void Promise.all([client.invalidateQueries({ queryKey: ["units"] }), client.invalidateQueries({ queryKey: ["assignments"] }), client.invalidateQueries({ queryKey: ["unit"] })]);
  }
  return <section>
    <div className="page-heading"><h1>Unidades</h1><Link to="/integraciones">Ver integraciones</Link></div>
    <div className="toolbar">
      <label>Buscar por nombre<input type="search" maxLength={500} value={params.get("search") ?? params.get("q") ?? ""} onChange={event => filter("search", event.target.value)} /></label>
      <label className="unit-choice"><input type="checkbox" checked={params.get("unassigned") === "true"} onChange={event => filter("unassigned", event.target.checked ? "true" : "")} />Solo sin asignar</label>
    </div>
    {summary && <BulkAssignmentSummary result={summary.result} names={summary.names} />}
    {canEdit && <div className="toolbar"><span>{selected.length} seleccionadas</span><button disabled={selected.length === 0 || query.isFetching} onClick={() => setOpen(true)}>Asignar seleccionadas a un cliente</button></div>}
    {query.isPending ? <p role="status">Cargando unidades…</p> : query.isError ?
      <p role="alert">No se pudieron cargar las unidades. <button onClick={() => void query.refetch()}>Reintentar</button></p> :
      query.data.items.length === 0 ? <p>Aún no hay unidades. Revisa tus integraciones.</p> : <>
        <UnitsTable items={query.data.items} canEdit={canEdit} selected={selected} onSelect={setSelected} />
        <div className="pager"><button disabled={!query.data.next_cursor} onClick={() => filter("cursor", query.data.next_cursor ?? "")}>Siguiente</button></div>
      </>}
    {open && canEdit && <BulkAssignmentDialog unitIds={selected} onClose={() => setOpen(false)} onAssigned={assigned} />}
  </section>;
}


