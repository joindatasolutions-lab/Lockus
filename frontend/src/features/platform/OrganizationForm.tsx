import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { api } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";
type Tenant = components["schemas"]["TenantView"];
type Fields = { name: string; slug: string; email: string; display_name: string; password: string; status: "active" | "suspended" };
const schema = z.object({ name: z.string().trim().min(1).max(200), slug: z.string().regex(/^[a-z0-9][a-z0-9-]{1,38}$/), email: z.string().trim().regex(/^[^\s@]+@[^\s@]+$/), display_name: z.string().trim().min(1).max(200), password: z.string().min(5), status: z.enum(["active", "suspended"]) });
export function OrganizationForm({ tenant, onDone }: { tenant?: Tenant; onDone: () => void }) {
  const { register, handleSubmit, setError, formState: { errors, isSubmitting } } = useForm<Fields>({ defaultValues: { name: tenant?.name ?? "", slug: "", email: "", display_name: "", password: "", status: tenant?.status === "suspended" ? "suspended" : "active" } });
  const [error, setServerError] = useState(""); const [created, setCreated] = useState<Tenant | null>(null);
  async function submit(data: Fields) {
    let saved = created;
    const result = schema.safeParse(tenant ? { ...data, slug: "edit", email: "edit@example.com", display_name: "edit", password: "12345" } : data);
    if (!result.success) { for (const issue of result.error.issues) { const key = issue.path[0]; if (key === "name" || key === "slug" || key === "email" || key === "display_name" || key === "password") setError(key, { message: "Revisa este campo." }); } return; }
    try { setServerError(""); if (tenant) { await api(`/api/v1/tenants/${tenant.id}`, { method: "PATCH", body: JSON.stringify({ name: data.name, status: data.status }) }); } else { const org = created ?? await api<Tenant>("/api/v1/tenants", { method: "POST", body: JSON.stringify({ name: data.name, slug: data.slug }) }); saved = org; setCreated(org); await api(`/api/v1/tenants/${org.id}/admins`, { method: "POST", body: JSON.stringify({ email: data.email, display_name: data.display_name, password: data.password, role: "admin" }) }); } onDone(); } catch { setServerError(saved ? "La organización ya existe, pero no se pudo crear su administrador. Corrige los datos y reintenta." : "No se pudo guardar. Si se creó la organización, revisa la lista antes de reintentar."); }
  }
  return <form className="form" noValidate onSubmit={handleSubmit(submit)}><h2>{tenant ? "Editar organización" : "Crear organización"}</h2>{error && <p role="alert">{error}</p>}
    <label htmlFor="org-name">Nombre</label><input id="org-name" readOnly={!!created} aria-describedby={errors.name ? "org-name-error" : undefined} {...register("name")} />{errors.name && <p id="org-name-error">{errors.name.message}</p>}
    {tenant ? <><label htmlFor="org-status">Estado</label><select id="org-status" {...register("status")}><option value="active">Activa</option><option value="suspended">Suspendida</option></select></> : <><label htmlFor="org-slug">Slug</label><input id="org-slug" readOnly={!!created} aria-describedby={errors.slug ? "org-slug-error" : undefined} {...register("slug")} />{errors.slug && <p id="org-slug-error">Usa de 2 a 39 letras minúsculas, números o guiones.</p>}<h3>Primer administrador</h3><label htmlFor="org-email">Correo</label><input id="org-email" type="email" aria-describedby={errors.email ? "org-email-error" : undefined} {...register("email")} />{errors.email && <p id="org-email-error">{errors.email.message}</p>}<label htmlFor="org-admin">Nombre del administrador</label><input id="org-admin" aria-describedby={errors.display_name ? "org-admin-error" : undefined} {...register("display_name")} />{errors.display_name && <p id="org-admin-error">{errors.display_name.message}</p>}<label htmlFor="org-password">Contraseña inicial</label><input id="org-password" type="password" autoComplete="new-password" aria-describedby={errors.password ? "org-password-error" : undefined} {...register("password")} />{errors.password && <p id="org-password-error">Usa al menos 5 caracteres.</p>}</>}
    <button disabled={isSubmitting}>Guardar</button> <button type="button" onClick={onDone}>Cancelar</button></form>;
}
