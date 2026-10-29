import { StatusBadge } from "@/components/StatusBadge";
import type { LegacyColumnDef } from "@tanstack/react-table/legacy";
import { Link, useParams } from "react-router";
import { ListPage } from "@/components/ListPage";
import { MaskedPhone } from "@/components/MaskedPhone";
import { useRole } from "@/app/useRole";
import type { components } from "@/lib/api/schema";
type Contact = components["schemas"]["ContactView"];
export function RecipientsPage() {
  const { id = "" } = useParams(); const { role } = useRole();
  const columns: LegacyColumnDef<Contact>[] = [{ accessorKey: "full_name", header: "Nombre", cell: ({ row }) => <Link to={`/contactos/${row.original.id}`}>{row.original.full_name}</Link> }, { accessorKey: "phone_e164", header: "Teléfono", cell: ({ row }) => <MaskedPhone phone={row.original.phone_e164} role={role ?? "viewer"} /> }, { accessorKey: "status", header: "Estado", cell: ({ getValue }) => <StatusBadge value={String(getValue() ?? "")} /> }];
  return <ListPage title="Destinatarios" resource={`rules/${encodeURIComponent(id)}/recipients`} columns={columns} action={<Link to="/reglas">Ver reglas</Link>} empty="Aún no hay destinatarios para esta regla." />;
}
