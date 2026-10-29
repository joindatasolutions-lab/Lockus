import { StatusBadge } from "@/components/StatusBadge";
import { AccessDenied } from "@/components/AccessDenied";
import type { LegacyColumnDef } from "@tanstack/react-table/legacy";
import { Link } from "react-router";
import { ListPage } from "@/components/ListPage";
import { useRole } from "@/app/useRole";
import type { components } from "@/lib/api/schema";
type Conversation = components["schemas"]["ConversationView"];
const columns: LegacyColumnDef<Conversation>[] = [{ accessorKey: "contact_id", header: "Contacto" }, { accessorKey: "status", header: "Estado", cell: ({ getValue }) => <StatusBadge value={String(getValue() ?? "")} /> }, { accessorKey: "last_inbound_at", header: "Último mensaje" }, { id: "open", header: "Historial", cell: ({ row }) => <Link to={`/conversaciones/${row.original.id}`}>Abrir</Link> }];
export function ConversationsPage() { const { canEdit, role } = useRole(); if (!role) return <p role="status">Cargando sesión…</p>; if (!canEdit) return <AccessDenied message="No tienes acceso a las conversaciones." />; return <ListPage title="Conversaciones" resource="conversations" columns={columns} action={<Link to="/mensajes">Ver mensajes</Link>} empty="Aún no hay conversaciones." />; }

