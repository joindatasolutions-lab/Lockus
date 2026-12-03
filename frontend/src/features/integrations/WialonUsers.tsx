import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { z } from "zod";
import { CustomerSelector } from "@/features/customers/CustomerSelector";
import { QueryError } from "@/components/QueryError";
import { api } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";

type User = components["schemas"]["WialonUserView"];
type UserPage = components["schemas"]["Page_WialonUserView_"];
type Association = components["schemas"]["WialonUserPatch"];

const rejectionMessages = new Map([
  ["varios_clientes", "Ve unidades de varios clientes"],
  ["sin_unidades_asignadas", "Ninguna de sus unidades está asignada a un cliente"],
  ["sin_unidades", "No ve unidades vigentes del cliente"],
  ["contacto_inactivo", "El contacto está inactivo"],
]);

export function WialonUsers() {
  const client = useQueryClient();
  const [cursor, setCursor] = useState("");
  const [editing, setEditing] = useState<string>();
  const [customer, setCustomer] = useState("");
  const query = useQuery({
    queryKey: ["wialon-users", cursor],
    queryFn: () => api<UserPage>(
      `/api/v1/wialon-users${cursor ? `?cursor=${encodeURIComponent(cursor)}` : ""}`,
    ),
    retry: false,
  });
  const update = useMutation({
    mutationFn: ({ id, association }: { id: string; association: Association }) =>
      api<User>(`/api/v1/wialon-users/${id}`, {
        method: "PATCH",
        body: JSON.stringify(association),
      }),
    onSuccess: async () => {
      setEditing(undefined);
      setCustomer("");
      await client.invalidateQueries({ queryKey: ["wialon-users"] });
    },
  });
  const selectedCustomer = z.uuid().safeParse(customer);
  return (
    <section aria-labelledby="wialon-users-heading">
      <h2 id="wialon-users-heading">Usuarios de Wialon</h2>
      {query.isPending && <p role="status">Cargando usuarios de Wialon…</p>}
      {query.isError && (
        <QueryError error={query.error} message="No se pudieron cargar los usuarios de Wialon."
          onRetry={() => void query.refetch()} />
      )}
      {update.isError && <p role="alert">No se pudo actualizar la asociación. Inténtalo de nuevo.</p>}
      {update.isPending && <p role="status">Guardando asociación…</p>}
      {query.data?.items.length === 0 && <p>Aún no hay usuarios de Wialon en esta página.</p>}
      {query.data && query.data.items.length > 0 && (
        <table>
          <thead><tr><th>Usuario</th><th>Cuenta Wialon</th><th>Cliente</th><th>Acciones</th></tr></thead>
          <tbody>
            {query.data.items.map(user => (
              <tr key={user.id}>
                <th scope="row">{user.name} ({user.external_id})</th>
                <td>{user.account_external_id}</td>
                <td>
                  {user.customer_name ?? user.customer_id ?? "Sin asociación manual"}
                  {!user.customer_id && user.last_rejection_reason && (
                    <div>{rejectionMessages.get(user.last_rejection_reason) ?? "Acceso rechazado"}</div>
                  )}
                </td>
                <td>
                  {editing === user.id ? (
                    <form onSubmit={event => {
                      event.preventDefault();
                      if (selectedCustomer.success) update.mutate({
                        id: user.id, association: { customer_id: selectedCustomer.data },
                      });
                    }}>
                      <CustomerSelector value={customer} onChange={setCustomer} disabled={update.isPending} />
                      <button disabled={!selectedCustomer.success || update.isPending}>Guardar asociación</button>
                      <button type="button" disabled={update.isPending} onClick={() => setEditing(undefined)}>Cancelar</button>
                    </form>
                  ) : (
                    <div className="toolbar">
                      <button disabled={update.isPending} onClick={() => {
                        update.reset();
                        setCustomer("");
                        setEditing(user.id);
                      }}>{user.customer_id ? "Cambiar cliente" : "Asociar cliente"}</button>
                      {user.customer_id && (
                        <button disabled={update.isPending} onClick={() => update.mutate({
                          id: user.id, association: { customer_id: null },
                        })}>Quitar asociación</button>
                      )}
                    </div>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {query.data && (cursor || query.data.next_cursor) && <div className="pager">
        <button disabled={!cursor} onClick={() => setCursor("")}>Primera página de usuarios</button>
        <button disabled={!query.data.next_cursor} onClick={() => setCursor(query.data.next_cursor ?? "")}>Siguiente página de usuarios</button>
      </div>}
    </section>
  );
}
