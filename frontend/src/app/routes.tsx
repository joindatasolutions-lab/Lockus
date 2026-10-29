import { BrowserRouter, Route, Routes } from "react-router";
import { RequireAuth } from "@/app/guard";
import { EditorGate } from "@/app/EditorGate";
import { AppLayout } from "@/app/AppLayout";
import { PendingPage } from "@/app/PendingPage";
import { Login } from "@/features/auth/Login";
import { ChangePassword } from "@/features/auth/ChangePassword";
import { CustomersPage } from "@/features/customers/CustomersPage";
import { CustomerForm } from "@/features/customers/CustomerForm";
import { UnitsPage } from "@/features/units/UnitsPage";
import { ContactsPage } from "@/features/contacts/ContactsPage";
import { ContactForm } from "@/features/contacts/ContactForm";
import { CustomerDetailPage } from "@/features/customers/CustomerDetailPage";
import { LinkContactForm } from "@/features/customers/LinkContactForm";
import { UnitDetailPage } from "@/features/units/UnitDetailPage";
import { ContactDetailPage } from "@/features/contacts/ContactDetailPage";
import { RulesPage } from "@/features/rules/RulesPage";
import { RecipientsPage } from "@/features/rules/RecipientsPage";
import { RuleForm } from "@/features/rules/RuleForm";
import { TemplatesPage } from "@/features/templates/TemplatesPage";
import { TemplateForm } from "@/features/templates/TemplateForm";
import { MessagesPage } from "@/features/messages/MessagesPage";
import { ConversationsPage } from "@/features/messages/ConversationsPage";
import { ConversationPage } from "@/features/messages/ConversationPage";
const paths = ["/", "/consumo", "/presupuestos", "/usuarios", "/auditoria", "/integraciones", "/plataforma/costos", "/plataforma/tarifas", "/plataforma/salud", "/plataforma/pruebas", "/plataforma/break-glass"];
export function AppRoutes() { return <BrowserRouter><Routes><Route path="/login" element={<Login />} /><Route element={<RequireAuth />}><Route element={<AppLayout />}><Route path="/cambiar-contrasena" element={<ChangePassword />} /><Route path="/clientes" element={<CustomersPage />} /><Route path="/clientes/nuevo" element={<EditorGate><CustomerForm /></EditorGate>} /><Route path="/unidades" element={<UnitsPage />} /><Route path="/contactos" element={<ContactsPage />} /><Route path="/contactos/nuevo" element={<EditorGate><ContactForm /></EditorGate>} /><Route path="/clientes/:id" element={<CustomerDetailPage />} /><Route path="/clientes/:id/vincular" element={<LinkContactForm />} /><Route path="/unidades/:id" element={<UnitDetailPage />} /><Route path="/contactos/:id" element={<ContactDetailPage />} /><Route path="/reglas" element={<RulesPage />} /><Route path="/reglas/nueva" element={<RuleForm />} /><Route path="/reglas/:id" element={<RuleForm />} /><Route path="/reglas/:id/destinatarios" element={<RecipientsPage />} /><Route path="/plantillas" element={<TemplatesPage />} /><Route path="/plantillas/nueva" element={<TemplateForm />} /><Route path="/plantillas/:id" element={<TemplateForm />} /><Route path="/mensajes" element={<MessagesPage />} /><Route path="/conversaciones" element={<ConversationsPage />} /><Route path="/conversaciones/:id" element={<ConversationPage />} />{paths.map((path) => <Route key={path} path={path} element={<PendingPage />} />)}</Route></Route></Routes></BrowserRouter>; }



