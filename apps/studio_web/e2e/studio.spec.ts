import { expect, test } from "@playwright/test";

test("creates, modifies and approves a beam in simulation", async ({ page }) => {
  await page.goto("/");

  await expect(page.getByText("SIMULATION")).toBeVisible();
  await page.getByRole("button", { name: "Proposer un plan" }).click();

  await expect(page.getByText("validated").first()).toBeVisible({ timeout: 20_000 });
  await expect(page.getByText("Vous :", { exact: false })).toBeVisible();
  await expect(page.getByText("CadIA :", { exact: false })).toBeVisible();

  await page.getByLabel("Largeur mm").fill("180");
  await page.getByRole("button", { name: "Créer le plan local" }).click();
  await expect(page.getByText("validated").last()).toBeVisible();

  await page.getByLabel("Hauteur mm").fill("360");
  await page.getByRole("button", { name: "Revalider la modification" }).click();
  await expect(page.getByText("validated").last()).toBeVisible();

  await page.getByRole("button", { name: "Approuver en simulation" }).click();
  await expect(page.getByText("approved").last()).toBeVisible();
  await page.getByRole("button", { name: "Exécuter en simulation" }).click();
  await expect(page.getByText("executed").last()).toBeVisible();
  await expect(page.locator("canvas")).toBeVisible();
});
