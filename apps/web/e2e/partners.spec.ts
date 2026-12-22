import AxeBuilder from "@axe-core/playwright";
import type { Page } from "@playwright/test";
import { expect, settingsTab, signIn, test } from "./fixtures";

/**
 * Accountant partners in test mode (lib/billing-fake.ts plays the runtime): the admin's Accountants pages, the
 * accountant's own page, and a client arriving by an accountant's link. PARTNER_SHOTS=<folder> also saves pictures.
 */
const calls = (page: Page, path: string) =>
  page.evaluate(
    (p) => (JSON.parse(window.localStorage.getItem("accnomos.test.billing.calls") ?? "[]") as { path: string; method: string; body?: unknown }[]).filter((c) => c.path === p && c.method === "POST").map((c) => c.body),
    path,
  );
const seed = (page: Page, state: object) =>
  page.addInitScript((s) => {
    if (!window.localStorage.getItem("accnomos.test.billing")) window.localStorage.setItem("accnomos.test.billing", JSON.stringify(s));
  }, state);
async function shot(page: Page, name: string) {
  if (process.env.PARTNER_SHOTS) await page.screenshot({ path: `${process.env.PARTNER_SHOTS}/${name}.png`, fullPage: true });
}
async function noSeriousA11y(page: Page) {
  const { violations } = await new AxeBuilder({ page }).include("main").analyze();
  expect(violations.filter((v) => v.impact === "serious" || v.impact === "critical").map((v) => `${v.id}: ${v.nodes[0]?.html}`)).toEqual([]);
}

test.describe("admin", () => {
  test.beforeEach(async ({ page }) => {
    await signIn(page);
    await page.addInitScript(() => window.localStorage.setItem("accnomos.test.admin", "1"));
  });

  test("Accountants: clients, paying and owed for each; add one with 25% and 25%", async ({ page }) => {
    await page.goto("/admin/accountants");
    const row = page.locator("[data-accountants-table] tbody tr").first();
    await expect(row).toContainText("SMITH25");
    await expect(row.getByRole("cell").nth(2)).toHaveText("4");
    await expect(row.getByRole("cell").nth(3)).toHaveText("2");
    await expect(row.getByRole("cell").nth(6)).toHaveText("£95.63"); // 25% of £7.50 and of £375
    await noSeriousA11y(page);
    await shot(page, "admin-accountants");

    await page.getByRole("button", { name: "Add accountant" }).click();
    await page.getByLabel("Name", { exact: true }).fill("Jo Okafor");
    await page.getByLabel(/^Email they sign in/).fill("jo@okafor.example");
    await page.getByRole("button", { name: "Review" }).click();
    await expect(page.getByRole("dialog")).toContainText("25% off their first 12 months");
    await page.getByRole("button", { name: "Add", exact: true }).click();
    await expect(page.getByRole("heading", { name: "Jo Okafor", exact: true })).toBeVisible();
    await expect(page).toHaveURL(/\/admin\/accountant\?id=/);
    expect(await calls(page, "/admin/accountants")).toEqual([{ name: "Jo Okafor", firm: null, email: "jo@okafor.example", commission_percent: 25, discount_percent: 25 }]);
  });

  test("one accountant: a free-month code on a chosen plan, and recording a payment", async ({ page }) => {
    await page.goto("/admin/accountant?id=p-1");
    await expect(page.locator('[data-stat="Paying clients"]')).toContainText("2");
    await expect(page.locator("[data-invite-link]").first()).toHaveText(/\/join\?code=SMITH25$/);
    await noSeriousA11y(page);
    await shot(page, "admin-accountant");

    await page.getByLabel("Months free").selectOption("6");
    await page.getByRole("combobox", { name: /^Plan/ }).selectOption("starter");
    await page.getByRole("button", { name: "Create code" }).click();
    await expect(page.getByRole("dialog")).toContainText("6 months free on Starter");
    await page.getByRole("button", { name: "Create", exact: true }).click();
    await expect(page.getByText(/6 months free on Starter/)).toBeVisible();
    expect(await calls(page, "/admin/accountants/p-1/codes")).toEqual([{ kind: "free_months", value: 6, plan_code: "starter", max_redemptions: 10, expires_at: null }]);

    await page.getByLabel("Payment reference (optional)").fill("BACS 77");
    await page.getByRole("button", { name: "Record £95.63 paid" }).click();
    await page.getByRole("button", { name: "Record", exact: true }).click();
    await expect(page.locator("[data-partner-payouts]")).toContainText("BACS 77");
    await expect(page.getByRole("button", { name: "Record £0.00 paid" })).toBeDisabled();
  });
});

