import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { api } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";
type User = components["schemas"]["UserView"];
type Fields = { email: string; display_name: string; role: "admin" | "operator" | "viewer"; password: string };
const schema = z.object({ email: z.string().trim().min(3).max(254).regex(/^[^\s@]+@[^\s@]+$/), display_name: z.string().trim().min(1).max(200), role: z.enum(["admin", "operator", "viewer"]), password: z.string().min(5) });
export function UserForm({ user, tenantId, onDone }: { user?: User; tenantId?: string; onDone: () => void }) {
  const { register, handleSubmit, setError, formState: { errors, isSubmitting } } = useForm<Fields>({ defaultValues: { email: "", display_name: user?.display_name ?? "", role: user?.role === "admin" || user?.role === "operator" ? user.role : "viewer", password: "" } });
  const [error, setServerError] = useState("");
  async function submit(data: Fields) {
    const result = schema.safeParse(user ? { ...data, email: "edit@example.com", password: "12345" } : data);
    if (!result.success) { for (const issue of result.error.issues) { const key = issue.path[0]; if (key === "email" || key === "display_name" || key === "password" || key === "role") setError(key, { message: "Revisa este campo." }); } return; }
    try { setServerError(""); await api(user ? `/api/v1/users/${user.id}` : "/api/v1/users", { method: user ? "PATCH" : "POST", headers: tenantId ? { "X-Tenant-Id": tenantId } : undefined, body: JSON.stringify(user ? { display_name: data.display_name, role: data.role } : result.data) }); onDone(); } catch { setServerError("No se pudo guardar el usuario. Inténtalo de nuevo."); }
  }
  return <form className="form" noValidate onSubmit={handleSubmit(submit)}><h2>{user ? "Editar usuario" : "Crear usuario"}</h2>{error && <p role="alert">{error}</p>}
    {!user && <><label htmlFor="user-email">Correo</label><input id="user-email" type="email" aria-describedby={errors.email ? "user-email-error" : undefined} {...register("email")} />{errors.email && <p id="user-email-error">{errors.email.message}</p>}</>}
    <label htmlFor="user-name">Nombre</label><input id="user-name" aria-describedby={errors.display_name ? "user-name-error" : undefined} {...register("display_name")} />{errors.display_name && <p id="user-name-error">{errors.display_name.message}</p>}
    <label htmlFor="user-role">Rol</label><select id="user-role" {...register("role")}><option value="admin">Administrador</option><option value="operator">Operador</option><option value="viewer">Consulta</option></select>
    {!user && <><label htmlFor="user-password">Contraseña inicial</label><input id="user-password" type="password" autoComplete="new-password" aria-describedby={errors.password ? "user-password-error" : undefined} {...register("password")} />{errors.password && <p id="user-password-error">Usa al menos 5 caracteres.</p>}</>}
    <button disabled={isSubmitting}>Guardar</button> <button type="button" onClick={onDone}>Cancelar</button></form>;
}
