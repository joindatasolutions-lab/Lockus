import { StatusBadge } from "@/components/StatusBadge";
import { useQuery } from "@tanstack/react-query";
import type { LegacyColumnDef } from "@tanstack/react-table/legacy";
import { Link } from "react-router";
import { ListPage } from "@/components/ListPage";
import { MaskedPhone } from "@/components/MaskedPhone";
import { api } from "@/lib/api/client";
import type { Session } from "@/app/guard";
import type { components } from "@/lib/api/schema";
type Contact = components["schemas"]["ContactView"];
export function ContactsPage() {
  const session = useQuery({ queryKey: ["session"], queryFn: () => api<Session>("/api/v1/auth/me") });
  const columns: LegacyColumnDef<Contact>[] = [{ accessorKey: "full_name", header: "Nombre", cell: ({ row }) => <Link to={`/contactos/${row.original.id}`}>{row.original.full_name}</Link> }, { accessorKey: "phone_e164", header: "Teléfono", cell: ({ row }) => <MaskedPhone phone={row.original.phone_e164} role={session.data?.user.role ?? "viewer"} /> }, { accessorKey: "status", header: "Estado", cell: ({ getValue }) => <StatusBadge value={String(getValue() ?? "")} /> }, { accessorKey: "current_consent", header: "Consentimiento" }];
  const canEdit = session.data?.user.role === "admin" || session.data?.user.role === "operator";
  return <ListPage title="Contactos" resource="contacts" columns={columns} action={canEdit ? <Link className="btn btn-primary" to="/contactos/nuevo">Crear contacto</Link> : null} empty="Aún no hay contactos." />;
}



