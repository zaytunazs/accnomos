# Plans, limits and the billing/admin API contract (11 Nov 2026)

Decision log
- Account registry in **Supabase Postgres** (UK/EU region). It holds account metadata only: email, sign-in kind,
  plan, billing status, trial dates, promo redemptions, monthly usage counts, admin notes and an admin audit log.
  Never books, documents, receipts or tokens for other services.
- Payments by **Stripe and PayPal, both offered** (owner decision, 22 Dec 2026; `PAYMENTS_PROVIDER=stripe,paypal`). The
  customer picks card or PayPal at checkout (`provider`); the subscription's own provider then handles changes,
  cancelling and its self-service page, told apart by the id (`I-…` PayPal, `sub_…` Stripe). One subscription per
  account: a second one finished in another tab is stopped from renewing and noted in the admin's audit log
  (`duplicate_subscription`), and any payment taken for it is refunded by hand. The provider is the source of truth for payment
  state; Supabase mirrors it from verified webhooks. With PayPal: the trial stays ours (the subscription's `start_time`
  is the trial or comp end), UK VAT 20% is added by PayPal (`taxes.percentage` on each plan, ex-VAT prices), the
  subscription id is kept in `stripe_subscription_id` (no schema change), a percent/fixed code
  is sent as the subscription's own price: for every payment on the ordinary plan, or for the first payments on its
  `_INTRO` twin, which then goes on at the full price (a code that leaves nothing to pay is card only), and a cancel keeps
  the plan until the period paid for ends. Details: `app/billing/paypal_api.py`.
- **3-month free trial, no card.** Card asked before the trial ends (Stripe trial with
  `payment_method_collection=if_required`; reminder email 7 days before the end; if no card, the account becomes "Trial ended" and
  the next rule applies).
- **Not paying (decided 22 Dec 2026).** Plans renew and charge automatically. When a payment fails, or a trial or plan
  ends (`past_due`, `trial_ended`, `cancelled`), the account is read-only for 30 days from that moment
  (`accounts.unpaid_since`): everything can be viewed and exported, nothing added, and the apps say so each time they are
  opened. Then it is locked: only paying, `POST /books/export`, settings, support and an accountant's work in clients'
  books still answer. Nothing is deleted, and a payment opens it at once. A further failed try does not start the 30
  days again. Accounts already unpaid when migration 0003 runs get their 30 days from then. A failed Stripe payment is
  settled in its portal; PayPal has no way to do that, so checkout starts a new subscription at once and ends the old one.
- **Promo codes** created in the admin: percent off, fixed off, or free months (e.g. `YEARFREE` = 12 months free),
  optional plan restriction, max redemptions, expiry date. A percent or fixed code comes off the first payment,
  the first `duration_months`, or every payment (`forever`). Used again after a cancel, a code gives what is left of its
  time (`app/billing/discounts.py`).
- **Accountants (referral partners).** An admin adds an accountant, who gets a code and a link (`/join?code=…`) giving
  their clients a percentage (25% unless changed) off their first 12 months, counted from the first payment. The full
  price follows by itself; what to offer after the first year is not decided yet. An admin can also give them free-month codes
  (6 to 12 months on one chosen plan, with a maximum number of uses). A client accepts the accountant when they use a code. While
  they are linked, each plan payment earns the accountant a commission (25% unless changed) of what was paid ex VAT.
  Trials, free months and top-ups earn nothing; a refund takes its share back. Accnomos records what is owed and what
  the admin says was paid; it sends no money. Being someone's referral accountant does not open their books.
- Prices are **ex VAT** (UK VAT 20% added at checkout), shown with the inc-VAT figure for UK customers.
- Annual billing: 2 months free (Starter £100, Comprehensive £200, Ultimate £500 a year ex VAT).

## Plans

Market anchors (ex VAT, steady-state, checked 9 Nov 2026): Xero Ignite £18 (20 invoices, 10 bills), Grow £39,
Comprehensive £55; QuickBooks Simple Start £16, Essentials £38, Plus £56; Sage Start £14, Standard £28; FreeAgent
£19 / £33; Dext £24.17 for 250 documents; AutoEntry ~£0.21–£0.31 a document.

