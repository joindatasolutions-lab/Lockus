import { StatusBadge } from "@/components/StatusBadge";
import type { LegacyColumnDef } from "@tanstack/react-table/legacy";
import { Link } from "react-router";
import { ListPage } from "@/components/ListPage";
import type { components } from "@/lib/api/schema";
type Unit = components["schemas"]["UnitView"];
const columns: LegacyColumnDef<Unit>[] = [{ accessorKey: "name", header: "Nombre", cell: ({ row }) => <Link to={`/unidades/${row.original.id}`}>{row.original.name}</Link> }, { accessorKey: "alias", header: "Alias" }, { accessorKey: "plate", header: "Placa" }, { accessorKey: "status", header: "Estado", cell: ({ getValue }) => <StatusBadge value={String(getValue() ?? "")} /> }];
export function UnitsPage() { return <ListPage title="Unidades" resource="units" columns={columns} action={<Link to="/integraciones">Ver integraciones</Link>} empty="Aún no hay unidades. Revisa tus integraciones." />; }