test.describe("the accountant's own page", () => {
  test("code, clients and commission; letting a client go", async ({ page }) => {
    await signIn(page);
    await seed(page, { partner: true });
    await page.goto("/accountant/referrals");
    await expect(page.locator('[data-stat="Owed to you"]')).toContainText("£95.63");
    await expect(page.locator("[data-partner-code]")).toHaveCount(2);
    await expect(page.locator("[data-partner-clients] tbody tr")).toHaveCount(4);
    await noSeriousA11y(page);
    await shot(page, "accountant-referrals");
    await page.getByRole("button", { name: "No longer my client: kim@kimcakes.example" }).click();
    await page.getByRole("button", { name: "Remove client" }).click();
    await expect(page.getByRole("status").filter({ hasText: "no longer your client" })).toBeVisible();
    await expect(page.getByText(/^Link ended/)).toBeVisible();
    await page.goto("/");
    await page.getByRole("button", { name: /^Account/ }).first().click();
    await expect(page.getByRole("menuitem", { name: "Accountant portal" })).toBeVisible();
  });

  test("anyone else is told which sign-in they used", async ({ page }) => {
    await signIn(page);
    await page.goto("/accountant/referrals");
    await expect(page.locator("[data-not-a-partner]")).toContainText("sam@sambuilds.example");
  });

  test("on a phone nothing runs off the page", async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await signIn(page);
    await seed(page, { partner: true });
    await page.goto("/accountant/referrals");
    await expect(page.locator("[data-partner-commission]")).toBeVisible();
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
    await shot(page, "accountant-referrals-phone");
  });
});

test.describe("a client", () => {
  test("follows the link, accepts, and sees the discounted prices; then removes the accountant", async ({ page }) => {
    await seed(page, { account: { payments_provider: "stripe", payments_providers: ["stripe", "paypal"] } });
    await page.goto("/join?code=smith25");
    await expect(page.locator("[data-join-invite]")).toContainText("Pat Smith, Smith Books invited you: 25% off your first 12 months");
    await shot(page, "client-join");
    await signIn(page);
    await page.goto("/settings#plan-billing");
    const invite = page.locator("[data-accountant-invite]");
    await expect(invite).toContainText("They will not see your books");
    await shot(page, "client-invite");
    expect(await calls(page, "/billing/redeem")).toEqual([]); // nothing is linked before the yes
    await invite.getByRole("button", { name: "Accept the offer" }).click();
    await expect(page.locator("[data-my-accountant]")).toContainText("25% comes off your first 12 months");
    await expect(invite).toHaveCount(0);
    expect(await calls(page, "/billing/redeem")).toEqual([{ code: "SMITH25" }]);
    await expect(page.getByRole("radio", { name: /Starter/ })).toContainText("£7.50 a month");
    await expect(page.getByText(/£9 with UK VAT/)).toHaveCount(0); // Comprehensive is the one picked
    await expect(page.getByText(/£18 with UK VAT/)).toBeVisible();
    await noSeriousA11y(page);
    await shot(page, "client-plan");

    await page.getByRole("button", { name: "Remove Pat Smith" }).click();
    await page.getByRole("button", { name: "Yes, remove" }).click();
    await expect(page.locator("[data-my-accountant]")).toHaveCount(0);
    await expect(page.getByRole("radio", { name: /Starter/ })).toContainText("£10 a month");
    await page.reload();
    await expect(page.getByRole("radio", { name: /Starter/ })).toBeVisible();
    await expect(invite).toHaveCount(0); // the invite was used: it does not come back
  });

  test("a typed accountant's code asks first, also in the promo field; No thanks leaves everything as it was", async ({ page }) => {
    await signIn(page);
    await seed(page, { account: { payments_provider: "paypal" } });
    await page.goto("/settings");
    const panel = await settingsTab(page, "Plan & billing");
    await panel.getByLabel("Promo code (optional)").fill("SMITH25");
    await panel.getByRole("button", { name: "Subscribe with PayPal" }).click();
    await page.getByRole("button", { name: "No thanks" }).click();
    await expect(page.locator("[data-accountant-invite]")).toHaveCount(0);
    expect(await calls(page, "/billing/checkout")).toEqual([]);
    await panel.getByLabel("Redeem a code").fill("smith-free12-w3xhn7p");
    await panel.getByRole("button", { name: "Redeem" }).click();
    await expect(page.locator("[data-accountant-invite]")).toContainText("12 months free on the Ultimate plan");
    await page.getByRole("button", { name: "Accept the offer" }).click();
    await expect(page.getByText("Free access", { exact: true })).toBeVisible();
  });

  test("a link whose code no longer works says so", async ({ page }) => {
    await page.goto("/join?code=GONE-123");
    await expect(page.locator("[data-join-invite]")).toContainText("no longer works");
    await expect(page.getByRole("link", { name: "Start your free trial" }).first()).toBeVisible();
  });
});
