import { useEffect, useRef } from "react";
import type { ReactNode } from "react";

export function ConfirmDialog({ title, children, onClose, onConfirm, confirmDisabled = false }: { title: string; children: ReactNode; onClose: () => void; onConfirm: () => void; confirmDisabled?: boolean }) {
  const dialog = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const previous = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    dialog.current?.querySelector<HTMLElement>("button")?.focus();
    return () => previous?.focus();
  }, []);
  function keyDown(event: React.KeyboardEvent<HTMLDivElement>) {
    if (event.key === "Escape") { event.preventDefault(); onClose(); return; }
    if (event.key !== "Tab") return;
    const elements = Array.from(dialog.current?.querySelectorAll<HTMLElement>('button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), a[href], [tabindex]:not([tabindex="-1"])') ?? []);
    if (!elements.length) { event.preventDefault(); return; }
    const first = elements[0]; const last = elements[elements.length - 1];
    if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last?.focus(); }
    else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first?.focus(); }
  }
  return <div className="dialog-backdrop"><div ref={dialog} className="dialog" role="dialog" aria-modal="true" aria-labelledby="dialog-title" onKeyDown={keyDown}><h2 id="dialog-title">{title}</h2>{children}<div className="dialog-actions"><button type="button" disabled={confirmDisabled} onClick={onClose}>Cancelar</button><button type="button" disabled={confirmDisabled} onClick={onConfirm}>Confirmar</button></div></div></div>;
}
