import { useEffect, useId, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api, ApiError } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";

export function WhatsAppPasswordDialog({ id, onClose, onForbidden }: {
  id: string;
  onClose: () => void;
  onForbidden: () => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  const [copied, setCopied] = useState(false);
  const [copyFailed, setCopyFailed] = useState(false);
  const [copying, setCopying] = useState(false);
  const password = useQuery({
    queryKey: ["whatsapp-password", id],
    queryFn: ({ signal }) => api<components["schemas"]["PasswordView"]>(`/api/v1/contacts/${encodeURIComponent(id)}/whatsapp-access/password`, { signal, cache: "no-store" }),
    gcTime: 0, staleTime: 0, retry: false, refetchOnWindowFocus: false,
  });
  useEffect(() => {
    const previous = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    dialog.current?.showModal();
    dialog.current?.querySelector<HTMLButtonElement>("button")?.focus();
    return () => previous?.focus();
  }, []);
  useEffect(() => {
    if (password.error instanceof ApiError && password.error.status === 403) onForbidden();
  }, [password.error, onForbidden]);
  useEffect(() => {
    if (!password.data) return;
    const remaining = new Date(password.data.expires_at).getTime() - Date.now();
    const timer = window.setTimeout(onClose, Math.max(0, Math.min(remaining, 2_147_483_647)));
    return () => window.clearTimeout(timer);
  }, [password.data, onClose]);

  async function copy() {
    if (!password.data?.whatsapp_url || copying) return;
    setCopying(true); setCopied(false); setCopyFailed(false);
    try { await navigator.clipboard.writeText(password.data.whatsapp_url); setCopied(true); }
    catch { setCopyFailed(true); }
    finally { setCopying(false); }
  }

  return <dialog ref={dialog} className="dialog whatsapp-password" aria-labelledby={titleId}
    onCancel={event => { event.preventDefault(); onClose(); }} onClose={onClose}>
    <h2 id={titleId}>Acceso por WhatsApp: contraseña</h2>
    <button type="button" onClick={onClose}>Ocultar contraseña</button>
    {password.isPending ? <p role="status">Cargando contraseña…</p> : password.isError ?
      <div role="alert">No se pudo consultar la contraseña. Puede haber vencido o sido revocada. <button type="button" onClick={() => void password.refetch()}>Reintentar</button></div> : <>
        <dl><dt>Usuario</dt><dd translate="no">{password.data.username}</dd>
          <dt>Contraseña</dt><dd translate="no">{password.data.password}</dd></dl>
        <h3>Texto listo para compartir</h3>
        <p className="whatsapp-access-text" translate="no">{password.data.access_text}</p>
        {password.data.whatsapp_url ? <div className="whatsapp-access-actions">
          <a className="btn" href={password.data.whatsapp_url} target="_blank" rel="noopener noreferrer" referrerPolicy="no-referrer">Abrir en WhatsApp</a>
          <button type="button" disabled={copying} onClick={() => void copy()}>Copiar enlace</button>
        </div> : <p>Falta configurar el número público de WhatsApp para obtener el enlace.</p>}
        {copying && <p role="status">Copiando enlace…</p>}
        {copied && <p role="status">Enlace copiado.</p>}
        {copyFailed && <div role="alert">No se pudo copiar el enlace. <button type="button" onClick={() => void copy()}>Reintentar</button></div>}
      </>}
  </dialog>;
}
