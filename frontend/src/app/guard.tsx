import { useQuery } from "@tanstack/react-query";
import { Navigate, Outlet, useLocation } from "react-router";
import { api, ApiError } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";
export type Session = { user: components["schemas"]["UserView"] };
export function RequireAuth() {
  const location = useLocation();
  const query = useQuery({ queryKey: ["session"], queryFn: () => api<Session>("/api/v1/auth/me"), retry: false });
  if (query.isPending) return <p role="status">Cargando sesión…</p>;
  if (query.error instanceof ApiError && query.error.status === 401) return <Navigate replace to={`/login?next=${encodeURIComponent(location.pathname + location.search)}`} />;
  if (query.isError) return <div role="alert">No se pudo cargar la sesión. <button onClick={() => void query.refetch()}>Reintentar</button></div>;
  if (query.data.user.must_change_password && location.pathname !== "/cambiar-contrasena") return <Navigate replace to="/cambiar-contrasena" />;
  if (location.pathname.startsWith("/plataforma/") && query.data.user.role !== "super_admin" && !(location.pathname === "/plataforma/pruebas" && query.data.user.role === "admin" && query.data.user.can_use_test_mode)) return <p role="alert">No tienes acceso a esta sección.</p>;
  return <Outlet />;
}
