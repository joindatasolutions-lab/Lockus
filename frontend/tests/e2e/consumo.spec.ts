import { expect, test } from "@playwright/test";

test("administrador consulta consumo y descarga CSV", async ({ page }) => {
  const password = process.env.SEED_DEV_PASSWORD;
  if (!password) throw new Error("Defina SEED_DEV_PASSWORD para el E2E.");
  await page.goto("/login");
  await page.getByLabel("Correo").fill("admin@example.com");
  await page.getByLabel("Contraseña").fill(password);
  await page.getByRole("button", { name: "Entrar" }).click();
  await page.getByRole("link", { name: "Clientes", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Clientes" })).toBeVisible();
  await page.getByRole("link", { name: "Consumo", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Consumo y reportes" })).toBeVisible();
  const [download] = await Promise.all([page.waitForEvent("download"), page.getByRole("link", { name: "Descargar CSV" }).click()]);
  const stream = await download.createReadStream();
  let csv = "";
  for await (const chunk of stream) csv += String(chunk);
  expect(csv.split(/\r?\n/)[0]).toBe("date,kind,category,direction,quantity");
});
