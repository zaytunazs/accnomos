import type { Page } from "@playwright/test";
import { NOT_YET_WORDS, THIRD_PARTY_NAMES, prelaunchHits } from "../scripts/prelaunch-words.mjs";
import { expect, signIn, test } from "./fixtures";
import { PAGES } from "./pages";

/**
 * No page makes the product look unfinished: no "coming soon", "beta", "launching", "early access", launch date or
 * hackathon. Each page is read whole (title, meta description, all text in the DOM including closed menus, and
 * accessible names held in attributes).
 * The production export is checked file by file in CI (scripts/prelaunch-words.mjs).
 * The same read also finds no vendor or product name of a model, tool, engine, host or hardware (THIRD_PARTY_NAMES in
 * scripts/prelaunch-words.mjs): models are "the hosted model", "the local open-weights model" and so on, on every
 * public page.
 */

async function pageWords(page: Page): Promise<string> {
  return page.evaluate(() => {
    const body = document.body.cloneNode(true) as HTMLElement;
    body.querySelectorAll("script, style, template, noscript").forEach((n) => n.remove());
    const attrs = [...body.querySelectorAll("*")].flatMap((el) =>
      ["aria-label", "title", "alt", "placeholder", "aria-description"].map((a) => el.getAttribute(a) ?? ""),
    );
    const meta = document.querySelector('meta[name="description"]')?.getAttribute("content") ?? "";
    return [document.title, meta, body.textContent ?? "", ...attrs].join("\n");
  });
}

async function sweep(page: Page, route: string) {
  await page.goto(route);
  await expect(page.locator("main").first()).toBeVisible();
  await page.waitForLoadState("networkidle");
  const words = await pageWords(page);
  expect(prelaunchHits(words, NOT_YET_WORDS), `${route}: unfinished-product wording`).toEqual([]);
  expect(prelaunchHits(words, THIRD_PARTY_NAMES), `${route}: vendor or model names`).toEqual([]);
}

/** Every page of the app, plus what only shows after a click: each Settings tab and the account menu. */
const APP_PAGES = PAGES; // includes /help and /ai-models

async function sweepSettingsTabs(page: Page) {
  await page.goto("/settings");
  const tabs = page.getByRole("tablist", { name: "Settings groups" }).getByRole("tab");
  for (const name of await tabs.allTextContents()) {
    await tabs.filter({ hasText: name }).first().click();
    await page.waitForLoadState("networkidle");
    const words = await pageWords(page);
    expect(prelaunchHits(words, NOT_YET_WORDS), `Settings › ${name}`).toEqual([]);
    expect(prelaunchHits(words, THIRD_PARTY_NAMES), `Settings › ${name}: vendor or model names`).toEqual([]);
  }
}

test.describe("no unfinished-product wording", () => {
  // One test reads every page in turn (about 1.5 s each, waiting for the network to settle): the budget grows with the list.
  test.describe.configure({ timeout: Math.max(90_000, PAGES.length * 4_000) });

  test("every page, signed out", async ({ page }) => {
    for (const route of APP_PAGES) await sweep(page, route);
  });

  test("the public menu at phone width, opened", async ({ page }) => {
    await page.setViewportSize({ width: 360, height: 780 });
    await page.goto("/");
    await page.getByRole("button", { name: "Menu" }).click();
    await expect(page.getByRole("navigation", { name: "Site menu" })).toBeVisible();
    const words = await pageWords(page);
    expect(prelaunchHits(words, NOT_YET_WORDS)).toEqual([]);
    expect(prelaunchHits(words, THIRD_PARTY_NAMES)).toEqual([]);
  });

  test("every page, signed in, with each Settings tab and the account menu open", async ({ page }) => {
    await signIn(page);
    for (const route of APP_PAGES) await sweep(page, route);
    await sweepSettingsTabs(page);
    await page.goto("/");
    await page.getByRole("button", { name: /^Account: / }).click();
    const menuWords = await pageWords(page);
    expect(prelaunchHits(menuWords, NOT_YET_WORDS), "account menu").toEqual([]);
    expect(prelaunchHits(menuWords, THIRD_PARTY_NAMES), "account menu: vendor or model names").toEqual([]);
  });

  test("every page in the demo sandbox", async ({ page }) => {
    test.setTimeout(Math.max(240_000, APP_PAGES.length * 5_000));
    await page.goto("/demo");
    await page.getByRole("button", { name: "Start the demo" }).click();
    await expect(page).toHaveURL(/\/review$/, { timeout: 120_000 });
    for (const route of APP_PAGES) await sweep(page, route);
    await sweepSettingsTabs(page);
  });
});
