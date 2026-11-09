import { useEffect, useRef, useState } from "react";
import { api, ApiError } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";

export function useWhatsAppLinkCopy(id: string, onForbidden: () => void) {
  const controller = useRef<AbortController | null>(null);
  const [copying, setCopying] = useState(false);
  const [message, setMessage] = useState("");
  const [failed, setFailed] = useState(false);
  useEffect(() => () => controller.current?.abort(), [id]);

  async function copy() {
    if (copying) return;
    const request = new AbortController();
    controller.current = request;
    setCopying(true); setMessage(""); setFailed(false);
    try {
      // El secreto solo vive en esta llamada; no entra en la caché ni en el estado.
      const credential = await api<components["schemas"]["PasswordView"]>(`/api/v1/contacts/${encodeURIComponent(id)}/whatsapp-access/password`, {
        signal: request.signal, cache: "no-store",
      });
      if (request.signal.aborted) return;
      if (!credential.whatsapp_url) { setMessage("Falta configurar el número público de WhatsApp para obtener el enlace."); return; }
      await navigator.clipboard.writeText(credential.whatsapp_url);
      if (!request.signal.aborted) setMessage("Enlace copiado.");
    } catch (error) {
      if (request.signal.aborted) return;
      if (error instanceof ApiError && error.status === 403) { onForbidden(); return; }
      setFailed(true);
    } finally {
      if (!request.signal.aborted) setCopying(false);
    }
  }

  return { copy, copying, message, failed };
}
