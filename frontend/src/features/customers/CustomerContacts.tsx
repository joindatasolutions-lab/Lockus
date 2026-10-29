import { StatusBadge } from "@/components/StatusBadge";
import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useSearchParams } from "react-router";
import type { LegacyColumnDef } from "@tanstack/react-table/legacy";
import { useRole } from "@/app/useRole";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { DataTable } from "@/components/DataTable";
import { MaskedPhone } from "@/components/MaskedPhone";
import { api } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";
type Contact = components["schemas"]["ContactView"];
export function CustomerContacts({ customerId }: { customerId: string }) {
  const { role, canEdit } = useRole(); const [params, setParams] = useSearchParams(); const cursor = params.get("contacts_cursor") ?? ""; const client = useQueryClient();
  const [selected, setSelected] = useState<Contact | null>(null); const [error, setError] = useState(""); const [saving, setSaving] = useState(false);
  const query = useQuery({ queryKey: ["customer-contacts", customerId, cursor], queryFn: () => api<components["schemas"]["Page_ContactView_"]>(`/api/v1/customers/${customerId}/contacts${cursor ? `?cursor=${encodeURIComponent(cursor)}` : ""}`), retry: false });
  async function unlink() { if (!selected || saving) return; setSaving(true); try { setError(""); await api(`/api/v1/customers/${customerId}/contacts/${selected.id}`, { method: "DELETE" }); setSelected(null); await Promise.all([client.invalidateQueries({ queryKey: ["customer-contacts", customerId] }), client.invalidateQueries({ queryKey: ["customer-summary", customerId] })]); } catch { setSelected(null); setError("No se pudo desvincular el contacto. Inténtalo de nuevo."); } finally { setSaving(false); } }
  const columns: LegacyColumnDef<Contact>[] = [{ accessorKey: "full_name", header: "Nombre", cell: ({ row }) => <Link to={`/contactos/${row.original.id}`}>{row.original.full_name}</Link> }, { accessorKey: "phone_e164", header: "Teléfono", cell: ({ row }) => <MaskedPhone phone={row.original.phone_e164} role={role ?? "viewer"} /> }, { accessorKey: "status", header: "Estado", cell: ({ getValue }) => <StatusBadge value={String(getValue() ?? "")} /> }, ...(canEdit ? [{ id: "actions", header: "Acciones", cell: ({ row }: { row: { original: Contact } }) => <button onClick={() => setSelected(row.original)}>Desvincular</button> }] : [])];
  return <section><div className="page-heading"><h2>Contactos vinculados</h2>{canEdit && <Link to={`/clientes/${customerId}/vincular`}>Vincular contacto</Link>}</div>{error && <p role="alert">{error}</p>}{query.isPending ? <p role="status">Cargando contactos vinculados…</p> : query.isError ? <div role="alert">No se pudieron cargar los contactos. <button onClick={() => void query.refetch()}>Reintentar</button></div> : query.data.items.length === 0 ? <p>Aún no hay contactos vinculados. {canEdit && <Link to={`/clientes/${customerId}/vincular`}>Vincula el primero</Link>}</p> : <><DataTable data={query.data.items} columns={columns} /><button disabled={!query.data.next_cursor} onClick={() => { const next = new URLSearchParams(params); next.set("contacts_cursor", query.data.next_cursor ?? ""); setParams(next); }}>Siguiente</button></>}{selected && <ConfirmDialog title="Desvincular contacto" onClose={() => setSelected(null)} onConfirm={() => void unlink()}><p>¿Desvincular a {selected.full_name} de este cliente?</p></ConfirmDialog>}</section>;
}
