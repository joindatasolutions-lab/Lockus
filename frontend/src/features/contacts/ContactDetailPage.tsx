import { useQuery } from "@tanstack/react-query";
import { useParams } from "react-router";
import { api } from "@/lib/api/client";
import { MaskedPhone } from "@/components/MaskedPhone";
import { useRole } from "@/app/useRole";
import { ConsentPanel } from "@/features/contacts/ConsentPanel";
import { AccessPanel } from "@/features/contacts/AccessPanel";
import { WhatsAppAccessCard } from "@/features/contacts/WhatsAppAccessCard";
import type { components } from "@/lib/api/schema";
export function ContactDetailPage() {
  const { id = "" } = useParams(); const { role, canEdit, isAdmin } = useRole();
  const query = useQuery({ queryKey: ["contact", id], queryFn: () => api<components["schemas"]["ContactView"]>(`/api/v1/contacts/${id}`), retry: false });
  if (query.isPending || !role) return <p role="status">Cargando contacto…</p>; if (query.isError) return <div role="alert">No se pudo cargar el contacto. <button onClick={() => void query.refetch()}>Reintentar</button></div>;
  return <section><h1>{query.data.full_name}</h1><p>Teléfono: <MaskedPhone phone={query.data.phone_e164} role={role} /></p><p>Estado: {query.data.status}</p>{canEdit && <ConsentPanel id={id} />}{isAdmin && <AccessPanel id={id} />}<WhatsAppAccessCard key={id} id={id} /></section>;
}
