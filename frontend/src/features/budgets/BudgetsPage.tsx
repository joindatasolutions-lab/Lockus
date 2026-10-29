import { ListPage } from "@/components/ListPage";
import type { LegacyColumnDef } from "@tanstack/react-table/legacy";
import type { components } from "@/lib/api/schema";
type Budget = components["schemas"]["BudgetView"];
const columns: LegacyColumnDef<Budget>[] = [{ accessorKey: "metric", header: "Métrica" }, { accessorKey: "period", header: "Periodo" }, { accessorKey: "limit_value", header: "Límite" }, { accessorKey: "action", header: "Acción" }, { accessorKey: "is_active", header: "Activo", cell: ({ row }) => row.original.is_active ? "Sí" : "No" }];
export function BudgetsPage() { return <ListPage title="Presupuestos" resource="budgets" columns={columns} action={null} empty="Aún no hay presupuestos." />; }
