import { useCallback, useId, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useRole } from "@/app/useRole";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { MaskedPhone } from "@/components/MaskedPhone";
import { api, ApiError } from "@/lib/api/client";
import { WhatsAppCredentialForm } from "@/features/contacts/WhatsAppCredentialForm";
import { WhatsAppPasswordDialog } from "@/features/contacts/WhatsAppPasswordDialog";
import { useWhatsAppLinkCopy } from "@/features/contacts/useWhatsAppLinkCopy";
import type { components } from "@/lib/api/schema";
import "@/features/contacts/whatsapp-access.css";

const dateFormat = new Intl.DateTimeFormat("es-MX", { dateStyle: "medium", timeStyle: "short" });
const date = (value: string) => dateFormat.format(new Date(value));
type DestructiveAction = "credential" | "session";

export function WhatsAppAccessCard({ id }: { id: string }) {
  const { role } = useRole();
  const client = useQueryClient();
  const headingId = useId();
  const [forbidden, setForbidden] = useState(false);
  const [revealing, setRevealing] = useState(false);
  const [confirmation, setConfirmation] = useState<DestructiveAction | null>(null);
  const [notice, setNotice] = useState("");
  const onForbidden = useCallback(() => setForbidden(true), []);
  const onClose = useCallback(() => setRevealing(false), []);
  const canManage = role === "admin" || role === "super_admin";
  const path = `/api/v1/contacts/${encodeURIComponent(id)}/whatsapp-access`;
  const queryKey = ["whatsapp-access", id];
  const status = useQuery({
    queryKey, queryFn: ({ signal }) => api<components["schemas"]["AccessStatus"]>(path, { signal }),
    enabled: canManage && !forbidden, retry: false, gcTime: 0,
  });
  const refresh = async () => { await client.invalidateQueries({ queryKey }); };
  const link = useWhatsAppLinkCopy(id, onForbidden);
  const action = useMutation({
    mutationFn: (target: DestructiveAction) => api<void>(`${path}/${target}`, { method: "DELETE" }),
    gcTime: 0, retry: false,
    onSuccess: async (_, target) => {
      setConfirmation(null); setRevealing(false);
      setNotice(target === "credential" ? "Acceso revocado." : "Sesión cerrada.");
      await refresh();
    },
    onError: error => { setConfirmation(null); if (error instanceof ApiError && error.status === 403) onForbidden(); },
  });
  function confirm(target: DestructiveAction) { action.reset(); setNotice(""); setConfirmation(target); }

  if (!canManage || forbidden || (status.error instanceof ApiError && status.error.status === 403)) return null;
  const credential = status.data?.credential;
  const session = status.data?.session;
  return <section className="panel whatsapp-access" aria-labelledby={headingId}>
    <h2 id={headingId}>Acceso por WhatsApp</h2>
    {status.isPending ? <p role="status">Cargando acceso por WhatsApp…</p> : status.isError ?
      <div role="alert">No se pudo cargar el acceso por WhatsApp. <button type="button" onClick={() => void status.refetch()}>Reintentar</button></div> : <>
        {credential && status.data.credential_status === "valid" ? <>
          <p><span className="badge badge-success">Credencial vigente</span></p>
          <dl><dt>Usuario</dt><dd translate="no">{credential.username}</dd>
            <dt>Vigente hasta</dt><dd><time dateTime={credential.expires_at}>{date(credential.expires_at)}</time></dd></dl>
          <div className="whatsapp-access-actions">
            <button type="button" onClick={() => setRevealing(true)}>Ver contraseña</button>
            <button type="button" disabled={link.copying} onClick={() => void link.copy()}>Copiar enlace</button>
            <button type="button" disabled={action.isPending} onClick={() => confirm("credential")}>Revocar</button>
          </div>
        </> : <>
          <p>Sin credencial</p>
          <p>Genera un usuario y una contraseña para que el contacto inicie sesión en WhatsApp.</p>
          <WhatsAppCredentialForm id={id} suggestion={status.data.suggested_username} onGenerated={refresh} onForbidden={onForbidden} />
        </>}
        {session ? <div className="whatsapp-access-session">
          <p>Sesión activa desde <time dateTime={session.started_at}>{date(session.started_at)}</time></p>
          <p>Teléfono: <MaskedPhone phone={session.masked_phone} role={role ?? "viewer"} /></p>
          <p>Hasta <time dateTime={session.expires_at}>{date(session.expires_at)}</time></p>
          <button type="button" disabled={action.isPending} onClick={() => confirm("session")}>Cerrar sesión</button>
        </div> : <p className="whatsapp-access-session">Sin sesión activa.</p>}
        {revealing && credential && <WhatsAppPasswordDialog id={id} onClose={onClose} onForbidden={onForbidden} />}
      </>}
    {link.copying && <p role="status">Copiando enlace…</p>}
    {link.message && <p role="status">{link.message}</p>}
    {link.failed && <div role="alert">No se pudo copiar el enlace. <button type="button" onClick={() => void link.copy()}>Reintentar</button></div>}
    {notice && <p role="status">{notice}</p>}
    {action.isPending && <p role="status">{action.variables === "credential" ? "Revocando acceso…" : "Cerrando sesión…"}</p>}
    {action.isError && <div role="alert">{action.variables === "credential" ? "No se pudo revocar el acceso." : "No se pudo cerrar la sesión."}
      <button type="button" onClick={() => { if (action.variables) confirm(action.variables); }}>Reintentar</button></div>}
    {confirmation && <ConfirmDialog title={confirmation === "credential" ? "Revocar acceso por WhatsApp" : "Cerrar sesión de WhatsApp"}
      onClose={() => setConfirmation(null)} onConfirm={() => { if (!action.isPending) action.mutate(confirmation); }}>
      <p>{confirmation === "credential" ? "El contacto ya no podrá iniciar sesión con esta credencial." : "El contacto deberá volver a iniciar sesión para conversar con el agente."}</p>
    </ConfirmDialog>}
  </section>;
}
