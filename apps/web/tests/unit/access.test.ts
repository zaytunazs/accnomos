import assert from "node:assert/strict";
import { test } from "node:test";
import { accessAction, accessOf, accessState, closeReminder, noteAccount, openWhenLocked, untilLock } from "../../src/lib/access.ts";

const account = (over: object = {}) => ({ status: "active" as const, read_only: false, locked: false, locks_at: null, payments_provider: "stripe" as const, ...over });
const missed = account({ status: "past_due", read_only: true, locks_at: "2027-01-21T10:00:00+00:00" });

test("an account in good standing has no notice; a missed payment names the day it locks", () => {
  assert.equal(accessOf(account()), null);
  const a = accessOf(missed)!;
  assert.deepEqual(a, { status: "past_due", locked: false, locksAt: "2027-01-21T10:00:00+00:00", pays: true });
  assert.equal(untilLock(a), "until 21 January 2027");
  assert.equal(accessAction(a), "Pay now");
  assert.equal(accessAction({ status: "trial_ended", pays: true }), "Choose a plan");
  assert.equal(accessAction({ status: "past_due", pays: false }), "Enter a code");
});

test("a locked account can still pay, export, get help and sign in, and nothing else", () => {
  for (const p of ["/settings", "/settings/billing", "/support", "/help/vat", "/privacy", "/terms", "/connect"]) assert.equal(openWhenLocked(p), true, p);
  for (const p of ["/", "/review", "/sales", "/files", "/settingsx", "/vat"]) assert.equal(openWhenLocked(p), false, p);
});

test("the reminder comes once each time the app is opened, not when back from paying or when locked", () => {
  noteAccount(missed, true);
  assert.equal(accessState().reminding, false);
  noteAccount({ ...missed, locked: true });
  assert.equal(accessState().reminding, false);
  noteAccount(missed);
  assert.equal(accessState().reminding, true);
  noteAccount(missed, true); // another read of the account does not close it
  assert.equal(accessState().reminding, true);
  closeReminder();
  noteAccount(missed);
  assert.equal(accessState().reminding, false);
  noteAccount(account());
  assert.equal(accessState().access, null);
});
