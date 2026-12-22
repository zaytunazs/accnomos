import AxeBuilder from "@axe-core/playwright";
import type { Page } from "@playwright/test";
import { expect, signIn, test } from "./fixtures";

/** After a missed payment, or a trial or plan that ended: 30 days read-only with a reminder on every open, then locked. */
const seed = (page: Page, account: Record<string, unknown>) =>
  page.addInitScript((a) => window.localStorage.setItem("accnomos.test.billing", JSON.stringify({ account: a })), account);
const calls = (page: Page, path: string) =>
  page.evaluate(
    (p) => (JSON.parse(window.localStorage.getItem("accnomos.test.billing.calls") ?? "[]") as { path: string; body?: unknown }[]).filter((c) => c.path === p).map((c) => c.body),
    path,
  );
const shot = async (page: Page, name: string) => {
  if (process.env.ACCESS_SHOTS) await page.screenshot({ path: `${process.env.ACCESS_SHOTS}/${name}.png` });
};
async function noSeriousA11y(page: Page, part = "main") {
  const { violations } = await new AxeBuilder({ page }).include(part).analyze();
  expect(violations.filter((v) => v.impact === "serious" || v.impact === "critical").map((v) => `${v.id}: ${v.nodes[0]?.html}`)).toEqual([]);
}
const MISSED = { status: "past_due", subscribed: true, plan_code: "starter", billing_interval: "month", locks_at: "2027-01-21T10:00:00+00:00" };
const CARD = { ...MISSED, payments_provider: "stripe", payments_providers: ["stripe", "paypal"] };

test("a missed payment: reminded each time the app opens, with the day it locks", async ({ page }) => {
  await signIn(page);
  await seed(page, CARD);
  await page.goto("/");
  const reminder = page.getByRole("dialog", { name: "Your last payment did not go through" });
  await expect(reminder).toContainText("read-only until 21 January 2027");
  await expect(reminder).toContainText("locked until you pay");
  await noSeriousA11y(page, '[role="dialog"]');
  await shot(page, "missed-payment-reminder");
  await reminder.getByRole("button", { name: "Not now" }).click();
  await expect(reminder).toHaveCount(0);
  await expect(page.locator("[data-access-banner]")).toContainText("read-only until 21 January 2027, then locked");
  await page.reload();
  await expect(reminder).toBeVisible(); // every time it is opened
  await reminder.getByRole("link", { name: "Pay now" }).click();
  await expect(page).toHaveURL(/\/settings#plan-billing/);
  await expect(reminder).toHaveCount(0);
  await page.locator("[data-pay-now]").getByRole("button", { name: "Pay now" }).click();
  await expect.poll(async () => (await calls(page, "/billing/portal")).length).toBe(1);
});

test("a missed PayPal payment is paid by starting the same plan again", async ({ page }) => {
  await signIn(page);
  await seed(page, { ...MISSED, payments_provider: "paypal", payments_providers: ["paypal"] });
  await page.goto("/settings#plan-billing");
  await page.getByRole("dialog").getByRole("button", { name: "Not now" }).click();
  await page.locator("[data-pay-now]").getByRole("button", { name: "Pay now with PayPal" }).click();
  await expect.poll(() => calls(page, "/billing/checkout")).toEqual([{ plan_code: "starter", interval: "month", provider: "paypal" }]);
});

test("after 30 days the books are locked; paying, exporting and support still open", async ({ page }) => {
  await signIn(page);
  await seed(page, { ...CARD, locked: true });
  for (const path of ["/", "/review", "/sales"]) {
    await page.goto(path);
    await expect(page.locator("[data-account-locked]")).toContainText("Nothing has been deleted");
    await expect(page.getByRole("main").getByRole("heading")).toHaveCount(1);
  }
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await noSeriousA11y(page);
  await shot(page, "account-locked");
  await page.locator("[data-account-locked]").getByRole("link", { name: "Pay now" }).click();
  await expect(page.locator("[data-read-only]")).toContainText("your account is locked");
  await expect(page.locator("[data-pay-now]").getByRole("button", { name: "Pay now" })).toBeEnabled();
  await shot(page, "locked-pay-page");
  await page.goto("/support");
  await expect(page.locator("[data-account-locked]")).toHaveCount(0);
});

test("on a phone the lock fits and the reminder's buttons can be reached", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await signIn(page);
  await seed(page, { ...CARD, status: "trial_ended", subscribed: false });
  await page.goto("/");
  await expect(page.getByRole("dialog", { name: "Your free trial has ended" }).getByRole("link", { name: "Choose a plan" })).toBeInViewport();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
  await shot(page, "trial-ended-phone");
});

test("someone in good standing sees none of it", async ({ page }) => {
  await signIn(page);
  await page.goto("/");
  await expect.poll(() => calls(page, "/account")).toHaveLength(1);
  await expect(page.locator("[data-access-banner], [data-account-locked]")).toHaveCount(0);
});
