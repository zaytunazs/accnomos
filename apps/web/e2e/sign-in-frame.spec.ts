import { expect, test } from "@playwright/test";

/**
 * Microsoft sign-in renews its token in a hidden frame that ends on /auth/callback.html, whose script hands the answer
 * to the page over a BroadcastChannel named after the request. The suite's stand-in sign-in never does this, so here
 * the real callback page and its MSAL bundle run under the production frame headers (e2e/serve.mjs).
 */
async function answerFromFrame(page: import("@playwright/test").Page, path: string): Promise<string> {
  return page.evaluate(async (src) => {
    const id = crypto.randomUUID();
    const state = btoa(JSON.stringify({ id, meta: { interactionType: "silent" } }));
    const channel = new BroadcastChannel(id);
    const answer = new Promise<string>((done) => {
      channel.onmessage = (e) => done(JSON.stringify(e.data));
      setTimeout(() => done("no answer"), 4000);
    });
    const frame = document.createElement("iframe");
    frame.hidden = true;
    frame.src = `${src}#code=frame-code&state=${encodeURIComponent(state)}`;
    document.body.append(frame);
    try {
      return await answer;
    } finally {
      frame.remove();
      channel.close();
    }
  }, path);
}

test("a silent renewal gets its answer from the callback page in a frame", async ({ page }) => {
  await page.goto("/connect");
  expect(await answerFromFrame(page, "/auth/callback.html")).toContain("frame-code");
});

test("no other page may be framed, and the callback only by our own pages", async ({ request }) => {
  for (const path of ["/", "/connect", "/review", "/auth/hmrc-app.html"]) {
    const headers = (await request.get(path)).headers();
    expect(headers["x-frame-options"], path).toBe("DENY");
    expect(headers["content-security-policy"], path).toContain("frame-ancestors 'none'");
  }
  const headers = (await request.get("/auth/callback.html")).headers();
  expect(headers["x-frame-options"]).toBe("SAMEORIGIN");
  expect(headers["content-security-policy"]).toContain("frame-ancestors 'self'");
});
