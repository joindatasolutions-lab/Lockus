import type { components } from "@/lib/api/schema";

type Props = { items: components["schemas"]["AssignmentView"][]; canEdit: boolean; onClose: (id: string) => void };

export function AssignmentHistory({ items, canEdit, onClose }: Props) {
  if (items.length === 0) return <p>Aún no hay asignaciones. Asigna la unidad a un cliente.</p>;
  return <div className="table-scroll"><table>
    <thead><tr><th>Cliente</th><th>Desde</th><th>Hasta</th><th>Acciones</th></tr></thead>
    <tbody>{items.map(item => <tr key={item.id}>
      <td>{item.customer_name ?? "Cliente no disponible"}</td>
      <td>{new Date(item.valid_from).toLocaleString("es-MX")}</td>
      <td>{item.valid_to ? new Date(item.valid_to).toLocaleString("es-MX") : "Vigente"}</td>
      <td>{canEdit && !item.valid_to && <button onClick={() => onClose(item.id)}>Cerrar asignación</button>}</td>
    </tr>)}</tbody>
  </table></div>;
}
