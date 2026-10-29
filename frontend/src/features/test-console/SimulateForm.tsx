import { useForm } from "react-hook-form";
import { useMutation } from "@tanstack/react-query";
import { z } from "zod";
import { api } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";
type Fields = components["schemas"]["SimulateInput"] & { tenant: string };
const schema = z.object({ tenant: z.uuid("Escribe una organización válida."), phone: z.string().regex(/^\+[1-9][0-9]{7,14}$/, "Escribe un número en formato internacional."), body: z.string().min(1, "Escribe un mensaje.").max(4096) });
export function SimulateForm() {
  const { register, handleSubmit, setError, formState: { errors } } = useForm<Fields>();
  const mutation = useMutation({ mutationFn: (data: Fields) => api<components["schemas"]["SimulationResult"]>("/api/v1/test-console/simulate-inbound", { method: "POST", headers: { "X-Tenant-Id": data.tenant }, body: JSON.stringify({ phone: data.phone, body: data.body }) }) });
  function submit(data: Fields) { const parsed = schema.safeParse(data); if (!parsed.success) { for (const issue of parsed.error.issues) { const field = issue.path[0]; if (field === "tenant" || field === "phone" || field === "body") setError(field, { message: issue.message }); } return; } mutation.mutate(parsed.data); }
  return <form className="form" noValidate onSubmit={handleSubmit(submit)}><h2>Simular mensaje entrante</h2><label htmlFor="simulate-tenant">Organización</label><input id="simulate-tenant" aria-describedby={errors.tenant ? "simulate-tenant-error" : undefined} {...register("tenant")} />{errors.tenant && <p id="simulate-tenant-error">{errors.tenant.message}</p>}<label htmlFor="simulate-phone">Número de prueba</label><input id="simulate-phone" aria-describedby={errors.phone ? "simulate-phone-error" : undefined} {...register("phone")} />{errors.phone && <p id="simulate-phone-error">{errors.phone.message}</p>}<label htmlFor="simulate-body">Mensaje</label><input id="simulate-body" aria-describedby={errors.body ? "simulate-body-error" : undefined} {...register("body")} />{errors.body && <p id="simulate-body-error">{errors.body.message}</p>}<button disabled={mutation.isPending}>Simular</button>{mutation.isError && <p role="alert">No se pudo simular el mensaje.</p>}{mutation.data && <p role="status">Ejecución {mutation.data.test_run_id} encolada.</p>}</form>;
}
