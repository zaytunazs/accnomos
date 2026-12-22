/** Who takes payment for plans (src/lib/payments.ts). */
import assert from "node:assert/strict";
import { test } from "node:test";
import { payChoices, providerNames, readProviders } from "../../src/lib/payments.ts";

test("the setting is read as the runtime reads it: a list, in order, unknown names left out", () => {
  assert.deepEqual(readProviders("stripe,paypal"), ["stripe", "paypal"]);
  assert.deepEqual(readProviders(" PayPal , STRIPE, paypal"), ["paypal", "stripe"]);
  assert.deepEqual(readProviders("stripe,paypal-typo"), ["stripe"]);
  for (const off of ["none", "", undefined]) assert.deepEqual(readProviders(off), []);
});

test("what the customer can choose, also from a runtime that names only one", () => {
  assert.deepEqual(payChoices({ payments_provider: "stripe", payments_providers: ["stripe", "paypal"] }), ["stripe", "paypal"]);
  assert.deepEqual(payChoices({ payments_provider: "paypal" }), ["paypal"]);
  assert.deepEqual(payChoices({ payments_provider: "none" }), []);
});

test("the names on the pricing and privacy pages", () => {
  assert.equal(providerNames(["stripe", "paypal"]), "Stripe or PayPal");
  assert.equal(providerNames(["paypal"]), "PayPal");
  assert.equal(providerNames([]), null);
});
