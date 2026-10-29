import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, NavLink, Outlet, useNavigate } from "react-router";
import { Logo } from "@/components/brand/Logo";
import { api } from "@/lib/api/client";
import type { Session } from "@/app/guard";
const links = [["/", "Resumen"], ["/clientes", "Clientes"], ["/unidades", "Unidades"], ["/contactos", "Contactos"], ["/reglas", "Reglas"], ["/plantillas", "Plantillas"], ["/mensajes", "Mensajes"], ["/consumo", "Consumo"], ["/presupuestos", "Presupuestos"], ["/usuarios", "Usuarios"], ["/auditoria", "Auditoría"], ["/integraciones", "Integraciones"], ["/plataforma/costos", "Costos"], ["/plataforma/tarifas", "Tarifas"], ["/plataforma/salud", "Salud"], ["/plataforma/pruebas", "Pruebas"], ["/plataforma/break-glass", "Break-glass"]];
export function AppLayout() {
  const [open, setOpen] = useState(true);
  const [theme, setTheme] = useState(localStorage.getItem("theme") ?? "system");
  const query = useQuery({ queryKey: ["session"], queryFn: () => api<Session>("/api/v1/auth/me") });
  const client = useQueryClient(); const navigate = useNavigate();
  const role = query.data?.user.role;
  function changeTheme(value: string) { setTheme(value); if (value === "system") { localStorage.removeItem("theme"); delete document.documentElement.dataset.theme; } else { localStorage.setItem("theme", value); document.documentElement.dataset.theme = value; } }
  async function logout() { try { await api("/api/v1/auth/logout", { method: "POST" }); client.clear(); void navigate("/login"); } catch { window.alert("No se pudo cerrar la sesión. Inténtalo de nuevo."); } }
  return <><a className="skip" href="#contenido">Saltar al contenido</a><header><button aria-expanded={open} aria-controls="navigation" onClick={() => setOpen(!open)}>Menú</button><Link to="/"><Logo /></Link><span className="header-spacer" /><span>{query.data?.user.display_name}</span><label>Tema <select value={theme} onChange={(e) => changeTheme(e.target.value)}><option value="system">Sistema</option><option value="light">Claro</option><option value="dark">Oscuro</option></select></label><button onClick={() => void logout()}>Cerrar sesión</button></header><div className="shell"><nav id="navigation" hidden={!open} aria-label="Navegación principal">{links.filter(([href]) => { if (["/usuarios", "/auditoria", "/integraciones"].includes(href ?? "")) return role === "admin"; return !href?.startsWith("/plataforma/") || role === "super_admin" || (href === "/plataforma/pruebas" && role === "admin" && query.data?.user.can_use_test_mode); }).map(([href, label]) => <NavLink key={href} to={href ?? "/"} end={href === "/"}>{label}</NavLink>)}</nav><main id="contenido" tabIndex={-1}><Outlet /></main></div></>;
}

