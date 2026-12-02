import { useEffect, useRef } from "react";
import type { components } from "@/lib/api/schema";

type Props = { result: components["schemas"]["BulkAssignmentResult"]; names: ReadonlyMap<string, string> };
const reasons = { unit_not_found: "Unidad no disponible", overlaps_existing_assignment: "Ya tiene una asignación que se solapa con la nueva" };

export function BulkAssignmentSummary({ result, names }: Props) {
  const summary = useRef<HTMLDivElement>(null);
  useEffect(() => { summary.current?.focus(); }, [result]);
  return <div ref={summary} tabIndex={-1} aria-live="polite">
    <p>Se asignaron {result.assigned.length} unidades. Se omitieron {result.skipped.length}.</p>
    {result.skipped.length > 0 ? <ul aria-label="Unidades omitidas">{result.skipped.map(item =>
      <li key={item.unit_id}>{names.get(item.unit_id) ?? "Unidad no disponible"}: {reasons[item.code]}</li>)}</ul> : <p>No hubo unidades omitidas.</p>}
  </div>;
}
