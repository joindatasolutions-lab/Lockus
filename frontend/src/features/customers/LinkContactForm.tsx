import { AccessDenied } from "@/components/AccessDenied";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { useQueryClient } from "@tanstack/react-query";
import { useNavigate, useParams } from "react-router";
import { z } from "zod";
import { api } from "@/lib/api/client";
import { useRole } from "@/app/useRole";
import type { components } from "@/lib/api/schema";
export function LinkContactForm() {
  const { id } = useParams(); const { role, canEdit } = useRole(); const navigate = useNavigate(); const client = useQueryClient(); const [serverError, setServerError] = useState("");
  const { register, handleSubmit, setError, formState: { errors, isSubmitting } } = useForm<components["schemas"]["ContactLink"]>({ defaultValues: { contact_id: "", relationship: "" } });
  async function submit(data: components["schemas"]["ContactLink"]) { const result = z.uuid("Escribe un ID de contacto válido.").safeParse(data.contact_id); if (!result.success) { setError("contact_id", { message: result.error.issues[0]?.message }); setTimeout(() => document.getElementById("link-errors")?.focus(), 0); return; } try { setServerError(""); await api(`/api/v1/customers/${id}/contacts`, { method: "POST", body: JSON.stringify(data) }); await Promise.all([client.invalidateQueries({ queryKey: ["customer-summary", id] }), client.invalidateQueries({ queryKey: ["customer-contacts", id] })]); void navigate(`/clientes/${id}`); } catch { setServerError("No se pudo vincular el contacto."); } }
  if (!role) return <p role="status">Cargando…</p>; if (!canEdit) return <AccessDenied message="No tienes permiso para vincular contactos." />;
  return <section><h1>Vincular contacto</h1><form className="form" noValidate onSubmit={handleSubmit(submit)}><div id="link-errors" tabIndex={-1}>{errors.contact_id && <a href="#contact-id">Revisa el ID del contacto</a>}</div>{serverError && <p role="alert">{serverError}</p>}<label htmlFor="contact-id">ID de contacto</label><input id="contact-id" aria-describedby={errors.contact_id ? "contact-id-error" : undefined} {...register("contact_id")} />{errors.contact_id && <p id="contact-id-error">{errors.contact_id.message}</p>}<label htmlFor="relationship">Relación</label><input id="relationship" {...register("relationship")} /><button disabled={isSubmitting}>Vincular</button></form></section>;
}

