import assert from "node:assert/strict";
import { test } from "node:test";
import { cleanCode, discounted, inviteLink, personLabel, pounds, readPartner } from "../../src/lib/partners.ts";

test("a discounted price is the runtime's (partners.discounted: the discount rounded half up)", () => {
  assert.deepEqual([[1000, 25], [999, 25], [2500, 33], [833, 25]].map(([p, off]) => discounted(p, off)), [750, 749, 1675, 625]);
});

test("money in the commission tables always has pence, and a minus for a refund", () => {
  assert.equal(pounds(188), "£1.88");
  assert.equal(pounds(-9400), "−£94.00");
  assert.equal(pounds(123456), "£1,234.56");
});

test("codes are read as people type them, and anything else is no code", () => {
  assert.equal(cleanCode(" smith-7kq4m "), "SMITH-7KQ4M");
  for (const bad of ["", null, undefined, "ab", "a b c", "<script>", "x".repeat(41)]) assert.equal(cleanCode(bad), null);
  assert.equal(inviteLink("https://accnomos.com", "SMITH25"), "https://accnomos.com/join?code=SMITH25");
  assert.equal(personLabel({ name: "Pat", firm: null }), "Pat");
});

test("someone who is not a partner is told which sign-in was used", () => {
  assert.deepEqual(readPartner({ partner: null, signed_in_as: "a@b.example" }), { partner: null, signed_in_as: "a@b.example" });
});
