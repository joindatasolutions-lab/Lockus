import { useForm } from "react-hook-form";
import { z } from "zod";
import { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router";
import { api } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";
type Fields = components["schemas"]["ChangePassword"];
const schema = z.object({ current_password: z.string().min(1, "Escribe tu contraseña actual."), new_password: z.string().min(5, "Usa al menos 5 caracteres.") });
export function ChangePassword() {
  const { register, handleSubmit, setError, formState: { errors, isSubmitting } } = useForm<Fields>(); const [serverError, setServerError] = useState(""); const client = useQueryClient(); const navigate = useNavigate();
  async function submit(data: Fields) {
    const result = schema.safeParse(data);
    if (!result.success) { for (const issue of result.error.issues) { const field = issue.path[0]; if (field === "current_password" || field === "new_password") setError(field, { message: issue.message }); } document.getElementById("password-errors")?.focus(); return; }
    try { await api("/api/v1/auth/change-password", { method: "POST", body: JSON.stringify(data) }); await client.invalidateQueries({ queryKey: ["session"] }); void navigate("/", { replace: true }); } catch { setServerError("No se pudo cambiar la contraseña. Inténtalo de nuevo."); }
  }
  return <form className="form" noValidate onSubmit={handleSubmit(submit)}><h1>Cambiar contraseña</h1><div id="password-errors" tabIndex={-1} aria-live="polite">{Object.keys(errors).length > 0 && <><p>Revisa los campos:</p>{errors.current_password && <a href="#current_password">Contraseña actual </a>}{errors.new_password && <a href="#new_password">Nueva contraseña</a>}</>}</div>{serverError && <p role="alert">{serverError}</p>}<label htmlFor="current_password">Contraseña actual</label><input id="current_password" type="password" autoComplete="current-password" aria-describedby={errors.current_password ? "current-error" : undefined} {...register("current_password")} />{errors.current_password && <p id="current-error">{errors.current_password.message}</p>}<label htmlFor="new_password">Nueva contraseña</label><input id="new_password" type="password" autoComplete="new-password" aria-describedby={errors.new_password ? "new-error" : undefined} {...register("new_password")} />{errors.new_password && <p id="new-error">{errors.new_password.message}</p>}<button type="submit" disabled={isSubmitting}>Guardar contraseña</button></form>;
}


