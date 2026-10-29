import { StatusBadge } from "@/components/StatusBadge";
import type { LegacyColumnDef } from "@tanstack/react-table/legacy";
import { Link } from "react-router";
import { ListPage } from "@/components/ListPage";
import { useRole } from "@/app/useRole";
import type { components } from "@/lib/api/schema";
type Template = components["schemas"]["TemplateView"];
export function TemplatesPage() {
  const { canEdit } = useRole();
  const columns: LegacyColumnDef<Template>[] = [{ accessorKey: "name", header: "Nombre" }, { accessorKey: "language", header: "Idioma" }, { accessorKey: "category", header: "Categoría" }, { accessorKey: "status", header: "Estado", cell: ({ getValue }) => <StatusBadge value={String(getValue() ?? "")} /> }, ...(canEdit ? [{ id: "edit", header: "Acciones", cell: ({ row }: { row: { original: Template } }) => <Link to={`/plantillas/${row.original.id}`}>Editar</Link> }] : [])];
  return <ListPage title="Plantillas" resource="templates" columns={columns} action={canEdit ? <Link className="btn btn-primary" to="/plantillas/nueva">Crear plantilla</Link> : null} empty="Aún no hay plantillas." />;
}
