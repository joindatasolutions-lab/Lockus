import { StatusBadge } from "@/components/StatusBadge";
import type { LegacyColumnDef } from "@tanstack/react-table/legacy";
import { Link } from "react-router";
import { ListPage } from "@/components/ListPage";
import { MaskedPhone } from "@/components/MaskedPhone";
import { useRole } from "@/app/useRole";
import { MessageFilters } from "@/features/messages/MessageFilters";
import type { components } from "@/lib/api/schema";
type Message = components["schemas"]["MessageView"];
export function MessagesPage() {
  const { role, canEdit } = useRole();
  const columns: LegacyColumnDef<Message>[] = [{ accessorKey: "created_at", header: "Fecha" }, { accessorKey: "phone_e164", header: "Teléfono", cell: ({ row }) => <MaskedPhone phone={row.original.phone_e164} role={role ?? "viewer"} /> }, { accessorKey: "status", header: "Estado", cell: ({ getValue }) => <StatusBadge value={String(getValue() ?? "")} /> }, { accessorKey: "kind", header: "Tipo" }, ...(canEdit ? [{ accessorKey: "body_rendered", header: "Contenido" }] : [])];
  return <ListPage filters={<MessageFilters />} title="Mensajes" resource="messages" columns={columns} action={canEdit ? <Link className="btn" to="/conversaciones">Ver conversaciones</Link> : null} empty="Aún no hay mensajes. Revisa los filtros." />;
}
