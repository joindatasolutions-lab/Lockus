import { QueryError } from "@/components/QueryError";
import { useSearchParams } from "react-router";
import { useQuery } from "@tanstack/react-query";
import type { LegacyColumnDef } from "@tanstack/react-table/legacy";
import type { ReactNode } from "react";
import { api } from "@/lib/api/client";
import { DataTable } from "@/components/DataTable";
import { Icon } from "@/components/icons";

export function ListPage<T extends object>({ title, resource, columns, action, empty, filters }: { filters?: ReactNode; title: string; resource: string; columns: LegacyColumnDef<T>[]; action: ReactNode; empty: string }) {
  const [params, setParams] = useSearchParams();
  const query = useQuery({ queryKey: [resource, params.toString()], queryFn: () => api<{ items: T[]; next_cursor: string | null }>(`/api/v1/${resource}?${params.toString()}`), retry: false });
  function search(value: string) { const next = new URLSearchParams(params); if (value) next.set("q", value); else next.delete("q"); next.delete("cursor"); setParams(next); }
  function nextPage() { const next = new URLSearchParams(params); if (query.data?.next_cursor) next.set("cursor", query.data.next_cursor); setParams(next); }
  return <section><div className="page-heading"><h1>{title}</h1>{action}</div>{filters}<div className="toolbar"><div className="search"><Icon name="search" /><label className="sr-only" htmlFor={`${resource}-search`}>Buscar</label><input id={`${resource}-search`} type="search" name="q" autoComplete="off" spellCheck={false} placeholder="Buscar…" value={params.get("q") ?? ""} onChange={event => search(event.target.value)} /></div></div>{query.isPending ? <p role="status">Cargando…</p> : query.isError ? <QueryError error={query.error} message={`No se pudo cargar ${title.toLowerCase()}.`} onRetry={() => void query.refetch()} /> : query.data.items.length === 0 ? <div className="empty"><p>{empty}</p>{action}</div> : <><DataTable data={query.data.items} columns={columns} /><div className="pager"><button type="button" disabled={!query.data.next_cursor} onClick={nextPage}>Siguiente</button></div></>}</section>;
}
