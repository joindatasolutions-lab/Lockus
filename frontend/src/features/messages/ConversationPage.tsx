import { AccessDenied } from "@/components/AccessDenied";
import type { LegacyColumnDef } from "@tanstack/react-table/legacy";
import { Link, useParams } from "react-router";
import { ListPage } from "@/components/ListPage";
import { useRole } from "@/app/useRole";
import type { components } from "@/lib/api/schema";
type Message = components["schemas"]["ConversationMessageView"];
const columns: LegacyColumnDef<Message>[] = [{ accessorKey: "at", header: "Fecha" }, { accessorKey: "direction", header: "Dirección" }, { accessorKey: "kind", header: "Tipo" }, { accessorKey: "body", header: "Contenido" }];
export function ConversationPage() { const { id } = useParams(); const { canEdit, role } = useRole(); if (!role) return <p role="status">Cargando sesión…</p>; if (!canEdit) return <AccessDenied message="No tienes acceso a las conversaciones." />; return <ListPage title="Historial de conversación" resource={`conversations/${encodeURIComponent(id ?? "")}/messages`} columns={columns} action={<Link to="/conversaciones">Ver conversaciones</Link>} empty="Aún no hay mensajes en esta conversación." />; }

