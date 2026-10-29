import { AccessDenied } from "@/components/AccessDenied";
import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate, useParams } from "react-router";
import { z } from "zod";
import { api } from "@/lib/api/client";
import { useRole } from "@/app/useRole";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { MaskedPhone } from "@/components/MaskedPhone";
import type { components } from "@/lib/api/schema";
type Fields = { name: string; event_type: string; customer_id: string; template_id: string; param_bindings: string; unit_ids: string; recipients: string; stale: string; cooldown: string; is_active: boolean };
type Rule = components["schemas"]["RuleView"];
const schema = z.object({ name: z.string().trim().min(1, "Escribe el nombre."), event_type: z.string().trim().min(1, "Escribe el evento."), customer_id: z.uuid("ID de cliente inválido."), template_id: z.uuid("ID de plantilla inválido."), stale: z.string().regex(/^\d+$/, "Escribe segundos válidos.").refine(v => Number(v) >= 60 && Number(v) <= 86400, "Entre 60 y 86400 segundos."), cooldown: z.string().regex(/^\d+$/, "Escribe segundos válidos."), param_bindings: z.string(), unit_ids: z.string().refine(value => value.split(",").map(item => item.trim()).filter(Boolean).every(item => z.uuid().safeParse(item).success), "Escribe IDs de unidades válidos."), recipients: z.string().refine(value => value.split(",").map(item => item.trim()).filter(Boolean).every(item => z.uuid().safeParse(item).success), "Escribe IDs de contactos válidos."), is_active: z.boolean() });
const split = (value: string) => value.split(",").map(s => s.trim()).filter(Boolean);
export function RuleForm() {
  const { id } = useParams(); const editing = !!id; const { canEdit, role } = useRole(); const navigate = useNavigate(); const client = useQueryClient(); const [serverError, setServerError] = useState(""); const [pending, setPending] = useState<Fields | null>(null);
  const query = useQuery({ queryKey: ["rule", id], queryFn: () => api<Rule>(`/api/v1/rules/${id}`), enabled: editing, retry: false });
  const recipients = useQuery({ queryKey: ["rule-recipients", id], queryFn: async () => { const items: components["schemas"]["ContactView"][] = []; let cursor = ""; do { const page = await api<components["schemas"]["Page_ContactView_"]>(`/api/v1/rules/${id}/recipients${cursor ? `?cursor=${encodeURIComponent(cursor)}` : ""}`); items.push(...page.items); cursor = page.next_cursor ?? ""; } while (cursor); return items; }, enabled: editing && canEdit, retry: false });
  const { register, handleSubmit, reset, setError, formState: { errors, isSubmitting } } = useForm<Fields>({ defaultValues: { name: "", event_type: "", customer_id: "", template_id: "", param_bindings: "", unit_ids: "", recipients: "", stale: "1800", cooldown: "0", is_active: true } });
  useEffect(() => { if (query.data && recipients.data) reset({ name: query.data.name, event_type: query.data.event_type, customer_id: query.data.customer_id, template_id: query.data.template_id, param_bindings: query.data.param_bindings.join(", "), unit_ids: query.data.unit_ids?.join(", ") ?? "", recipients: recipients.data.map(item => item.id).join(", "), stale: String(query.data.stale_after_seconds), cooldown: String(query.data.cooldown_seconds), is_active: query.data.is_active }); }, [query.data, recipients.data, reset]);
  async function submit(data: Fields) {
    const result = schema.safeParse(data); if (!result.success) { for (const issue of result.error.issues) { const field = issue.path[0]; if (typeof field === "string" && field in data) setError(field as keyof Fields, { message: issue.message }); } setTimeout(() => document.getElementById("rule-errors")?.focus(), 0); return; }
    if (editing && changed(data.recipients)) { setPending(data); return; } await save(data);
  }
  function changed(value: string) { return split(value).sort().join(",") !== (recipients.data ?? []).map(item => item.id).sort().join(","); }
  async function save(data: Fields) {
    const common: components["schemas"]["RulePatch"] = { name: data.name, event_type: data.event_type, template_id: data.template_id, param_bindings: split(data.param_bindings), unit_ids: data.unit_ids.trim() ? split(data.unit_ids) : null, stale_after_seconds: Number(data.stale), cooldown_seconds: Number(data.cooldown), is_active: data.is_active };
    const payload: components["schemas"]["RuleCreate"] = { customer_id: data.customer_id, name: data.name, event_type: data.event_type, template_id: data.template_id, param_bindings: split(data.param_bindings), unit_ids: data.unit_ids.trim() ? split(data.unit_ids) : null, stale_after_seconds: Number(data.stale), cooldown_seconds: Number(data.cooldown), is_active: data.is_active, recipient_contact_ids: split(data.recipients) };
    try { setPending(null); setServerError(""); await api(editing ? `/api/v1/rules/${id}` : "/api/v1/rules", { method: editing ? "PATCH" : "POST", body: JSON.stringify(editing ? common : payload) }); if (editing && changed(data.recipients)) await api(`/api/v1/rules/${id}/recipients`, { method: "PUT", body: JSON.stringify({ contact_ids: split(data.recipients) } satisfies components["schemas"]["Recipients"]) }); await client.invalidateQueries({ queryKey: ["rules"] }); void navigate("/reglas"); } catch { setServerError("No se pudo guardar la regla. Revisa los datos e inténtalo de nuevo."); }
  }
  if (!role) return <p role="status">Cargando…</p>; if (!canEdit) return <AccessDenied message="No tienes permiso para editar reglas." />;
  if (editing && (query.isPending || recipients.isPending)) return <p role="status">Cargando regla y destinatarios…</p>; if (editing && (query.isError || recipients.isError)) return <div role="alert">No se pudo cargar la regla o sus destinatarios. <button onClick={() => { void query.refetch(); void recipients.refetch(); }}>Reintentar</button></div>;
  const fields = [["name", "Nombre"], ["event_type", "Tipo de evento"], ["customer_id", "ID de cliente"], ["template_id", "ID de plantilla aprobada"], ["param_bindings", "Parámetros (separados por coma)"], ["unit_ids", "IDs de unidades (separados por coma)"], ["recipients", editing ? "Reemplazar destinatarios (IDs separados por coma)" : "Destinatarios (IDs separados por coma)"], ["stale", "Caducidad en segundos"], ["cooldown", "Espera en segundos"]] as const;
  return <section><h1>{editing ? "Editar regla" : "Crear regla"}</h1>{editing && <section><h2>Destinatarios actuales</h2>{recipients.data?.length ? <ul>{recipients.data.map(item => <li key={item.id}>{item.full_name} · <MaskedPhone phone={item.phone_e164} role={role} /></li>)}</ul> : <p>Aún no hay destinatarios. Agrega sus identificadores en el formulario.</p>}</section>}<form className="form" noValidate onSubmit={handleSubmit(submit)}><div id="rule-errors" tabIndex={-1} aria-live="polite">{Object.keys(errors).length > 0 && <><p>Revisa los campos:</p>{fields.filter(([key]) => errors[key]).map(([key, label]) => <a key={key} href={`#rule-${key}`}>{label} </a>)}</>}</div>{serverError && <p role="alert">{serverError}</p>}{fields.map(([key, label]) => <div key={key}><label htmlFor={`rule-${key}`}>{label}</label><input id={`rule-${key}`} readOnly={editing && key === "customer_id"} aria-describedby={errors[key] ? `rule-${key}-error` : undefined} {...register(key)} />{errors[key] && <p id={`rule-${key}-error`}>{errors[key]?.message}</p>}</div>)}<label><input type="checkbox" {...register("is_active")} /> Regla activa</label><button disabled={isSubmitting}>Guardar</button></form>{pending && <ConfirmDialog title="Reemplazar destinatarios" onClose={() => setPending(null)} onConfirm={() => void save(pending)}><p>La lista indicada reemplazará todos los destinatarios actuales.</p></ConfirmDialog>}</section>;
}




