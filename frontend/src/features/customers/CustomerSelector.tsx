import { useId, useState } from "react";
import type { Ref } from "react";
import { keepPreviousData, useInfiniteQuery } from "@tanstack/react-query";
import { api } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";

type Props = { value: string; onChange: (id: string) => void; error?: string; disabled?: boolean; inputRef?: Ref<HTMLSelectElement> };

export function CustomerSelector({ value, onChange, error, disabled, inputRef }: Props) {
  const id = useId();
  const [search, setSearch] = useState("");
  const [chosen, setChosen] = useState<{ id: string; name: string }>();
  const query = useInfiniteQuery({
    queryKey: ["customer-selector", search], initialPageParam: "",
    queryFn: ({ pageParam }) => api<components["schemas"]["Page_CustomerView_"]>(
      `/api/v1/customers?${new URLSearchParams({ search, ...(pageParam ? { cursor: pageParam } : {}) })}`),
    getNextPageParam: page => page.next_cursor ?? undefined, retry: false,
    placeholderData: keepPreviousData,
  });
  const customers = [...new Map(query.data?.pages.flatMap(page => page.items).map(item => [item.id, item])).values()];
  return <div className="customer-selector">
    <label htmlFor={`${id}-search`}>Buscar cliente</label>
    <input id={`${id}-search`} type="search" value={search} maxLength={500} disabled={disabled}
      onChange={event => setSearch(event.target.value)} autoComplete="off" />
    <label htmlFor={id}>Cliente</label>
    <select ref={inputRef} id={id} size={5} value={value} disabled={disabled} aria-invalid={!!error}
      aria-describedby={error ? `${id}-error` : undefined}
      onChange={event => { const customer = customers.find(item => item.id === event.target.value); setChosen(customer); onChange(event.target.value); }}>
      <option value="">Selecciona un cliente</option>
      {chosen && chosen.id === value && !customers.some(item => item.id === value) && <option value={value}>{chosen.name}</option>}
      {customers.map(customer => <option key={customer.id} value={customer.id}>{customer.name}</option>)}
    </select>
    {query.isPending ? <p role="status">Cargando clientes…</p> : query.isError ?
      <p role="alert">No se pudieron cargar los clientes. <button type="button" onClick={() => void query.refetch()}>Reintentar</button></p> :
      customers.length === 0 ? <p>No hay clientes que coincidan con la búsqueda.</p> : null}
    {query.hasNextPage && <button type="button" disabled={query.isFetchingNextPage || disabled} onClick={() => void query.fetchNextPage()}>Más clientes</button>}
    {query.isFetchingNextPage && <p role="status">Cargando más clientes…</p>}
    {error && <p id={`${id}-error`} role="alert">{error}</p>}
  </div>;
}
