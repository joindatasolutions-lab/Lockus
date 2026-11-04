import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, NavLink, Outlet, useNavigate } from "react-router";
import { Icon } from "@/components/icons";
import { Logo } from "@/components/brand/Logo";
import { GrantBanner } from "@/features/break-glass/GrantBanner";
import { api } from "@/lib/api/client";
import type { Session } from "@/app/guard";
const groups = [
  { name: "Operación", links: [["/", "Resumen", "home"], ["/clientes", "Clientes", "users"], ["/unidades", "Unidades", "truck"], ["/contactos", "Contactos", "contact"], ["/reglas", "Reglas", "bell"], ["/plantillas", "Plantillas", "template"], ["/mensajes", "Mensajes", "chat"]] },
  { name: "Ayuda", links: [["/ayuda", "Ayuda", "help"]] },
  { name: "Consumo", links: [["/consumo", "Consumo", "chart"], ["/presupuestos", "Presupuestos", "wallet"]] },
  { name: "Administración", links: [["/usuarios", "Usuarios", "shield"], ["/auditoria", "Auditoría", "list"], ["/integraciones", "Integraciones", "plug"]] },
  { name: "Superadministración", links: [["/plataforma/organizaciones", "Organizaciones", "users"], ["/plataforma/costos", "Costos de plataforma", "coin"], ["/plataforma/tarifas", "Tarifas", "chart"], ["/plataforma/salud", "Salud", "pulse"], ["/plataforma/pruebas", "Consola de pruebas", "flask"], ["/plataforma/break-glass", "Break-glass", "key"]] },
];
const themes = [["system", "Sistema", "monitor"], ["light", "Claro", "sun"], ["dark", "Oscuro", "moon"]];
const isWide = () => window.matchMedia("(min-width: 961px)").matches;
export function AppLayout() {
  const [open, setOpen] = useState(isWide);
  const [theme, setTheme] = useState(localStorage.getItem("theme") ?? "system");
  const query = useQuery({ queryKey: ["session"], queryFn: () => api<Session>("/api/v1/auth/me") });
  const client = useQueryClient(); const navigate = useNavigate(); const role = query.data?.user.role;
  function changeTheme(value: string) { setTheme(value); if (value === "system") { localStorage.removeItem("theme"); delete document.documentElement.dataset.theme; } else { localStorage.setItem("theme", value); document.documentElement.dataset.theme = value; } }
  async function logout() { try { await api("/api/v1/auth/logout", { method: "POST" }); client.clear(); void navigate("/login"); } catch { window.alert("No se pudo cerrar la sesión. Inténtalo de nuevo."); } }
  const name = query.data?.user.display_name ?? "";
  const visible = groups.filter(group => group.name === "Superadministración" ? role === "super_admin" : group.name === "Administración" ? role === "admin" || role === "super_admin" : true);
  return <div className="app" data-nav={open ? "open" : "closed"}><a className="skip" href="#contenido">Saltar al contenido</a>
    <header className="topbar"><button type="button" className="icon-btn" aria-expanded={open} aria-controls="navigation" aria-label="Menú" onClick={() => setOpen(!open)}><Icon name="menu" /></button><Link className="brand" to="/"><Logo /></Link><span className="header-spacer" />
      <div className="segmented" role="group" aria-label="Tema">{themes.map(([value, label, icon]) => <button key={value} type="button" aria-pressed={theme === value} aria-label={label} title={label} onClick={() => changeTheme(value ?? "system")}><Icon name={icon ?? "sun"} /></button>)}</div>
      <div className="user-chip"><span className="avatar" aria-hidden="true">{name.slice(0, 1).toUpperCase()}</span><span>{name}</span></div>
      <button type="button" onClick={() => void logout()}><Icon name="logout" />Cerrar sesión</button></header>
    <GrantBanner enabled={role === "admin" || role === "super_admin"} />
    <div className="shell"><aside className="sidebar" id="navigation" hidden={!open}>
      <nav aria-label="Navegación principal">{visible.map(group => <div className="nav-group" key={group.name}><h2>{group.name}</h2>{group.links.map(([href, label, icon]) => <NavLink key={href} to={href ?? "/"} end={href === "/"} onClick={() => { if (!isWide()) setOpen(false); }}><Icon name={icon ?? "home"} className="nav-icon" />{label}</NavLink>)}</div>)}</nav></aside>
    <main id="contenido" tabIndex={-1}><Outlet /></main></div></div>;
}
