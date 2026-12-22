import AxeBuilder from "@axe-core/playwright";
import { createBooksFolder, expect, settingsTab, signIn, test } from "./fixtures";

// SAMPLE — FICTIONAL DRIVER: a sole trader with an Uber week typed in and an emailed Addison Lee invoice.

const INVOICE = "2026-10-21_addisonlee.com_Driver invoice 4471.eml.txt";

test("a driver's week: turn it on, record a statement, the emailed invoice, miles and a licence date", async ({ page, runtime }) => {
  await signIn(page);
  await createBooksFolder(page);
  await runtime.api("PUT", "/profile", { kind: "sole_trader", name: "Sam Drives" });
  await runtime.putFile(`00 Inbox/${INVOICE}`, "Addison Lee driver invoice 4471, 12 to 18 October 2026");

  await page.goto("/driving");
  await page.getByRole("button", { name: "Turn on driver pages" }).click();
  const nav = page.getByRole("navigation", { name: "Main" });
  await nav.getByRole("button", { name: "Tax" }).click();
  await expect(nav.getByRole("link", { name: "Driving (private hire)" })).toHaveAttribute("aria-current", "page");
  await page.keyboard.press("Escape");

  const statements = page.getByRole("region", { name: "Earnings statements" });
  await expect(statements.getByRole("list", { name: "Statements waiting" })).toContainText("Addison Lee");

  // Typed in: refused until it adds up, with the difference.
  await statements.getByRole("button", { name: "Type in a statement" }).click();
  const form = page.getByRole("form", { name: "Earnings statement" });
  await form.getByLabel("First day").fill("2026-10-12");
  await form.getByLabel("Last day").fill("2026-10-18");
  await form.getByLabel(/^Fares, before commission/).fill("900");
  await form.getByLabel(/^Tips/).fill("25");
  await form.getByLabel(/^Commission/).fill("225");
  await form.getByLabel(/^Paid to your bank/).fill("690");
  await expect(form).toContainText("£10.00 still to account for");
  await form.getByRole("button", { name: "Save to my books" }).click();
  await expect(form.getByRole("alert")).toContainText("does not add up");
  await form.getByLabel(/^Paid to your bank/).fill("700");
  await expect(form).toContainText("It adds up.");
  expect((await new AxeBuilder({ page }).analyze()).violations.map((v) => v.id)).toEqual([]);
  await form.getByRole("button", { name: "Save to my books" }).click();
  await expect(page.getByRole("status").filter({ hasText: "Recorded £925.00 from Uber" })).toBeVisible();

  const year = page.getByRole("region", { name: /^Your year/ });
  await expect(year.getByRole("row", { name: /Uber/ })).toContainText("£225.00 (24.3%)");
  await expect(year).toContainText("£925.00 of £90000.00");

  // The emailed one: read by the AI into the form; the user still saves it.
  await page.route("**/driver/read", (route) =>
    route.fulfill({
      headers: { "Access-Control-Allow-Origin": "*" },
      json: {
        file: INVOICE,
        platform: "addison_lee",
        platform_name: "Addison Lee",
        period_start: "2026-10-12",
        period_end: "2026-10-18",
        paid_on: "2026-10-23",
        reference: "4471",
        amounts: { fares: 60000, tips: 0, bonuses: 0, commission: 0, tolls: 0, vehicle_rent: 20000, other_costs: 0, pension: 0, cash: 0, paid: 40000 },
        difference_pence: 0,
        problems: [],
        confidence: 0.9,
      },
    }),
  );
  await statements.getByRole("button", { name: "Read it" }).click();
  await expect(form).toContainText("Check every figure");
  await expect(form.getByLabel(/^Vehicle rent/)).toHaveValue("200.00");
  await form.getByRole("button", { name: "Save to my books" }).click();
  await expect(page.getByRole("status").filter({ hasText: "Recorded £600.00 from Addison Lee" })).toBeVisible();
  await expect(statements.getByRole("list", { name: "Statements waiting" })).toHaveCount(0);
  expect((await runtime.files()).some((f) => f.includes(`driver-statements/${INVOICE}`))).toBeTruthy();

  // The same week again is refused; undo makes room for it.
  await statements.getByRole("button", { name: /^Undo Uber/ }).click();
  await expect(page.getByRole("status").filter({ hasText: "Undid the Uber statement" })).toBeVisible();
  await expect(year.getByRole("row", { name: /Uber/ })).toHaveCount(0);

  await runtime.api("POST", "/vehicles", { name: "Prius", registration: "AB12 CDE", kind: "car", owned_by: "personal", active: true });
  await page.reload();
  const miles = page.getByRole("region", { name: "Today's miles" });
  await miles.getByLabel("Miles", { exact: true }).fill("84");
  await miles.getByRole("button", { name: "Log miles" }).click();
  await expect(page.getByRole("status").filter({ hasText: "Logged 84 miles" })).toBeVisible();
  await expect(year).toContainText("£46.20 mileage allowance"); // 84 x 55p

  const dates = page.getByRole("region", { name: "Licences and dates" });
  await dates.getByLabel("Document").selectOption({ label: "MOT" });
  await dates.getByLabel("Runs out on").fill("2026-11-10");
  await dates.getByRole("button", { name: "Add date" }).click();
  await expect(dates.getByRole("listitem")).toContainText("14 days left");

  await page.setViewportSize({ width: 360, height: 740 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  expect((await new AxeBuilder({ page }).analyze()).violations.map((v) => v.id)).toEqual([]);

  await page.setViewportSize({ width: 1280, height: 900 });
  await page.goto("/settings");
  const panel = await settingsTab(page, "Business");
  await expect(panel.getByRole("checkbox", { name: "I drive private hire" })).toBeChecked();
});

test("an uploaded statement the AI cannot read stays on the page and can be typed in", async ({ page, runtime }) => {
  await signIn(page);
  await createBooksFolder(page);
  await runtime.api("PUT", "/profile", { kind: "sole_trader", name: "Sam Drives" });
  await runtime.api("PUT", "/driver/settings", { driver_mode: true });
  await page.route("**/driver/read", (route) =>
    route.fulfill({ status: 502, headers: { "Access-Control-Allow-Origin": "*" }, json: { detail: "Your AI could not read it: no answer" } }),
  );
  await page.goto("/driving");
  await page.getByLabel("Upload a statement (PDF or photo)").setInputFiles({ name: "week 42.png", mimeType: "image/png", buffer: await runtime.goldPng() });
  await expect(page.getByRole("status").filter({ hasText: "You can type the figures in instead" })).toBeVisible();
  await expect(page.getByRole("list", { name: "Statements waiting" })).toContainText("Driver statement week 42.png");
  await page.getByRole("button", { name: "Not my earnings" }).click();
  await expect(page.getByRole("list", { name: "Statements waiting" })).toHaveCount(0);
});
