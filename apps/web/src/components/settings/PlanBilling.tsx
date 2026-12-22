"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { useAccount } from "@/components/jobs/useAccount";
import { fieldInput, fieldLabel, primaryButton, secondaryButton } from "@/components/invoices/Modal";
import { accessReason, noteAccount, untilLock } from "@/lib/access";
import { track } from "@/lib/analytics";
import { accountantOffer, billingApi, fetchPlans } from "@/lib/billing-api";
import {
  DEFAULT_PLANS, PLAN_NAMES, STATUS_LABEL, TOPUP_DOCS, TOPUP_PENCE, longDate, money, perMonth, trialReminder, usageMeters, withVat,
  type BillingInterval, type PlanCode, type RtAccount, type RtAccountOff, type RtPlan,
} from "@/lib/billing";
import { demoSession } from "@/lib/demo";
import InviteCard from "@/components/partners/InviteCard";
import { DISCOUNT_MONTHS, cleanCode, clearInvite, discounted, personLabel, savedInvite, type CodeOffer } from "@/lib/partners";
import { PAYMENTS_OFF_NOTE, PAY_WITH, PROVIDER_NAME, payChoices, type PaidProvider } from "@/lib/payments";

/**
 * Settings › Plan & billing: where the plan stands, this month's use, and every way to change it. Buying (subscribe,
 * change plan, cancel, top-up, manage) shows only when the runtime takes payments (lib/payments.ts); with `none` the
 * plans, the trial and promo codes still show and work. With both Stripe and PayPal the customer picks one before
 * subscribing; after that their subscription's own provider handles it (`payments_provider`): Stripe's portal, or
 * PayPal revisions and its automatic payments page.
 */
