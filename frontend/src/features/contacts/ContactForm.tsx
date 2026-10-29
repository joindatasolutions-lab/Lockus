import { useState } from "react";
import { useForm } from "react-hook-form";
import { useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router";
import { z } from "zod";
import { api } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";
type Fields = components["schemas"]["ContactCreate"];
const schema = z.object({ full_name: z.string().trim().min(1, "Escribe el nombre."), phone_e164: z.string().regex(/^\+[1-9]\d{1,14}$/, "Teléfono inválido (formato E.164, ej. +5215512345678)"), status: z.literal("active") });
export function ContactForm() {
  const { register, handleSubmit, setError, formState: { errors, isSubmitting } } = useForm<Fields>({ defaultValues: { full_name: "", phone_e164: "", status: "active" } });
  const [serverError, setServerError] = useState(""); const client = useQueryClient(); const navigate = useNavigate();
  async function submit(data: Fields) {
    const parsed = schema.safeParse(data);
    if (!parsed.success) { for (const issue of parsed.error.issues) { const field = issue.path[0]; if (field === "full_name" || field === "phone_e164") setError(field, { message: issue.message }); } setTimeout(() => document.getElementById("contact-errors")?.focus(), 0); return; }
    try { setServerError(""); await api("/api/v1/contacts", { method: "POST", body: JSON.stringify(parsed.data) }); await client.invalidateQueries({ queryKey: ["contacts"] }); void navigate("/contactos"); } catch { setServerError("No se pudo guardar el contacto. Inténtalo de nuevo."); }
  }
  return <section><h1>Crear contacto</h1><form className="form" noValidate onSubmit={handleSubmit(submit)}><div id="contact-errors" tabIndex={-1} aria-live="polite">{(errors.full_name || errors.phone_e164) && <><p>Revisa los campos:</p>{errors.full_name && <a href="#full_name">Nombre </a>}{errors.phone_e164 && <a href="#phone_e164">Teléfono</a>}</>}</div>{serverError && <p role="alert">{serverError}</p>}<label htmlFor="full_name">Nombre</label><input id="full_name" aria-describedby={errors.full_name ? "full_name-error" : undefined} {...register("full_name")} />{errors.full_name && <p id="full_name-error">{errors.full_name.message}</p>}<label htmlFor="phone_e164">Teléfono</label><input id="phone_e164" type="tel" aria-describedby={errors.phone_e164 ? "phone_e164-error" : undefined} {...register("phone_e164")} />{errors.phone_e164 && <p id="phone_e164-error">{errors.phone_e164.message}</p>}<button disabled={isSubmitting}>Guardar</button></form></section>;
}
