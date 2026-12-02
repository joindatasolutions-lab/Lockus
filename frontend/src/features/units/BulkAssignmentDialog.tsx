import { useId } from "react";
import { useMutation } from "@tanstack/react-query";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { api } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";
import { AssignmentForm } from "@/features/units/AssignmentForm";

type Result = components["schemas"]["BulkAssignmentResult"];
type Props = { unitIds: string[]; onClose: () => void; onAssigned: (result: Result) => void };

export function BulkAssignmentDialog({ unitIds, onClose, onAssigned }: Props) {
  const formId = useId();
  const mutation = useMutation({
    mutationFn: (customerId: string) => {
      const body: components["schemas"]["BulkAssignmentCreate"] = { unit_ids: unitIds };
      return api<Result>(`/api/v1/customers/${customerId}/unit-assignments`, { method: "POST", body: JSON.stringify(body) });
    },
    onSuccess: onAssigned,
  });
  async function assign(customerId: string) { try { await mutation.mutateAsync(customerId); return true; } catch { return false; } }
  return <ConfirmDialog title="Asignar seleccionadas a un cliente" onClose={() => { if (!mutation.isPending) onClose(); }}
    confirmDisabled={mutation.isPending} onConfirm={() => { if (!mutation.isPending) (document.getElementById(formId) as HTMLFormElement | null)?.requestSubmit(); }}>
    <p>{unitIds.length} unidades seleccionadas.</p>
    <AssignmentForm formId={formId} hideSubmit onAssign={assign} disabled={mutation.isPending} />
    {mutation.isPending && <p role="status">Asignando unidades…</p>}
    {mutation.isError && <p role="alert">No se pudieron asignar las unidades. <button type="button" onClick={() => (document.getElementById(formId) as HTMLFormElement | null)?.requestSubmit()}>Reintentar</button></p>}
  </ConfirmDialog>;
}
