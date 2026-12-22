import AxeBuilder from "@axe-core/playwright";
import { prelaunchHits } from "../scripts/prelaunch-words.mjs";
import { createBooksFolder, expect, signIn, test } from "./fixtures";

/** /join (the page our social posts link to) and the privacy page's section on the closed waiting list. */
test.describe("starting from a social post, at 360 px", () => {
  test.use({ viewport: { width: 360, height: 740 } });

  test("/join offers the free trial and the demo, and asks for nothing", async ({ page }) => {
    await page.goto("/join");
    await expect(page).toHaveTitle("Start your free trial · Accnomos");
    const main = page.getByRole("main");
    await expect(main.getByRole("heading", { level: 1 })).toHaveText("Accnomos: bookkeeping you only have to check");
    await expect(main.getByRole("link", { name: "Start your free trial" })).toHaveAttribute("href", /^\/connect\?next=/);
    await expect(main.getByRole("link", { name: "Try the demo" })).toHaveAttribute("href", "/demo");
    await expect(main).toContainText("free for 3 months and needs no card");
    await expect(main.getByRole("textbox")).toHaveCount(0);
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(360);
    const { violations } = await new AxeBuilder({ page }).include("main").analyze();
    expect(violations.filter((v) => v.impact === "serious" || v.impact === "critical").map((v) => v.id)).toEqual([]);
  });

  test("the home page has no waiting-list form", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByRole("main").getByRole("link", { name: "Start your free trial" }).first()).toBeVisible();
    await expect(page.getByRole("main").getByRole("textbox")).toHaveCount(0);
  });

  test("the privacy policy tells people on the closed list what is held", async ({ page }) => {
    await page.goto("/privacy#sign-up");
    const section = page.locator("#sign-up");
    await expect(section.getByRole("heading", { name: "The waiting list" })).toBeVisible();
    await expect(section).toContainText("closed and nobody can be added to it");
    await expect(section).toContainText("by the end of November 2027");
    expect(prelaunchHits(await page.locator("main").innerText())).toEqual([]);
  });
});

test.describe("accountants on the landing page", () => {
  test("both ways to have the books reviewed, linked to Settings › Your accountant", async ({ page }) => {
    await page.goto("/");
    const section = page.locator("#accountants");
    const ways = section.getByRole("list", { name: "Two ways to have your books reviewed" });
    await expect(ways.getByRole("heading", { level: 3 })).toHaveText([
      "Invite your own accountant",
      "Or opt in to a review by Accnomos accountants",
    ]);
    await expect(ways).toContainText("They never submit anything to HMRC for you and never move money.");
    const settings = section.getByRole("link", { name: "Settings › Your accountant" });
    await expect(settings).toHaveAttribute("href", "/settings#settings-accountant");
    const href = (await settings.getAttribute("href"))!;
    await expect(section.getByRole("link", { name: "Accountant portal" })).toHaveAttribute("href", "/accountant");
    for (const q of ["Does my accountant need an account?", "Can an accountant review my books for me?"]) {
      await expect(page.locator("#faq summary", { hasText: q })).toHaveCount(1);
    }

    // The link opens the Your accountant tab for a signed-in owner.
    await signIn(page);
    await createBooksFolder(page);
    await page.goto(href);
    await expect(page.getByRole("heading", { level: 2, name: "Your accountant", exact: true })).toBeVisible();
    await expect(page.getByRole("form", { name: "Invite your accountant" })).toBeVisible();
  });
});
