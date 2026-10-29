const labels: Record<string, [string, string]> = {
  active: ["Activo", "success"], approved: ["Aprobada", "success"], sent: ["Enviado", "success"], delivered: ["Entregado", "success"], read: ["Leído", "success"], processed: ["Procesado", "success"], done: ["Listo", "success"], ok: ["Operando", "success"], opt_in: ["Con consentimiento", "success"],
  pending: ["Pendiente", "warning"], queued: ["En cola", "warning"], processing: ["Procesando", "warning"], draft: ["Borrador", "warning"], paused: ["En pausa", "warning"], degraded: ["Degradado", "warning"], pending_official_rate: ["Tarifa pendiente", "warning"],
  failed: ["Fallido", "danger"], dead: ["Agotado", "danger"], rejected: ["Rechazada", "danger"], blocked: ["Bloqueado", "danger"], blocked_by_budget: ["Bloqueado por presupuesto", "danger"], opt_out: ["Sin consentimiento", "danger"], error: ["Error", "danger"],
  inactive: ["Inactivo", "neutral"], ignored: ["Ignorado", "neutral"], archived: ["Archivado", "neutral"], disabled: ["Deshabilitado", "neutral"], closed: ["Cerrado", "neutral"], revoked: ["Revocado", "neutral"],
};

export function StatusBadge({ value }: { value: string | null | undefined }) {
  if (!value) return null;
  const [text, tone] = labels[value] ?? [value, "neutral"];
  return <span className={tone === "neutral" ? "badge" : `badge badge-${tone}`}>{text}</span>;
}
