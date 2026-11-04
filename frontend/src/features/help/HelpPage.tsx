import { useQuery } from "@tanstack/react-query";
import { useForm } from "react-hook-form";
import { useSearchParams } from "react-router";
import { z } from "zod";
import { Icon } from "@/components/icons";
import { api } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";

const searchSchema = z.string().trim().min(1, "Escribe lo que quieres buscar.").max(300, "Usa hasta 300 caracteres.");

export function HelpPage() {
  const [params, setParams] = useSearchParams();
  const parsedQuery = searchSchema.safeParse(params.get("q") ?? "");
  const term = parsedQuery.success ? parsedQuery.data : "";
  const { register, handleSubmit, setError, formState: { errors } } = useForm<{ q: string }>({ values: { q: term } });
  const query = useQuery({
    queryKey: ["help", term],
    queryFn: ({ signal }) => api<components["schemas"]["HelpSearchResponse"]>(`/api/v1/help?${new URLSearchParams({ q: term })}`, { signal }),
    enabled: Boolean(term),
    retry: false,
  });

  function search(fields: { q: string }) {
    const parsed = searchSchema.safeParse(fields.q);
    if (!parsed.success) {
      setError("q", { message: parsed.error.issues[0]?.message }, { shouldFocus: true });
      return;
    }
    if (term === parsed.data) void query.refetch();
    else setParams({ q: parsed.data });
  }

  return <section className="help-page" aria-labelledby="help-title">
    <h1 id="help-title">Ayuda</h1>
    <p>Busca guías de uso, configuración y preguntas frecuentes.</p>
    <form className="panel help-search" role="search" noValidate onSubmit={handleSubmit(search)}>
      <label htmlFor="help-query">¿Qué necesitas consultar?</label>
      <input id="help-query" type="search" autoComplete="off" aria-invalid={Boolean(errors.q)} aria-describedby={errors.q ? "help-query-error" : "help-query-hint"} {...register("q")} />
      <p id="help-query-hint">Escribe un tema o una pregunta de hasta 300 caracteres.</p>
      {errors.q && <p id="help-query-error" role="alert">{errors.q.message}</p>}
      <button type="submit" disabled={query.isFetching}><Icon name="search" />{query.isFetching ? "Buscando…" : "Buscar"}</button>
    </form>
    {!term ? <div className="empty"><p>Escribe una consulta para encontrar artículos de ayuda.</p></div>
      : query.isFetching ? <p role="status">Buscando artículos…</p>
        : query.isError ? <div role="alert">No se pudo buscar en la ayuda. Intenta de nuevo. <button type="button" onClick={() => void query.refetch()}>Reintentar</button></div>
          : query.data && <div aria-live="polite">
            <h2>Resultados para “{term}”</h2>
            {query.data.items.length ? <ul className="help-results">{query.data.items.map((item, index) => <li key={`${item.titulo}-${index}`}>
              <article><h3>{item.titulo}</h3><p>{item.extracto}</p><p className="help-source"><strong>Fuente:</strong> {item.fuente}</p></article>
            </li>)}</ul> : <div className="empty"><p>No encontramos artículos para esta consulta. Prueba con otras palabras.</p></div>}
          </div>}
  </section>;
}
