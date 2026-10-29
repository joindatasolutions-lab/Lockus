import { useForm } from "react-hook-form";
import { z } from "zod";
import { useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate, useSearchParams } from "react-router";
import { useState } from "react";
import { api } from "@/lib/api/client";
import { Logo } from "@/components/brand/Logo";
import { RouteTrace } from "@/components/brand/RouteTrace";
import type { components } from "@/lib/api/schema";
const schema = z.object({ email: z.email("Escribe un correo válido."), password: z.string().min(1, "Escribe tu contraseña.") });
type Fields = components["schemas"]["Login"];
export function Login() {
  const { register, handleSubmit, setError, formState: { errors, isSubmitting } } = useForm<Fields>();
  const [serverError, setServerError] = useState(""); const [params] = useSearchParams(); const navigate = useNavigate(); const client = useQueryClient();
  async function submit(data: Fields) {
    const result = schema.safeParse(data);
    if (!result.success) { for (const issue of result.error.issues) { const field = issue.path[0]; if (field === "email" || field === "password") setError(field, { message: issue.message }); } document.getElementById("form-errors")?.focus(); return; }
    try { await api("/api/v1/auth/login", { method: "POST", body: JSON.stringify(data) }); await client.invalidateQueries({ queryKey: ["session"] }); const next = params.get("next"); void navigate(next?.startsWith("/") && !next.startsWith("//") ? next : "/", { replace: true }); } catch { setServerError("No se pudo iniciar sesión. Verifica tus datos e inténtalo de nuevo."); }
  }
  return <div className="auth-page"><aside className="auth-brand"><RouteTrace /><span /><div><p className="auth-tagline">Cada alerta de tu flota llega a quien debe actuar.</p><p>Monitorea eventos GPS y avisa por WhatsApp a tus clientes, con consumo y costos bajo control.</p></div></aside><main className="auth-panel"><div className="auth-form"><Link className="auth-logo" to="/"><Logo /></Link><form noValidate onSubmit={handleSubmit(submit)}><h1>Iniciar sesión</h1><p className="lede">Entra con tu cuenta de Lockus.</p><div id="form-errors" tabIndex={-1} aria-live="polite">{Object.keys(errors).length > 0 && <><p>Revisa los campos:</p>{errors.email && <a href="#email">Correo </a>}{errors.password && <a href="#password">Contraseña</a>}</>}</div>{serverError && <p role="alert">{serverError}</p>}<label htmlFor="email">Correo</label><input id="email" autoComplete="username" type="email" inputMode="email" spellCheck={false} placeholder="nombre@empresa.com" aria-describedby={errors.email ? "email-error" : undefined} {...register("email")} />{errors.email && <p id="email-error">{errors.email.message}</p>}<label htmlFor="password">Contraseña</label><input id="password" type="password" autoComplete="current-password" aria-describedby={errors.password ? "password-error" : undefined} {...register("password")} />{errors.password && <p id="password-error">{errors.password.message}</p>}<button type="submit" disabled={isSubmitting}>Entrar</button></form></div></main></div>;
}

