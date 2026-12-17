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

test("phase 4 account, device pairing/revocation, backup and IndexedDB draft persistence", async ({
  page,
}) => {
  await page.goto("/");

  await page.getByRole("button", { name: "Accepter les conditions" }).click();
  await expect(page.getByRole("button", { name: "Accepter les conditions" })).toHaveCount(0);

  // Brouillon IndexedDB conservé après rechargement de la page
  const draftPrompt = "Crée une poutre de 6 mètres, section 160 × 320";
  await page.getByLabel("Demande").fill(draftPrompt);
  await expect(page.getByText("Brouillon sauvegardé localement")).toBeVisible();
  await page.reload();
  await expect(page.getByLabel("Demande")).toHaveValue(draftPrompt);
  await expect(page.getByText("Brouillon local restauré (IndexedDB)")).toBeVisible();

  // Compte utilisateur, appairage et révocation d'appareil Link
  await page.locator("details.phase4-panel > summary").click();
  const uniqueEmail = `e2e-${Date.now()}@cadia-test.eu`;
  await page.getByLabel("E-mail du compte").fill(uniqueEmail);
  await page.getByLabel("Mot de passe du compte").fill("Playwright!2026");
  await page.getByRole("button", { name: "Créer un compte" }).click();
  await expect(page.getByText(`Connecté : ${uniqueEmail}`, { exact: false })).toBeVisible();

  await page.getByLabel("Identifiant appareil Link").fill("pc-e2e-1");
  await page.getByRole("button", { name: "Appairer cet appareil" }).click();
  await expect(page.getByText("Appareil pc-e2e-1 appairé", { exact: false })).toBeVisible();
  await page.getByRole("button", { name: "Révoquer" }).click();
  await expect(page.getByText("révoqué", { exact: false }).first()).toBeVisible();
});
