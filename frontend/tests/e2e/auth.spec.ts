import { expect, test } from "@playwright/test";

test.describe("Auth routing", () => {
  test("unauthenticated /dashboard redirects to /login", async ({ page }) => {
    await page.goto("/dashboard");
    await expect(page).toHaveURL(/\/login(\?|$)/);
    await expect(
      page.getByRole("heading", { name: /^Sign in$/i }),
    ).toBeVisible();
  });

  test("login page has email + password inputs and submit button", async ({ page }) => {
    await page.goto("/login");
    await expect(page.getByLabel(/Email/i)).toBeVisible();
    await expect(page.getByLabel(/Password/i)).toBeVisible();
    await expect(
      page.getByRole("button", { name: /Sign in/i }),
    ).toBeVisible();
  });

  test("register page has the strong-password description visible", async ({ page }) => {
    await page.goto("/register");
    await expect(
      page.getByRole("heading", { name: /Create your account/i }),
    ).toBeVisible();
    await expect(
      page.getByText(/at least 10 characters/i),
    ).toBeVisible();
  });

  test("forgot-password page shows the honest 'not available' alert", async ({ page }) => {
    await page.goto("/forgot-password");
    await expect(
      page.getByText(/Feature not available/i),
    ).toBeVisible();
  });
});