| Limit (per month unless stated) | Starter £10 | Comprehensive £20 | Ultimate £50 |
|---|---|---|---|
| Who it's for | Sole traders, side businesses | VAT-registered sole traders, small companies | Busier companies, online sellers, teams |
| Users (accountant access is free and extra) | 1 | 3 | 10 |
| AI-read documents (receipts, bills, statements) | 50 | 300 | 1,500 |
| Ask questions | 100 | 500 | 3,000 (fair use) |
| Live bank feeds | 1 | 3 | Unlimited |
| Sales invoices and quotes | 20 | Unlimited | Unlimited |
| Marketplace connections (eBay; Amazon later) | — | 1 | Unlimited |
| VAT returns (prepare, export, file once HMRC live) | ✓ | ✓ | ✓ |
| Income Tax: Self Assessment and quarterly figures | ✓ | ✓ | ✓ |
| Payroll (employees) | — | Up to 3 | Up to 20 |
| Autopilot rules | 5 | Unlimited | Unlimited |
| Projects/job costing (multi-currency is not built and not sold) | — | — | ✓ |
| Support | Email | Email | Priority email |

- **Bring your own AI** (own API key or local model): available on every plan; AI-read documents and Ask become fair
  use (no monthly cap). Price unchanged.
- **Top-up:** 100 extra AI-read documents for £3 (valid 12 months), any plan.
- Limits live in the `plans` table, editable in the admin without a deploy. Usage resets on the 1st of each month
  (UTC).
- At a limit: the action is refused with a friendly message offering a top-up or upgrade. Approving, editing and
  exporting existing work is never blocked; nothing already in the books is ever locked away.

## Data model (Supabase, schema `accnomos`)

- `accounts`: id (uuid), email, display_name, auth_kind (`personal`|`work`|`google`), auth_subject (stable id from
  Graph `/me` id or Google `sub`), created_at, last_seen_at, plan_code, status (`trialing`|`active`|`past_due`|
  `trial_ended`|`cancelled`|`comped`), trial_ends_at, comp_until, stripe_customer_id, stripe_subscription_id,
  billing_interval, country, notes, unpaid_since (set while not paying). Unique (auth_kind, auth_subject).
- `plans`: code (`starter`|`comprehensive`|`ultimate`), name, price_month_pence, price_year_pence,
  stripe_price_month, stripe_price_year, limits jsonb, active, sort.
- `usage`: account_id, month (date, 1st), docs, ask, invoices, topup_docs_remaining; PK (account_id, month).
- `promo_codes`: code, kind (`percent`|`fixed`|`free_months`), value, plan_codes text[] null=any, max_redemptions,
  redeemed_count, expires_at, active, created_by, stripe_coupon_id, accountant_id null, forever.
- `redemptions`: code, account_id, redeemed_at.
- `accountants`, `referrals` (one live link per account), `commissions` (one line per payment, refund or correction),
  `commission_payouts`: migration `0003_accountant_partners.sql`.
- `admin_audit`: id, at, admin_email, account_id null, action, detail jsonb.
- Row-level security on; only the runtime's service role reads/writes. Nothing is exposed to browsers directly.

## API (runtime; JSON; auth = the existing `X-Graph-Token` + `X-Account-Kind` headers)

Every response's keys are pinned in `docs/billing/api_shapes.json` and checked on both sides in CI (runtime:
`services/runtime/tests/test_billing_contract.py`; web: `apps/web/tests/unit/api-shapes.test.ts`). Where this list and
that file differ, the file wins; `ADMIN_UI_NOTES.md` explains the details (402 bodies, paging, the event batch).

Public
- `GET /plans` → `[{code, name, price_month_pence, price_year_pence, limits}]`

Customer
- `GET /account` → `{id, email, plan_code, status, read_only, locked, locks_at, trial_ends_at, comp_until, billing_interval,
  usage: {docs, ask, invoices, bank_feeds, users, marketplaces, topup_docs_remaining}, limits: {...}, own_ai: bool}`.
  First call registers the account (status `trialing`, trial 90 days, plan `comprehensive` during the trial).
- `POST /billing/checkout` `{plan_code, interval: "month"|"year", promo_code?, provider?}` → `{url}` (PayPal's approval page, or
  Stripe Checkout)
