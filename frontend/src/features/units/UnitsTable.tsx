import { useEffect, useRef } from "react";
import { Link } from "react-router";
import { StatusBadge } from "@/components/StatusBadge";
import type { components } from "@/lib/api/schema";

type Props = { items: components["schemas"]["UnitView"][]; canEdit: boolean; selected: string[]; onSelect: (ids: string[]) => void };

export function UnitsTable({ items, canEdit, selected, onSelect }: Props) {
  const all = useRef<HTMLInputElement>(null);
  const allSelected = items.every(item => selected.includes(item.id));
  useEffect(() => { if (all.current) all.current.indeterminate = !allSelected && selected.length > 0; }, [allSelected, selected]);
  return <div className="table-scroll"><table>
    <thead><tr>
      {canEdit && <th><label className="unit-choice"><input ref={all} type="checkbox" checked={allSelected} onChange={event => onSelect(event.target.checked ? items.map(item => item.id) : [])} />Seleccionar las de esta página</label></th>}
      <th>Nombre</th><th>Alias</th><th>Placa</th><th>Estado</th><th>Cliente actual</th>
    </tr></thead>
    <tbody>{items.map(item => <tr key={item.id}>
      {canEdit && <td><label className="unit-choice"><input type="checkbox" aria-label={`Seleccionar ${item.name}`} checked={selected.includes(item.id)} onChange={event => onSelect(event.target.checked ? [...selected, item.id] : selected.filter(id => id !== item.id))} /></label></td>}
      <td><Link to={`/unidades/${item.id}`}>{item.name}</Link></td><td>{item.alias}</td><td>{item.plate}</td>
      <td><StatusBadge value={item.status} /></td><td>{item.current_customer?.name ?? "Sin asignar"}</td>
    </tr>)}</tbody>
  </table></div>;
}
