import { useState } from "react";
import { useForm } from "react-hook-form";
import { useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router";
import { z } from "zod";
import { api } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";
type Fields = components["schemas"]["CustomerCreate"];
const schema = z.object({ name: z.string().trim().min(1, "Escribe el nombre."), status: z.literal("active") });
export function CustomerForm() {
  const { register, handleSubmit, setError, formState: { errors, isSubmitting } } = useForm<Fields>({ defaultValues: { name: "", status: "active" } });
  const [serverError, setServerError] = useState(""); const client = useQueryClient(); const navigate = useNavigate();
  async function submit(data: Fields) {
    const parsed = schema.safeParse(data);
    if (!parsed.success) { setError("name", { message: "Escribe el nombre." }); setTimeout(() => document.getElementById("customer-errors")?.focus(), 0); return; }
    try { setServerError(""); await api("/api/v1/customers", { method: "POST", body: JSON.stringify(parsed.data) }); await client.invalidateQueries({ queryKey: ["customers"] }); void navigate("/clientes"); } catch { setServerError("No se pudo guardar el cliente. Inténtalo de nuevo."); }
  }
  return <section><h1>Crear cliente</h1><form className="form" noValidate onSubmit={handleSubmit(submit)}><div id="customer-errors" tabIndex={-1} aria-live="polite">{errors.name && <><p>Revisa los campos:</p><a href="#name">Nombre</a></>}</div>{serverError && <p role="alert">{serverError}</p>}<label htmlFor="name">Nombre</label><input id="name" aria-describedby={errors.name ? "name-error" : undefined} {...register("name")} />{errors.name && <p id="name-error">{errors.name.message}</p>}<button disabled={isSubmitting}>Guardar</button></form></section>;
}
