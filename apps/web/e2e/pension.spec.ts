import AxeBuilder from "@axe-core/playwright";
import { createBooksFolder, expect, signIn, test } from "./fixtures";

test("my pension: add one, its value, payments with tax relief, and the allowance", async ({ page }) => {
  await signIn(page);
  await createBooksFolder(page);
  await page.goto("/pension");
  const pots = page.getByRole("region", { name: "Your pensions" });
  await pots.getByLabel("Pension name").fill("My SIPP");
  await pots.getByLabel("Type").selectOption({ label: "SIPP" });
  await pots.getByRole("button", { name: "Save pension" }).click();
  await expect(page.getByRole("status").filter({ hasText: "Saved My SIPP" })).toBeVisible();

  await pots.getByRole("button", { name: "Update value of My SIPP" }).click();
  await pots.getByLabel("Worth (£)").fill("21000");
  await pots.getByRole("button", { name: "Save", exact: true }).click();
  await expect(pots).toContainText("Worth £21000.00 together");

  const paid = page.getByRole("region", { name: "Payments in" });
  await paid.getByLabel("Amount paid (£)").fill("800");
  await paid.getByRole("button", { name: "Add payment" }).click();
  await expect(paid.getByRole("listitem")).toContainText("£200.00 tax relief added");

  const year = page.getByRole("region", { name: /^Tax year 2026 to 2027/ });
  await expect(year).toContainText("£59000.00"); // £60,000 less £1,000
  await expect(year).toContainText("come to £1000.00");
  await year.getByText("Make the allowance fit you").click();
  await year.getByRole("checkbox", { name: /taken money flexibly/ }).check();
  await year.getByRole("button", { name: "Save" }).click();
  await expect(year).toContainText("£9000.00");

  expect((await new AxeBuilder({ page }).analyze()).violations.map((v) => v.id)).toEqual([]);
  await page.setViewportSize({ width: 360, height: 740 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
});
