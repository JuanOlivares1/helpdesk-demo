import { expect, type APIRequestContext, type Page } from "@playwright/test";

export const PASSWORD = "DemoPass123";
export const API_URL = process.env.E2E_API_URL ?? "http://127.0.0.1:5001/api";

export async function signIn(page: Page, email: string): Promise<void> {
  await page.goto("/login");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Sign in", exact: true }).click();

  await expect(page).toHaveURL(/\/$/);
  await expect(page.getByRole("heading", { name: "Tickets" })).toBeVisible();
}

export async function apiToken(
  request: APIRequestContext,
  email: string,
): Promise<string> {
  const response = await request.post(`${API_URL}/auth/login`, {
    data: { email, password: PASSWORD },
  });
  expect(response.ok()).toBeTruthy();

  const data = (await response.json()) as { access_token: string };
  return data.access_token;
}
