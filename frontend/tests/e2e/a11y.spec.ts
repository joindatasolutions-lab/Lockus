import { expect, test } from "@playwright/test";

test("accesibilidad de inicio de sesión, clientes y consumo", async ({ page }) => {
  const packageName = "@axe-core/playwright";
  const { default: AxeBuilder } = await import(packageName);
  await page.goto("/login");
  expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
  const password = process.env.SEED_DEV_PASSWORD;
  if (!password) throw new Error("Defina SEED_DEV_PASSWORD para el E2E.");
  await page.getByLabel("Correo").fill("admin@example.com");
  await page.getByLabel("Contraseña").fill(password);
  await page.getByRole("button", { name: "Entrar" }).click();
  for (const path of ["/clientes", "/consumo"]) {
    await page.goto(path);
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await page.waitForLoadState("networkidle");
    expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
  }
});

test("accesibilidad de las pantallas de acceso denegado y la gráfica de consumo", async ({ page }) => {
  const packageName = "@axe-core/playwright";
  const { default: AxeBuilder } = await import(packageName);
  const password = process.env.SEED_DEV_PASSWORD;
  if (!password) throw new Error("Defina SEED_DEV_PASSWORD para el E2E.");
  await page.goto("/login");
  await page.getByLabel("Correo").fill("viewer@example.com");
  await page.getByLabel("Contraseña").fill(password);
  await page.getByRole("button", { name: "Entrar" }).click();
  for (const path of ["/clientes/nuevo", "/conversaciones", "/plataforma/costos", "/consumo"]) {
    await page.goto(path);
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await page.waitForLoadState("networkidle");
    expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
  }
});
