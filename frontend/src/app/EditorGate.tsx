import { AccessDenied } from "@/components/AccessDenied";
import type { ReactNode } from "react";
import { useRole } from "@/app/useRole";
export function EditorGate({ children }: { children: ReactNode }) {
  const { role, canEdit } = useRole();
  if (!role) return <p role="status">Cargando sesión…</p>;
  if (!canEdit) return <AccessDenied message="No tienes permiso para esta operación." />;
  return children;
}