- `POST /billing/portal` → `{url}` (PayPal's automatic payments page, or the Stripe Customer Portal)
- `POST /billing/change-plan` `{plan_code, interval}` → `{url}` (PayPal: the buyer approves the revision; Stripe: the
  portal)
- `POST /billing/cancel` → `{ok, message, account}` (stops renewing; the plan runs to the end of the time paid for)
- `POST /billing/redeem` `{code}` → `{ok, message, account}` (free-months codes apply without Stripe)
- `GET /billing/accountant-code/{code}` → who the code is from and what it gives, shown before the client accepts
- `POST /billing/accountant/remove` → the client ends the link to their accountant
- `GET /partner` → the signed-in accountant's codes, clients, commission and payouts (matched by verified sign-in name the
  first time, then by the provider's stable id); `POST /partner/clients/{account_id}/end`
- `POST /billing/topup` `{provider?}` → `{url}` (100 documents: a PayPal order, or Stripe Checkout)
- `POST /billing/paypal/webhook` (verified with PayPal's verify-webhook-signature and `PAYPAL_WEBHOOK_ID`; idempotent by
  event id)
- `POST /billing/stripe/webhook` (Stripe signature verified; idempotent by event id)

Admin (allow-list `ADMIN_EMAILS`, identity verified server-side; every write goes to `admin_audit`)
- `GET /admin/metrics` → signups by day (30 d), trialing, active by plan, past_due, cancelled, MRR (pence),
  trials ending in 7 days
- `GET /admin/users?q=&plan=&status=&page=` → paged list with usage this month
- `GET /admin/users/{id}` → account, usage history, redemptions, Stripe summary (subscription, last invoices), notes,
  audit for that user
- `PATCH /admin/users/{id}` `{plan_code?, trial_ends_at?, comp_until?, status?, notes?}`
- `POST /admin/users/{id}/actions` `{action: "extend_trial"|"apply_code"|"cancel_at_period_end"|"resume"|
  "send_portal_link"|"grant_topup", ...}`
- `GET /admin/codes`, `POST /admin/codes`, `PATCH /admin/codes/{code}`
- `GET /admin/accountants`, `POST /admin/accountants`, `GET|PATCH /admin/accountants/{id}`, and under it
  `POST …/codes` (new discount, or free months on a plan), `…/clients`, `…/clients/{account_id}/end`, `…/payouts`
  (refused unless the amount is what is owed now), `…/adjustments`
- `GET /admin/plans`, `PATCH /admin/plans/{code}` (limits, active; a price change creates a new Stripe price)
- `GET /admin/audit?account_id=&page=`

## Analytics, error reports and bug reports

Decision log
- **Product analytics are first-party:** events go to Supabase `events` through the runtime, no third-party tracker,
  no cookies, no fingerprinting. Events carry the account id, an event name and a few non-financial properties
  (counts, durations, page, plan); never amounts, supplier names, document text, emails or file names. Users can turn
  analytics off in Settings › Privacy (`analytics_opt_out` on the account).
- **Errors:** Sentry (EU data region) for web, runtime and Android, with `send_default_pii=false`, request bodies,
  cookies, headers and query strings stripped, and a `before_send` scrubber that drops anything matching money,
  email, VAT number or token patterns. Enabled only when `SENTRY_DSN` is set. The admin shows the latest issues by
  linking to Sentry, plus our own counts.
- **Bug reports from users:** a "Report a problem" item (web Help menu and Android More) sends a message, the page,
  app version, browser/OS and, if the user ticks it, a screenshot; stored in Supabase `bug_reports`; triaged in the
  admin.

Data model additions
- `events`: id, at, account_id null, name, props jsonb, app (`web`|`android`|`api`), version.
- `bug_reports`: id, at, account_id, email, message, page, app, version, ua, screenshot_path null, status
  (`new`|`triaged`|`fixed`|`wont_fix`), admin_notes.
- Retention: events 13 months, bug reports until closed + 12 months.

API additions
- `POST /events` `{name, props, app, version}`, or a batch `{events: [...]}` of up to 20 → `202 {accepted, dropped}`
  (customer auth; dropped silently if opted out; rate-limited per event)
- `POST /bug-reports` `{message, page, app, version, ua, screenshot_b64?}` → `{id}`
- `GET /admin/analytics?from=&to=` → daily active accounts, sign-up → first document → first approval funnel,
  feature use counts (documents scanned, approvals, bank syncs, Ask questions, VAT/ITSA exports, eBay syncs), plan
  conversion from trial, top error counts by route (from runtime error logging), churn
- `GET /admin/bug-reports?status=&page=`, `PATCH /admin/bug-reports/{id}` `{status?, admin_notes?}`,
  `GET /admin/bug-reports/{id}/screenshot` → `{url, expires_in}` (a signed storage link)
