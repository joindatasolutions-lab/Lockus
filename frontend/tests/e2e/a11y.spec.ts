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
    expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
  }
});
