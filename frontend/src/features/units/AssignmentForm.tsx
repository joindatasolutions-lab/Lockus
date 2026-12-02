import { Controller, useForm } from "react-hook-form";
import { z } from "zod";
import { CustomerSelector } from "@/features/customers/CustomerSelector";

type Fields = { customer_id: string };
type Props = { onAssign: (customerId: string) => Promise<boolean>; formId?: string; hideSubmit?: boolean; disabled?: boolean };

export function AssignmentForm({ onAssign, formId, hideSubmit, disabled }: Props) {
  const { control, handleSubmit, setError, reset, formState: { errors, isSubmitting } } = useForm<Fields>({ defaultValues: { customer_id: "" } });
  async function submit(data: Fields) {
    const result = z.uuid("Selecciona un cliente.").safeParse(data.customer_id);
    if (!result.success) { setError("customer_id", { message: result.error.issues[0]?.message }, { shouldFocus: true }); return; }
    if (await onAssign(result.data)) reset();
  }
  return <form id={formId} className="form" noValidate onSubmit={handleSubmit(submit)}>
    <Controller name="customer_id" control={control} render={({ field }) =>
      <CustomerSelector inputRef={field.ref} value={field.value} onChange={field.onChange} error={errors.customer_id?.message} disabled={disabled || isSubmitting} />} />
    {!hideSubmit && <button disabled={disabled || isSubmitting}>Asignar</button>}
  </form>;
}
