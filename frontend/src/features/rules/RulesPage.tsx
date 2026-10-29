import type { LegacyColumnDef } from "@tanstack/react-table/legacy";
import { Link } from "react-router";
import { ListPage } from "@/components/ListPage";
import { useRole } from "@/app/useRole";
import type { components } from "@/lib/api/schema";
type Rule = components["schemas"]["RuleView"];
export function RulesPage() {
  const { canEdit } = useRole();
  const columns: LegacyColumnDef<Rule>[] = [{ accessorKey: "name", header: "Nombre", cell: ({ row }) => <Link to={`/reglas/${row.original.id}/destinatarios`}>{row.original.name}</Link> }, { accessorKey: "event_type", header: "Evento" }, { accessorKey: "template_id", header: "Plantilla" }, { id: "active", header: "Estado", cell: ({ row }) => row.original.is_active ? "✓ Activa" : "○ Inactiva" }, ...(canEdit ? [{ id: "edit", header: "Acciones", cell: ({ row }: { row: { original: Rule } }) => <Link to={`/reglas/${row.original.id}`}>Editar</Link> }] : [])];
  return <ListPage title="Reglas" resource="rules" columns={columns} action={canEdit ? <Link className="btn btn-primary" to="/reglas/nueva">Crear regla</Link> : null} empty="Aún no hay reglas." />;
}

