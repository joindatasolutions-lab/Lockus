import { AccessDenied } from "@/components/AccessDenied";
import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate, useParams } from "react-router";
import { z } from "zod";
import { api } from "@/lib/api/client";
import { useRole } from "@/app/useRole";
import type { components } from "@/lib/api/schema";
type Template = components["schemas"]["TemplateView"];
type Fields = { name: string; meta_template_name: string; language: string; category: "utility" | "marketing" | "authentication"; body_preview: string; param_names: string };
const schema = z.object({ name: z.string().trim().min(1, "Escribe el nombre."), meta_template_name: z.string().trim().min(1, "Escribe el nombre de Meta."), language: z.string().trim().min(1, "Escribe el idioma."), category: z.enum(["utility", "marketing", "authentication"]), body_preview: z.string().min(1, "Escribe el contenido."), param_names: z.string() });
export function TemplateForm() {
  const { id } = useParams(); const editing = !!id; const { role, canEdit } = useRole(); const navigate = useNavigate(); const client = useQueryClient(); const [serverError, setServerError] = useState("");
  const query = useQuery({ queryKey: ["templates", id], queryFn: async () => { let cursor = ""; do { const page = await api<components["schemas"]["Page_TemplateView_"]>(`/api/v1/templates?limit=200${cursor ? `&cursor=${encodeURIComponent(cursor)}` : ""}`); const found = page.items.find(item => item.id === id); if (found) return found; cursor = page.next_cursor ?? ""; } while (cursor); return null; }, enabled: editing, retry: false });
  const template: Template | null | undefined = query.data;
  const { register, handleSubmit, reset, setError, formState: { errors, isSubmitting } } = useForm<Fields>({ defaultValues: { name: "", meta_template_name: "", language: "es_MX", category: "utility", body_preview: "", param_names: "" } });
  useEffect(() => { if (template && (template.category === "utility" || template.category === "marketing" || template.category === "authentication")) reset({ name: template.name, meta_template_name: template.meta_template_name, language: template.language, category: template.category, body_preview: template.body_preview, param_names: template.param_names.join(", ") }); }, [template, reset]);
  async function submit(data: Fields) { const result = schema.safeParse(data); if (!result.success) { for (const issue of result.error.issues) { const field = issue.path[0]; if (typeof field === "string" && field in data) setError(field as keyof Fields, { message: issue.message }); } setTimeout(() => document.getElementById("template-errors")?.focus(), 0); return; } const payload: components["schemas"]["TemplateCreate"] = { ...data, param_names: data.param_names.split(",").map(s => s.trim()).filter(Boolean) }; try { setServerError(""); await api(editing ? `/api/v1/templates/${id}` : "/api/v1/templates", { method: editing ? "PATCH" : "POST", body: JSON.stringify(payload) }); await client.invalidateQueries({ queryKey: ["templates"] }); void navigate("/plantillas"); } catch { setServerError("No se pudo guardar la plantilla. Inténtalo de nuevo."); } }
  if (!role) return <p role="status">Cargando…</p>; if (!canEdit) return <AccessDenied message="No tienes permiso para editar plantillas." />; if (editing && query.isPending) return <p role="status">Cargando plantilla…</p>; if (editing && query.isError) return <div role="alert">No se pudo cargar la plantilla. <button onClick={() => void query.refetch()}>Reintentar</button></div>; if (editing && !template) return <p role="alert">No se encontró la plantilla en esta página.</p>;
  const fields = [["name", "Nombre"], ["meta_template_name", "Nombre de Meta"], ["language", "Idioma"], ["body_preview", "Contenido"], ["param_names", "Parámetros (separados por coma)"]] as const;
  return <section><h1>{editing ? "Editar plantilla" : "Crear plantilla"}</h1><form className="form" noValidate onSubmit={handleSubmit(submit)}><div id="template-errors" tabIndex={-1} aria-live="polite">{Object.keys(errors).length > 0 && <><p>Revisa los campos:</p>{fields.filter(([key]) => errors[key]).map(([key, label]) => <a key={key} href={`#template-${key}`}>{label} </a>)}</>}</div>{serverError && <p role="alert">{serverError}</p>}{fields.map(([key, label]) => <div key={key}><label htmlFor={`template-${key}`}>{label}</label><input id={`template-${key}`} aria-describedby={errors[key] ? `template-${key}-error` : undefined} {...register(key)} />{errors[key] && <p id={`template-${key}-error`}>{errors[key]?.message}</p>}</div>)}<label htmlFor="template-category">Categoría</label><select id="template-category" {...register("category")}><option value="utility">Utilidad</option><option value="marketing">Marketing</option><option value="authentication">Autenticación</option></select><button disabled={isSubmitting}>Guardar</button></form></section>;
}


