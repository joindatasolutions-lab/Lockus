import { createRoot } from "react-dom/client";
import { Providers } from "@/app/providers";
import { AppRoutes } from "@/app/routes";
import "@fontsource-variable/manrope";
import "@/styles/app.css";
const theme = localStorage.getItem("theme");
if (theme === "light" || theme === "dark") document.documentElement.dataset.theme = theme;
const root = document.getElementById("root");
if (root) createRoot(root).render(<Providers><AppRoutes /></Providers>);
