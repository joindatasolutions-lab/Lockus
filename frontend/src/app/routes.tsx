import { BrowserRouter, Route, Routes } from "react-router";
import { RequireAuth } from "@/app/guard";
import { EditorGate } from "@/app/EditorGate";
import { AppLayout } from "@/app/AppLayout";
import { OrganizationsPage } from "@/features/platform/OrganizationsPage";
import { IntegrationsPage } from "@/features/integrations/IntegrationsPage";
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
import { DashboardPage } from "@/features/dashboard/DashboardPage";
import { UsagePage } from "@/features/usage/UsagePage";
import { BudgetsPage } from "@/features/budgets/BudgetsPage";
import { UsersPage } from "@/features/users/UsersPage";
import { CostsPage } from "@/features/platform/CostsPage";
import { RatesPage } from "@/features/platform/RatesPage";
import { BreakGlassPage } from "@/features/break-glass/BreakGlassPage";
import { AuditPage } from "@/features/audit/AuditPage";
import { HealthPage } from "@/features/platform/HealthPage";
import { TestConsolePage } from "@/features/test-console/TestConsolePage";
import { HelpPage } from "@/features/help/HelpPage";

export function AppRoutes() { return <BrowserRouter><Routes><Route path="/login" element={<Login />} /><Route element={<RequireAuth />}><Route element={<AppLayout />}><Route path="/cambiar-contrasena" element={<ChangePassword />} /><Route path="/clientes" element={<CustomersPage />} /><Route path="/clientes/nuevo" element={<EditorGate><CustomerForm /></EditorGate>} /><Route path="/unidades" element={<UnitsPage />} /><Route path="/contactos" element={<ContactsPage />} /><Route path="/contactos/nuevo" element={<EditorGate><ContactForm /></EditorGate>} /><Route path="/clientes/:id" element={<CustomerDetailPage />} /><Route path="/clientes/:id/vincular" element={<LinkContactForm />} /><Route path="/unidades/:id" element={<UnitDetailPage />} /><Route path="/contactos/:id" element={<ContactDetailPage />} /><Route path="/reglas" element={<RulesPage />} /><Route path="/reglas/nueva" element={<RuleForm />} /><Route path="/reglas/:id" element={<RuleForm />} /><Route path="/reglas/:id/destinatarios" element={<RecipientsPage />} /><Route path="/plantillas" element={<TemplatesPage />} /><Route path="/plantillas/nueva" element={<TemplateForm />} /><Route path="/plantillas/:id" element={<TemplateForm />} /><Route path="/mensajes" element={<MessagesPage />} /><Route path="/conversaciones" element={<ConversationsPage />} /><Route path="/conversaciones/:id" element={<ConversationPage />} /><Route path="/" element={<DashboardPage />} /><Route path="/ayuda" element={<HelpPage />} /><Route path="/consumo" element={<UsagePage />} /><Route path="/presupuestos" element={<BudgetsPage />} /><Route path="/usuarios" element={<UsersPage />} /><Route path="/plataforma/costos" element={<CostsPage />} /><Route path="/plataforma/tarifas" element={<RatesPage />} /><Route path="/plataforma/break-glass" element={<BreakGlassPage />} /><Route path="/auditoria" element={<AuditPage />} /><Route path="/plataforma/salud" element={<HealthPage />} /><Route path="/plataforma/pruebas" element={<TestConsolePage />} /><Route path="/integraciones" element={<IntegrationsPage />} /><Route path="/plataforma/organizaciones" element={<OrganizationsPage />} /></Route></Route></Routes></BrowserRouter>; }



