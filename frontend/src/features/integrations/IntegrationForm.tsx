import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { api } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";
type Integration = components["schemas"]["IntegrationView"];
type Fields = { name: string; base_url: string; secret_ref: string; webhook_secret_ref: string; status: "active" | "paused" };
const reference = z.string().regex(/^[A-Z][A-Z0-9_]{2,63}$/);
const schema = z.object({ name: z.string().trim().min(1).max(500), base_url: z.string().url().refine(value => { try { const url = new URL(value); return url.protocol === "https:" && !url.username && !url.password && !url.search && !url.hash; } catch { return false; } }), secret_ref: reference, webhook_secret_ref: reference, status: z.enum(["active", "paused"]) });
export function IntegrationForm({ integration, onDone }: { integration?: Integration; onDone: () => void }) {
  const { register, handleSubmit, setError, formState: { errors, isSubmitting } } = useForm<Fields>({ defaultValues: { name: integration?.name ?? "", base_url: integration?.base_url ?? "https://hst-api.wialon.com", secret_ref: integration?.secret_ref ?? "WIALON_TOKEN_MAIN", webhook_secret_ref: integration?.webhook_secret_ref ?? "WIALON_WEBHOOK_KEY_MAIN", status: integration?.status ?? "active" } }); const [error, setServerError] = useState("");
  async function submit(data: Fields) { const result = schema.safeParse(data); if (!result.success) { for (const issue of result.error.issues) { const key = issue.path[0]; if (key === "name" || key === "base_url" || key === "secret_ref" || key === "webhook_secret_ref") setError(key, { message: "Revisa este campo." }); } return; } try { setServerError(""); await api(integration ? `/api/v1/wialon-integrations/${integration.id}` : "/api/v1/wialon-integrations", { method: integration ? "PATCH" : "POST", body: JSON.stringify(result.data) }); onDone(); } catch { setServerError("No se pudo guardar la integración. Inténtalo de nuevo."); } }
  return <form className="form" noValidate onSubmit={handleSubmit(submit)}><h2>{integration ? "Editar integración" : "Crear integración"}</h2>{error && <p role="alert">{error}</p>}
    <label htmlFor="integration-name">Nombre</label><input id="integration-name" aria-describedby={errors.name ? "integration-name-error" : undefined} {...register("name")} />{errors.name && <p id="integration-name-error">{errors.name.message}</p>}
    <label htmlFor="integration-url">URL base</label><input id="integration-url" type="url" aria-describedby={errors.base_url ? "integration-url-error" : undefined} {...register("base_url")} />{errors.base_url && <p id="integration-url-error">Escribe una URL HTTPS válida sin credenciales ni parámetros.</p>}
    <p id="references-help">Estas referencias son nombres de variables de entorno, nunca los valores de los tokens o claves.</p>
    <label htmlFor="integration-secret">Referencia del token</label><input id="integration-secret" aria-describedby={errors.secret_ref ? "integration-secret-error references-help" : "references-help"} {...register("secret_ref")} />{errors.secret_ref && <p id="integration-secret-error">Usa un nombre de variable en mayúsculas.</p>}
    <label htmlFor="integration-webhook">Referencia de la clave del webhook</label><input id="integration-webhook" aria-describedby={errors.webhook_secret_ref ? "integration-webhook-error references-help" : "references-help"} {...register("webhook_secret_ref")} />{errors.webhook_secret_ref && <p id="integration-webhook-error">Usa un nombre de variable en mayúsculas.</p>}
    <label htmlFor="integration-status">Estado</label><select id="integration-status" {...register("status")}><option value="active">Activa</option><option value="paused">Pausada</option></select><button disabled={isSubmitting}>Guardar</button> <button type="button" onClick={onDone}>Cancelar</button></form>;
}
