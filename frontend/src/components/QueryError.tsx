import { ApiError } from "@/lib/api/client";

export function QueryError({ error, message, onRetry }: { error: unknown; message: string; onRetry: () => void }) {
  if (error instanceof ApiError && error.status === 403) {
    return <div role="alert">No tienes acceso a estos datos. Si eres super_admin, solicita un acceso temporal en Break-glass. <button onClick={onRetry}>Reintentar</button></div>;
  }
  return <div role="alert">{message} <button onClick={onRetry}>Reintentar</button></div>;
}
