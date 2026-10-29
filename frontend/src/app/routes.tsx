import { BrowserRouter, Route, Routes } from "react-router";
import { RequireAuth } from "@/app/guard";
import { AppLayout } from "@/app/AppLayout";
import { PendingPage } from "@/app/PendingPage";
import { Login } from "@/features/auth/Login";
import { ChangePassword } from "@/features/auth/ChangePassword";
const paths = ["/", "/clientes", "/clientes/:id", "/unidades", "/contactos", "/reglas", "/plantillas", "/mensajes", "/conversaciones/:id", "/consumo", "/presupuestos", "/usuarios", "/auditoria", "/integraciones", "/plataforma/costos", "/plataforma/tarifas", "/plataforma/salud", "/plataforma/pruebas", "/plataforma/break-glass"];
export function AppRoutes() { return <BrowserRouter><Routes><Route path="/login" element={<Login />} /><Route element={<RequireAuth />}><Route element={<AppLayout />}><Route path="/cambiar-contrasena" element={<ChangePassword />} />{paths.map((path) => <Route key={path} path={path} element={<PendingPage />} />)}</Route></Route></Routes></BrowserRouter>; }
