import { useId, useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { api, ApiError } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";

const credentialSchema = z.object({
  username: z.string().regex(/^[a-z0-9._-]{3,30}$/, "Usa de 3 a 30 caracteres: minúsculas, números, punto, guion o guion bajo."),
});

export function WhatsAppCredentialForm({ id, suggestion, onGenerated, onForbidden }: {
  id: string;
  suggestion: string;
  onGenerated: () => Promise<void>;
  onForbidden: () => void;
}) {
  const fieldId = useId();
  const [failed, setFailed] = useState(false);
  const { register, handleSubmit, setError, formState: { errors, isSubmitting } } = useForm<components["schemas"]["CredentialCreate"]>({
    defaultValues: { username: suggestion },
  });

  async function generate(values: components["schemas"]["CredentialCreate"]) {
    setFailed(false);
    const result = credentialSchema.safeParse(values);
    if (!result.success) {
      setError("username", { message: result.error.issues[0]?.message }, { shouldFocus: true });
      return;
    }
    try {
      await api<components["schemas"]["CredentialView"]>(`/api/v1/contacts/${encodeURIComponent(id)}/whatsapp-access/credential`, {
        method: "POST", body: JSON.stringify(result.data),
      });
      await onGenerated();
    } catch (error) {
      if (error instanceof ApiError && error.status === 403) { onForbidden(); return; }
      if (error instanceof ApiError && error.status === 409) {
        const message = error.code === "consent_required"
          ? "Registra primero el consentimiento vigente del contacto para generar su acceso por WhatsApp."
          : error.code === "usuario_en_uso" ? "Este usuario ya está en uso. Elige otro." : undefined;
        if (message) { setError("username", { message }, { shouldFocus: true }); return; }
      }
      setFailed(true);
    }
  }

  return <form noValidate onSubmit={handleSubmit(generate)}>
    <label htmlFor={fieldId}>Usuario</label>
    <input id={fieldId} autoComplete="off" autoCapitalize="none" spellCheck={false} maxLength={30}
      aria-invalid={Boolean(errors.username)} aria-describedby={`${fieldId}-hint${errors.username ? ` ${fieldId}-error` : ""}`}
      {...register("username")} />
    <p id={`${fieldId}-hint`}>Sugerido a partir del nombre. Puedes cambiarlo antes de generar el acceso.</p>
    {errors.username && <p id={`${fieldId}-error`} role="alert">{errors.username.message}</p>}
    {failed && <p role="alert">No se pudo generar el acceso. <button type="submit" disabled={isSubmitting}>Reintentar</button></p>}
    {isSubmitting && <p role="status">Generando acceso…</p>}
    <button type="submit" disabled={isSubmitting}>Generar acceso</button>
  </form>;
}
