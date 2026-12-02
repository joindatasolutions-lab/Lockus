import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useParams, useSearchParams } from "react-router";
import { api } from "@/lib/api/client";
import { useRole } from "@/app/useRole";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import type { components } from "@/lib/api/schema";
import { AssignmentForm } from "@/features/units/AssignmentForm";
import { AssignmentHistory } from "@/features/units/AssignmentHistory";
export function UnitDetailPage() {
  const { id } = useParams(); const { canEdit } = useRole(); const [params, setParams] = useSearchParams(); const client = useQueryClient(); const [closing, setClosing] = useState(""); const [serverError, setServerError] = useState("");
  const unit = useQuery({ queryKey: ["unit", id], queryFn: () => api<components["schemas"]["UnitView"]>(`/api/v1/units/${id}`), retry: false });
  const list = useQuery({ queryKey: ["assignments", id, params.get("cursor")], queryFn: () => api<components["schemas"]["Page_AssignmentView_"]>(`/api/v1/units/${id}/assignments?${params.toString()}`), retry: false });
  async function assign(customerId: string) {
    try {
      setServerError("");
      const payload: components["schemas"]["AssignmentCreate"] = { customer_id: customerId, valid_from: new Date().toISOString() };
      await api(`/api/v1/units/${id}/assignments`, { method: "POST", body: JSON.stringify(payload) });
      await Promise.all([client.invalidateQueries({ queryKey: ["assignments", id] }), client.invalidateQueries({ queryKey: ["units"] }), client.invalidateQueries({ queryKey: ["unit", id] })]);
      return true;
    } catch { setServerError("No se pudo asignar la unidad."); return false; }
  }
  async function close() { try { setServerError(""); await api(`/api/v1/assignments/${closing}/close`, { method: "POST", body: JSON.stringify({}) }); setClosing(""); await Promise.all([client.invalidateQueries({ queryKey: ["assignments", id] }), client.invalidateQueries({ queryKey: ["units"] }), client.invalidateQueries({ queryKey: ["unit", id] })]); } catch { setClosing(""); setServerError("No se pudo cerrar la asignación."); } }
  if (unit.isPending || list.isPending) return <p role="status">Cargando unidad…</p>; if (unit.isError || list.isError) return <div role="alert">No se pudo cargar la unidad. <button onClick={() => { void unit.refetch(); void list.refetch(); }}>Reintentar</button></div>;
  return <section>
    <h1>{unit.data.name}</h1><h2>Asignaciones</h2>
    {serverError && <p role="alert">{serverError} <button onClick={() => { setServerError(""); void list.refetch(); }}>Reintentar</button></p>}
    <AssignmentHistory items={list.data.items} canEdit={canEdit} onClose={setClosing} />
    {list.data.items.length > 0 && <button disabled={!list.data.next_cursor} onClick={() => { const next = new URLSearchParams(params); next.set("cursor", list.data.next_cursor ?? ""); setParams(next); }}>Siguiente</button>}
    {canEdit && <><h2>Asignar a cliente</h2><AssignmentForm onAssign={assign} /></>}
    {closing && <ConfirmDialog title="Cerrar asignación" onClose={() => setClosing("")} onConfirm={() => void close()}><p>La unidad dejará de estar asignada al cliente.</p></ConfirmDialog>}
  </section>;
}
