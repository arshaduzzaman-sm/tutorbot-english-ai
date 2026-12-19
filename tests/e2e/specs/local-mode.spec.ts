import { readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";
import { dismissCookies } from "./helpers";

// Local mode (AUTH_MODE=local, the default): no login. Run with the web server in local mode:
//   E2E_AUTH_MODE=local pnpm --filter e2e exec playwright test local-mode
test.skip(process.env.E2E_AUTH_MODE !== "local", "needs the web server in local mode (AUTH_MODE=local)");
test.describe.configure({ mode: "serial" });

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../..");
const password = readFileSync(path.join(root, ".env"), "utf8").match(/^LOCAL_LEARNER_PASSWORD=(.+)$/m)?.[1] ?? "";

test("opens straight into the app: no login, no register, no email", async ({ page }) => {
  expect(password.length).toBeGreaterThan(20);
  const bodies: string[] = [];
  page.on("response", async (r) => {
    if (/text|json|javascript/.test(r.headers()["content-type"] ?? "")) bodies.push(await r.text().catch(() => ""));
  });

  await page.goto("/");
  await dismissCookies(page);
  await expect(page).toHaveURL(/\/(onboarding|dashboard)$/);
  const header = page.getByRole("navigation", { name: "Main" });
  await expect(header.getByRole("button", { name: "Log out" })).toHaveCount(0);
  await expect(header.getByRole("link", { name: "Log in" })).toHaveCount(0);

  if (page.url().endsWith("/onboarding")) {
    await page.getByLabel(/2\. Elementary/).check();
    await page.getByRole("button", { name: "Next", exact: true }).click();
    await page.getByLabel("What PTE score are you aiming for?").fill("65");
    await page.getByRole("button", { name: "Save and go to my dashboard" }).click();
  }
  await expect(page).toHaveURL(/\/dashboard$/);

  for (const p of ["/login", "/register", "/forgot-password"]) {
    await page.goto(p);
    await expect(page).toHaveURL(/\/dashboard$/);
  }

  await page.goto("/practice");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await page.goto("/profile");
  await expect(page.getByTestId("local-account")).toBeVisible();
  await expect(page.getByRole("button", { name: "Delete my account" })).toHaveCount(0);
  expect((await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa"]).analyze()).violations).toEqual([]);

  // The password stays on the server: no page, script or API answer contains it.
  expect(bodies.length).toBeGreaterThan(5);
  expect(bodies.some((b) => b.includes(password))).toBe(false);
});

test("answers only for localhost (blocks DNS rebinding)", async ({ request }) => {
  const other = await request.get("/dashboard", { headers: { host: "attacker.example:3000" }, maxRedirects: 0 });
  expect(other.status()).toBe(403);
  const ip = await request.get("/dashboard", { headers: { host: "127.0.0.1:3000" }, maxRedirects: 0 });
  expect(ip.status()).not.toBe(403);
});

test("start over deletes the data and keeps working without login", async ({ page }) => {
  await page.goto("/profile");
  await dismissCookies(page);
  const form = page.getByTestId("start-over");
  await expect(form.getByRole("button", { name: "Delete my data and start over" })).toBeDisabled();
  await form.getByLabel("Type RESET to confirm").fill("RESET");
  await form.getByRole("button", { name: "Delete my data and start over" }).click();
  await expect(page).toHaveURL(/\/onboarding$/);
  await expect(page.getByRole("navigation", { name: "Main" }).getByRole("link", { name: "Log in" })).toHaveCount(0);
});
