import { expect, test } from "@playwright/test";

test.describe("Landing page", () => {
  test("shows the hero headline", async ({ page }) => {
    await page.goto("/");
    await expect(
      page.getByRole("heading", {
        name: /Hourly electricity demand forecasting/i,
      }),
    ).toBeVisible();
  });

  test("renders the Regions section", async ({ page }) => {
    await page.goto("/");
    await expect(
      page.getByRole("heading", { name: /^Regions$/i }),
    ).toBeVisible();
  });

  test("has the honesty footer about weather climatology", async ({ page }) => {
    await page.goto("/");
    await expect(
      page.getByText(/climatology/i).first(),
    ).toBeVisible();
  });
});