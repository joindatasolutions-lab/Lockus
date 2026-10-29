import type { ReactNode } from "react";
import { useRole } from "@/app/useRole";
export function EditorGate({ children }: { children: ReactNode }) {
  const { role, canEdit } = useRole();
  if (!role) return <p role="status">Cargando sesión…</p>;
  if (!canEdit) return <p role="alert">No tienes permiso para esta operación.</p>;
  return children;
}
