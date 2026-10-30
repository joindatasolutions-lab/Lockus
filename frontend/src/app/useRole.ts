import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api/client";
import type { Session } from "@/app/guard";
export function useRole() {
  const query = useQuery({ queryKey: ["session"], queryFn: () => api<Session>("/api/v1/auth/me") });
  const role = query.data?.user.role;
  return { role, session: query, canEdit: role === "admin" || role === "operator", isAdmin: role === "admin" };
}
