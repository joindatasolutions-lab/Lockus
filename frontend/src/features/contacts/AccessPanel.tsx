import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { useSearchParams } from "react-router";
import { api } from "@/lib/api/client";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import type { components } from "@/lib/api/schema";
export function AccessPanel({ id }: { id: string }) {
  const client = useQueryClient(); const [params, setParams] = useSearchParams(); const cursor = params.get("access_cursor") ?? ""; const [revoking, setRevoking] = useState(""); const [serverError, setServerError] = useState("");
  const list = useQuery({ queryKey: ["access-grants", id, cursor], queryFn: () => api<components["schemas"]["Page_GrantView_"]>(`/api/v1/access-grants?contact_id=${encodeURIComponent(id)}${cursor ? `&cursor=${encodeURIComponent(cursor)}` : ""}`), retry: false });
  const { register, handleSubmit, setError, reset, formState: { errors, isSubmitting } } = useForm<{ unit_id: string }>();
  async function submit(data: { unit_id: string }) { const result = z.uuid("Escribe un ID de unidad válido.").safeParse(data.unit_id); if (!result.success) { setError("unit_id", { message: result.error.issues[0]?.message }); setTimeout(() => document.getElementById("access-errors")?.focus(), 0); return; } const payload: components["schemas"]["lockus__domain__clients__schemas__GrantCreate"] = { contact_id: id, unit_id: data.unit_id }; try { setServerError(""); await api("/api/v1/access-grants", { method: "POST", body: JSON.stringify(payload) }); reset(); await client.invalidateQueries({ queryKey: ["access-grants", id] }); } catch { setServerError("No se pudo otorgar el acceso."); } }
  async function revoke() { try { setServerError(""); await api(`/api/v1/access-grants/${revoking}/revoke`, { method: "POST" }); setRevoking(""); await client.invalidateQueries({ queryKey: ["access-grants", id] }); } catch { setRevoking(""); setServerError("No se pudo revocar el acceso."); } }
  return <section><h2>Accesos a unidades</h2>{serverError && <p role="alert">{serverError}</p>}{list.isPending ? <p role="status">Cargando accesos…</p> : list.isError ? <div role="alert">No se pudieron cargar los accesos. <button onClick={() => void list.refetch()}>Reintentar</button></div> : list.data.items.length ? <><ul>{list.data.items.map(item => <li key={item.id}>{item.unit_id} · {item.revoked_at ? "Revocado" : "Vigente"} {!item.revoked_at && <button onClick={() => setRevoking(item.id)}>Revocar</button>}</li>)}</ul><button disabled={!list.data.next_cursor} onClick={() => { const next = new URLSearchParams(params); next.set("access_cursor", list.data.next_cursor ?? ""); setParams(next); }}>Siguiente</button></> : <p>Aún no hay accesos. Otorga acceso a una unidad asignada al cliente.</p>}<form className="form" noValidate onSubmit={handleSubmit(submit)}><h3>Otorgar acceso</h3><div id="access-errors" tabIndex={-1}>{errors.unit_id && <a href="#access-unit">Revisa la unidad</a>}</div><label htmlFor="access-unit">ID de unidad</label><input id="access-unit" aria-describedby={errors.unit_id ? "access-error" : undefined} {...register("unit_id")} />{errors.unit_id && <p id="access-error">{errors.unit_id.message}</p>}<button disabled={isSubmitting}>Otorgar</button></form>{revoking && <ConfirmDialog title="Revocar acceso" onClose={() => setRevoking("")} onConfirm={() => void revoke()}><p>El contacto dejará de tener este acceso.</p></ConfirmDialog>}</section>;
}