export default function PlanBilling({ card, heading }: { card: string; heading: string }) {
  const account = useAccount();
  const [acct, setAcct] = useState<RtAccount | null>(null);
  const [plans, setPlans] = useState<RtPlan[]>(DEFAULT_PLANS);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [pick, setPick] = useState<PlanCode>("comprehensive");
  const [interval, setInterval] = useState<BillingInterval>("month");
  const [promo, setPromo] = useState("");
  const [payWith, setPayWith] = useState<PaidProvider | null>(null);
  const [code, setCode] = useState("");
  const [demo, setDemo] = useState(false);
  const [off, setOff] = useState<RtAccountOff | null>(null);
  const [confirmCancel, setConfirmCancel] = useState(false);
  const [offer, setOffer] = useState<CodeOffer | null>(null); // an accountant's code, waiting for a yes or no
  const [confirmRemove, setConfirmRemove] = useState(false);

  useEffect(() => {
    queueMicrotask(() => {
      setDemo(!!demoSession());
      // Back from the payment provider (PayPal's approval, or Stripe Checkout): /settings/billing?checkout=…, ?change=…
      // or ?topup=… (see app/settings/billing).
      const q = new URLSearchParams(window.location.search);
      const back = q.get("checkout") ?? q.get("change") ?? q.get("topup");
      if (back === "success")
        setMessage(
          q.get("topup")
            ? "Thank you: your extra documents are being added."
            : q.get("change")
              ? "Thank you: your new plan shows here within a minute."
              : "Thank you: your plan is being set up. It shows here within a minute.",
        );
      else if (back === "cancelled") setMessage(q.get("change") ? "Your plan is unchanged." : "Nothing was charged.");
    });
    fetchPlans().then((p) => p && setPlans(p));
  }, []);

  const load = useCallback(async () => {
    if (!account) return;
    try {
      const a = await billingApi.account(account);
      if (!a.configured) {
        setOff(a);
        return;
      }
      setAcct(a);
      setPick(a.plan_code);
      if (a.billing_interval) setInterval(a.billing_interval);
      const invite = demoSession() ? null : savedInvite(); // from /join?code=…
      if (invite) {
        const o = await accountantOffer(invite).catch(() => undefined); // undefined: could not ask; try again next time
        if (o === null || (o && a.accountant && o.kind !== "free_months")) clearInvite();
        else if (o) setOffer(o);
      }
    } catch (e) {
      setError((e as Error).message);
    }
  }, [account]);

  // What the rest of the app says about the account follows what this page has just read or changed.
  useEffect(() => {
    if (acct && !demoSession()) noteAccount(acct, true);
  }, [acct]);

  useEffect(() => {
    // Defer so state is not set synchronously in the effect body.
    queueMicrotask(() => void load());
  }, [load]);

  async function go(what: string, run: () => Promise<{ url: string }>) {
    setBusy(what);
    setError(null);
    try {
      const { url } = await run();
      window.location.assign(url);
    } catch (e) {
      setError((e as Error).message);
      setBusy(null);
    }
  }

  async function cancelPlan() {
    if (!account) return;
    setBusy("cancel");
    setError(null);
    setMessage(null);
    try {
      track("cancel_click");
      const r = await billingApi.cancel(account);
      setConfirmCancel(false);
      if (r.ok) {
        setMessage(r.message);
        setAcct(r.account);
      } else setError(r.message);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(null);
    }
  }

  /** Whether a typed code is an accountant's: it then waits for the client's yes (InviteCard) instead of being used. */
  async function asksFirst(typed: string): Promise<boolean> {
    const clean = cleanCode(typed);
    const o = clean ? await accountantOffer(clean) : null;
    if (o) setOffer(o);
    return !!o;
  }

  async function redeem(accepted?: CodeOffer) {
    const use = accepted?.code ?? code.trim();
    if (!account || !use) return;
    setBusy("redeem");
    setError(null);
    setMessage(null);
    try {
      if (!accepted && (await asksFirst(use))) return;
      track("redeem_click");
      const r = await billingApi.redeem(account, use);
      if (accepted) {
        setOffer(null);
        clearInvite();
      }
      if (r.ok) {
        setMessage(r.message);
        setCode("");
        if (accepted) setPromo("");
        setAcct(r.account);
      } else setError(r.message);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(null);
    }
  }

  async function subscribe(provider?: PaidProvider) {
    if (!account) return;
    const typed = promo.trim();
    if (typed) {
      setBusy("checkout");
      setError(null);
      try {
        if (await asksFirst(typed)) return setBusy(null);
      } catch (e) {
        setError((e as Error).message);
        return setBusy(null);
      }
    }
    await go("checkout", () => billingApi.checkout(account, { plan_code: pick, interval, ...(typed ? { promo_code: typed } : {}), ...(provider ? { provider } : {}) }));
  }

  async function removeAccountant() {
    if (!account) return;
    setBusy("accountant");
    setError(null);
    setMessage(null);
    try {
      setAcct(await billingApi.removeAccountant(account));
      setConfirmRemove(false);
      setMessage("Removed: they no longer see your plan.");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(null);
    }
  }

  if (demo) {
    return (
      <section aria-labelledby="plan-billing" className={card}>
        <h2 id="plan-billing" className={heading}>Plan &amp; billing</h2>
        <p className="mt-1 text-sm text-muted">The demo has no plan. Your own books start with a 3-month free trial and no card.</p>
        <Link href="/pricing" className="mt-2 inline-block text-sm font-bold text-teal-dark underline underline-offset-2">See the plans</Link>
      </section>
    );
  }
  if (off) {
    // The runtime has no billing set up: no plans, limits or payments to show.
    return (
      <section aria-labelledby="plan-billing" className={card} data-billing-off="">
        <h2 id="plan-billing" className={heading}>Plan &amp; billing</h2>
        <p className="mt-1 text-sm text-muted">{off.detail}</p>
      </section>
    );
  }
  if (account === null) {
    return (
      <section aria-labelledby="plan-billing" className={card}>
        <h2 id="plan-billing" className={heading}>Plan &amp; billing</h2>
        <p className="mt-1 text-sm text-muted">Sign in to see your plan.</p>
      </section>
    );
  }

  const reminder = acct ? trialReminder(acct) : null;
  const meters = acct ? usageMeters(acct) : [];
  const current = plans.find((p) => p.code === acct?.plan_code);
  const picked = plans.find((p) => p.code === pick) ?? plans[0];
  const paying = acct?.status === "active" || acct?.status === "past_due";
  // Nothing offers to take money until the runtime says it can (and not while the account is loading).
  const choices = acct ? payChoices(acct) : [];
  const pays = choices.length > 0;
  // A subscription (one made during the trial is `trialing` until it starts); `ending` once it is set not to renew.
  const has = !!acct?.subscribed && (paying || acct.status === "trialing");
  const subscribed = has && !acct?.cancel_at_period_end;
  const ending = has && !subscribed;
  const choosing = pays && !has && choices.length > 1;
  // Who a new subscription would go through, and who the wording is about: the subscription's own provider once there is one.
  const via: PaidProvider | undefined = payWith && choices.includes(payWith) ? payWith : choices[0];
  const provider = has ? acct?.payments_provider : via;
  const providerName = provider ? PROVIDER_NAME[provider] : null;
  const paypal = provider === "paypal";
  const managePaypal = acct?.payments_provider === "paypal";
  // The accountant's discount, for a plan chosen now (an existing subscription has the price it started with).
  const accountantOff = acct?.accountant && !has && !paying ? acct.accountant.discount_percent : null;
  const offMonths = acct?.accountant?.discount_months ?? DISCOUNT_MONTHS;
  const price = (pence: number) => (accountantOff ? discounted(pence, accountantOff) : pence);
  const manageLabel = managePaypal ? "Manage in PayPal" : "Manage card & invoices";

  return (
    <div className="space-y-4" data-plan-billing="">
      {reminder && (
        <div role="status" className="rounded-2xl border-2 border-brass bg-brass/10 p-4 text-[15px] text-ink">
          <strong>Your free trial ends {reminder.days === 0 ? "today" : reminder.days === 1 ? "tomorrow" : `in ${reminder.days} days`}</strong> ({longDate(acct?.trial_ends_at)}).
          {pays
            ? subscribed
              ? "Your plan starts then; nothing is charged before."
              : `Choose a plan below and ${choosing ? "subscribe" : paypal ? "subscribe with PayPal" : "add a card"} before then to keep going. If you do not, your books are read-only for 30 days and then locked; nothing is deleted.`
            : "After that your books are read-only for 30 days and then locked, until a plan or a promo code is applied; nothing is deleted."}
        </div>
      )}

      {offer && acct && (
        <InviteCard
          offer={offer}
          busy={busy !== null}
          onAccept={() => void redeem(offer)}
          onDecline={() => {
            clearInvite();
            setOffer(null);
          }}
        />
      )}

      <section aria-labelledby="plan-billing" className={card}>
        <h2 id="plan-billing" className={heading}>Plan &amp; billing</h2>
        {error && <p role="alert" className="mt-2 text-sm font-bold text-red-700">{error}</p>}
        {message && <p role="status" className="mt-2 text-sm font-bold text-teal-dark">{message}</p>}
        {!acct && !error && <p className="mt-2 text-sm text-muted">Loading your plan…</p>}
        {acct && (
          <dl className="mt-3 divide-y divide-border">
            <Row label="Plan" value={PLAN_NAMES[acct.plan_code]} />
            <Row label="Status" value={STATUS_LABEL[acct.status]} />
            {acct.status === "trialing" && <Row label="Free trial ends" value={longDate(acct.trial_ends_at)} />}
            {acct.status === "comped" && <Row label="Free until" value={acct.comp_until ? longDate(acct.comp_until) : "No end date"} />}
            {paying && acct.billing_interval && <Row label="Billed" value={acct.billing_interval === "year" ? "Yearly" : "Monthly"} />}
            {paying && acct.current_period_end && (
              <Row label={acct.cancel_at_period_end ? "Ends on" : "Renews on"} value={longDate(acct.current_period_end)} />
            )}
            {current && (
              <Row label="Price" value={`${money(acct.billing_interval === "year" ? current.price_year_pence : current.price_month_pence)} ${acct.billing_interval === "year" ? "a year" : "a month"} plus VAT${acct.accountant?.discount_percent ? ", before your discount" : ""}`} />
            )}
          </dl>
        )}
        {acct?.accountant && (
          <div className="mt-3 rounded-xl bg-ground p-3 text-sm text-ink" data-my-accountant="">
            <p>
              <strong>{personLabel(acct.accountant)}</strong> is your accountant here{accountantOff ? <>, so <strong>{accountantOff}% comes off {offMonths === DISCOUNT_MONTHS ? `your first ${DISCOUNT_MONTHS} months` : offMonths === 1 ? "your next month" : `your next ${offMonths} months`}</strong> of the plan you choose, then you pay the full price</> : ""}. They see your name, email, plan and what you pay for it, and earn a share of that. They don&apos;t see your books unless you share those separately.
            </p>
            {confirmRemove ? (
              <div className="mt-2 flex flex-wrap items-center gap-2">
                <span>Remove {acct.accountant.name}? {has || paying ? "Your price stays as it is." : "You lose their discount on a plan you choose later."}</span>
                <button type="button" className={primaryButton} disabled={busy !== null} onClick={() => void removeAccountant()}>Yes, remove</button>
                <button type="button" className={secondaryButton} onClick={() => setConfirmRemove(false)}>Keep</button>
              </div>
            ) : (
              <button type="button" className="mt-1 font-bold text-teal-dark underline underline-offset-2" onClick={() => setConfirmRemove(true)}>Remove {acct.accountant.name}</button>
            )}
          </div>
        )}
        {acct?.read_only && (
          <p className="mt-3 rounded-xl bg-ground p-3 text-sm text-ink" data-read-only="">
            {accessReason(acct.status)}, so {acct.locked ? "your account is locked" : `your books are read-only ${untilLock({ locksAt: acct.locks_at })}, then locked`}.{" "}
            {!pays ? "Redeem a promo code below" : acct.status === "past_due" ? "Pay" : "Choose a plan"} to {acct.locked ? "open it again" : "carry on"}; nothing has been deleted.
          </p>
        )}
        {paying && acct?.cancel_at_period_end && (
          <p className="mt-3 rounded-xl bg-ground p-3 text-sm text-ink">
            Your plan is set to end on {longDate(acct.current_period_end)}.{" "}
            {ending ? "Resume it under Manage card & invoices." : "To keep going, choose a plan below: nothing is charged until that date."}
          </p>
        )}
        {acct?.status === "past_due" && (
          <div className="mt-3 rounded-xl bg-ground p-3 text-sm text-ink" data-pay-now="">
            <p>
              {managePaypal
                ? "Pay now starts your plan again from today and ends the subscription whose payment failed, so you are never charged twice."
                : "Pay now opens your unpaid invoice, where you can pay it or change your card."}
            </p>
            <div className="mt-2 flex flex-wrap gap-2">
              {managePaypal ? (
                choices.map((p) => (
                  <button key={p} type="button" className={p === "paypal" ? primaryButton : secondaryButton} disabled={!account || busy !== null} onClick={() => void go("pay", () => billingApi.checkout(account!, { plan_code: acct.plan_code, interval: acct.billing_interval ?? "month", provider: p }))}>
                    Pay now {PAY_WITH[p]}
                  </button>
                ))
              ) : (
                <button type="button" className={primaryButton} disabled={!account || busy !== null} onClick={() => void go("pay", () => billingApi.portal(account!))}>Pay now</button>
              )}
            </div>
          </div>
        )}
      </section>

      {acct && (
        <section aria-labelledby="plan-usage" className={card}>
          <h2 id="plan-usage" className={heading}>This month&apos;s use</h2>
          <p className="mt-1 text-sm text-muted">Resets on the 1st of each month. A limit never stops you approving, editing or exporting what is already in your books.</p>
          <ul className="mt-3 space-y-3">
            {meters.map((m) => (
              <li key={m.key}>
                <div className="flex items-baseline justify-between gap-3 text-sm">
                  <span className="font-bold text-ink">{m.label}</span>
                  <span className="text-muted" data-meter-value={m.key}>
                    {m.used.toLocaleString("en-GB")} of {m.limit === null ? "unlimited" : m.limit.toLocaleString("en-GB")}
                  </span>
                </div>
                <div
                  role="meter"
                  aria-label={m.label}
                  aria-valuemin={0}
                  aria-valuemax={m.limit ?? m.used}
                  aria-valuenow={m.used}
                  className="mt-1 h-2.5 overflow-hidden rounded-full bg-ground"
                >
                  <div
                    className={`h-full rounded-full ${m.state === "full" ? "bg-red-700" : m.state === "near" ? "bg-brass" : "bg-teal"}`}
                    style={{ width: `${m.limit === null ? 6 : Math.max(m.used > 0 ? 3 : 0, Math.round(m.ratio * 100))}%` }}
                  />
                </div>
                {m.extra && <p className="mt-0.5 text-xs text-muted">{m.extra}</p>}
              </li>
            ))}
          </ul>
        </section>
      )}

      <section aria-labelledby="plan-change" className={card}>
        <h2 id="plan-change" className={heading}>{paying ? "Change plan" : "Choose a plan"}</h2>
        <div role="radiogroup" aria-label="Plan" className="mt-3 grid gap-2 min-[560px]:grid-cols-3">
          {plans.map((p) => (
            <button
              key={p.code}
              type="button"
              role="radio"
              aria-checked={pick === p.code}
              onClick={() => setPick(p.code)}
              className={`rounded-xl border px-3 py-2 text-left ${pick === p.code ? "border-2 border-teal bg-teal-tint" : "border-border bg-white hover:bg-ground"}`}
            >
              <span className="block text-[15px] font-extrabold text-ink">{p.name}</span>
              <span className="block text-sm text-muted">
                {money(price(perMonth(p, interval)))} a month + VAT
              </span>
            </button>
          ))}
        </div>
        <div role="radiogroup" aria-label="Billing" className="mt-3 flex flex-wrap gap-2">
          {(["month", "year"] as const).map((i) => (
            <button
              key={i}
              type="button"
              role="radio"
              aria-checked={interval === i}
              onClick={() => setInterval(i)}
              className={`h-10 rounded-xl border px-4 text-sm font-bold ${interval === i ? "border-2 border-teal bg-teal-tint text-teal-dark" : "border-border bg-white text-ink"}`}
            >
              {i === "month" ? "Monthly" : "Yearly, 2 months free"}
            </button>
          ))}
        </div>
        {picked && (
          <p className="mt-2 text-sm text-muted">
            {PLAN_NAMES[picked.code]}: {money(price(interval === "month" ? picked.price_month_pence : picked.price_year_pence))} {interval === "month" ? "a month" : "a year"} plus VAT
            ({money(withVat(price(interval === "month" ? picked.price_month_pence : picked.price_year_pence)))} with UK VAT){accountantOff ? `, with ${accountantOff}% off through your accountant` : ""}.
          </p>
        )}
        {!pays && acct && (
          <p className="mt-3 rounded-xl bg-ground p-3 text-sm text-ink" data-payments-off="">{PAYMENTS_OFF_NOTE}</p>
        )}
        {pays && (
        <>
        {choosing && (
          <div role="radiogroup" aria-label="How to pay" className="mt-3 flex flex-wrap gap-2">
            {choices.map((p) => (
              <button
                key={p}
                type="button"
                role="radio"
                aria-checked={via === p}
                onClick={() => setPayWith(p)}
                className={`h-10 rounded-xl border px-4 text-sm font-bold ${via === p ? "border-2 border-teal bg-teal-tint text-teal-dark" : "border-border bg-white text-ink"}`}
              >
                {p === "stripe" ? "Card" : PROVIDER_NAME[p]}
              </button>
            ))}
          </div>
        )}
        {!has && (
          <label className="mt-3 block">
            <span className={fieldLabel}>Promo code (optional)</span>
            <input className={fieldInput} value={promo} onChange={(e) => setPromo(e.target.value)} autoComplete="off" />
          </label>
        )}
        <div className="mt-3 flex flex-wrap gap-2">
          {!ending && (
            <button
              type="button"
              className={primaryButton}
              disabled={!account || busy !== null}
              onClick={() => {
                track(subscribed ? "change_plan_click" : "upgrade_click", { plan: pick, interval });
                void (subscribed ? go("checkout", () => billingApi.changePlan(account!, { plan_code: pick, interval })) : subscribe(choosing ? via : undefined));
              }}
            >
              {subscribed ? "Change plan" : choosing || paypal ? `Subscribe ${PAY_WITH[via!]}` : "Upgrade"}
            </button>
          )}
          <button type="button" className={secondaryButton} disabled={!account || busy !== null || acct?.has_payment_account === false} onClick={() => void go("portal", () => billingApi.portal(account!))}>
            {manageLabel}
          </button>
          {subscribed && !confirmCancel && (
            <button type="button" className={secondaryButton} disabled={!account || busy !== null} onClick={() => setConfirmCancel(true)}>
              Cancel plan
            </button>
          )}
        </div>
        {confirmCancel && (
          <div className="mt-3 flex flex-wrap items-center gap-2 rounded-xl bg-ground p-3 text-sm" data-confirm-cancel="">
            <span>
              Cancel your plan? Nothing more is taken.{" "}
              {acct?.status === "trialing" ? "Your free trial carries on to its end date." : "You keep it until the end of the time already paid for, then your books are read-only for 30 days and then locked; nothing is deleted."}
            </span>
            <button type="button" className={primaryButton} disabled={busy !== null} onClick={() => void cancelPlan()}>
              {busy === "cancel" ? "Cancelling…" : "Yes, cancel"}
            </button>
            <button type="button" className={secondaryButton} onClick={() => setConfirmCancel(false)}>
              Keep my plan
            </button>
          </div>
        )}
        <p className="mt-2 text-xs text-muted">
          {paypal
            ? "Payment is taken by PayPal: you approve the subscription there, and we never see your card or PayPal login. Prices are plus UK VAT at 20%, added by PayPal. Cancel any time here or in PayPal."
            : `Payment is taken by ${providerName ?? "our payment provider"}; we never see or store your card. Cancel any time from Manage card & invoices.`}
        </p>
        </>
        )}
      </section>

      <section aria-labelledby="plan-extras" className={card}>
        <h2 id="plan-extras" className={heading}>{pays ? "Top up, codes and your own AI" : "Codes and your own AI"}</h2>
        {pays && (
        <div className="mt-3 flex flex-wrap items-center gap-3">
          {choices.map((p) => (
            <button
              key={p}
              type="button"
              className={secondaryButton}
              disabled={!account || busy !== null}
              onClick={() => {
                track("topup_click", { source: "settings" });
                void go("topup", () => billingApi.topup(account!, choices.length > 1 ? p : undefined));
              }}
            >
              Buy {TOPUP_DOCS} documents{choices.length > 1 ? ` ${PAY_WITH[p]}` : ""}
            </button>
          ))}
          <span className="text-sm text-muted">{money(TOPUP_PENCE)}, valid for 12 months, on any plan.</span>
        </div>
        )}
        <form
          className="mt-4 flex flex-wrap items-end gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            void redeem();
          }}
        >
          <label className="min-w-0 flex-1">
            <span className={fieldLabel}>Redeem a code</span>
            <input className={fieldInput} value={code} onChange={(e) => setCode(e.target.value)} autoComplete="off" />
          </label>
          <button type="submit" className={secondaryButton} disabled={!account || busy !== null || !code.trim()}>
            Redeem
          </button>
        </form>
        <p className="mt-4 text-sm text-muted">
          <strong className="text-ink">Bring your own AI.</strong> Use your own API key or a local model on any plan: AI-read documents and Ask
          become fair use with no monthly cap, and the price does not change. Set it up under{" "}
          <a href="#settings-ai" className="font-bold text-teal-dark underline underline-offset-2" onClick={() => { window.location.hash = "settings-ai"; }}>
            Settings › AI
          </a>.
        </p>
        <p className="mt-2 text-sm text-muted">
          <Link href="/pricing" className="font-bold text-teal-dark underline underline-offset-2">Compare the plans</Link>
        </p>
      </section>
    </div>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-center justify-between gap-3 py-3">
      <dt className="text-[15px] font-bold text-ink">{label}</dt>
      <dd className="text-sm text-ink">{value}</dd>
    </div>
  );
}
