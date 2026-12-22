# Going live: what to change, and what must not change

**Today everything HMRC is sandbox.** The owner decides when to switch; until then nothing in the repo, the compose file
or `.env.example` points at HMRC production, and no production credential exists anywhere in the repo. The switch is
environment variables only: no code change. Companies House has no sandbox, so its key is the same before and after.

Facts below were checked on 27 Oct 2026 against the pages cited in the root `REVIEW.md` of the `claude/company-lookup`
branch (HMRC Developer Hub, Companies House developer guides). Re-check them on the day: HMRC changes its process.

## 1. HMRC: a production application

Done by the owner on the HMRC Developer Hub (developer.service.hmrc.gov.uk), not in code.

1. **Sandbox first.** HMRC gives production credentials only after the sandbox application has been tested. Keep the
   sandbox application; it stays the test environment.
2. **Request production credentials** for the application, with these API subscriptions:
   - **VAT (MTD)**: obligations, submit return, view return, liabilities, payments (user-restricted, `read:vat write:vat`).
   - **Check a UK VAT number, version 2.0** (application-restricted, client credentials with the `read:vat` scope).
     Version 1.0 was removed on 17 February 2025; v2.0 needs registration, and HMRC says it takes around 2 weeks and
     needs Terms of Use 2.0 accepted.
3. **Fraud-prevention headers.** Before HMRC approves MTD VAT for production it reviews the `Gov-*` headers. Run the
   sandbox validator first and fix anything it reports:
   `POST /hmrc/validate-headers` and `GET /hmrc/validation-feedback?method=WEB_APP_VIA_SERVER` on the relay (both work
   only against the sandbox, on purpose). `docs/HMRC.md` lists every header and where it comes from.
4. **Production redirect URI.** Register exactly the relay's public callback, e.g. `https://api.accnomos.com/hmrc/callback`,
   on the production application. It must equal `HMRC_REDIRECT_URI` character for character.
5. Expect HMRC's production checklist (name, privacy policy and terms URLs, the declaration wording on `/vat`). Answer it
   from the product as it is; do not add claims it doesn't meet.

## 2. The environment change (relay only)

One switch, `HMRC_ENV`, on the **relay** (since 11 Nov 2026; before that the switch was `HMRC_BASE`). In the server's
`.env` (never committed):

| Variable | Sandbox (today, the default) | Production (VAT) |
|---|---|---|
| `HMRC_ENV` | `sandbox` | `production` |
| `HMRC_CLIENT_ID` / `HMRC_CLIENT_SECRET` | sandbox application | **keep them**: sandbox test builds use them |
| `HMRC_PROD_CLIENT_ID` / `HMRC_PROD_CLIENT_SECRET` | empty | the production application's credentials |
| `HMRC_REDIRECT_URI` | the relay's `/hmrc/callback` | the same URL, registered on **both** applications |
| `RELAY_PUBLIC_IP` | the server's public IP | the same (needed for `Gov-Vendor-Public-IP`) |

`HMRC_BASE` / `HMRC_AUTH_BASE` are the sandbox hosts; with `HMRC_ENV=production` real users' calls go to
`https://api.service.hmrc.gov.uk` and `https://www.tax.service.gov.uk` (fixed in `relay/settings.py`, not configurable).
Then `docker compose -f deploy/docker-compose.yml --env-file .env up -d relay` and check `GET /hmrc/status`:
`"environment": "production"`, `"vat": {"live_filing": true, …}`.

What follows from `HMRC_ENV=production` (code; nothing else to set):
- Users sign in with their own HMRC account (OAuth, as before) and VAT returns go to HMRC's live service.
- On the web, **Submit VAT return to HMRC** stops being greyed out for real users (the page reads `/hmrc/status`). The
  demo keeps it greyed out. Android stays greyed out until its card is worded for live filing
  (`apps/mobile/lib/widgets/hmrc_filing.dart`).
- Builds made to test the integration (`NEXT_PUBLIC_HMRC_SANDBOX=1`, or `--dart-define=HMRC_SANDBOX=1` for Android) send
  `X-HMRC-Environment: sandbox` from a demo and the relay serves it with the sandbox application (test user, validator,
  feedback). The OAuth callback tells the two apart by the state's signature.
- **Before switching, put HMRC back into the privacy page** (`apps/web/src/app/privacy/page.tsx`): the sign-in tokens held
  in the browser tab, and the device details sent in HMRC's fraud-prevention headers.
- `Gov-Test-Scenario` is never sent to production; `/hmrc/test-user`, `/hmrc/validate-headers` and
  `/hmrc/validation-feedback` refuse with 403 unless the request asks for the sandbox.
- **MTD Income Tax stays off**: every `/itsa/*` route answers 403 against production, whatever is set
  (HMRC stopped accepting production-credential requests for new 2026-27 quarterly-update products on 15 Sep 2026).
  `/self-employment` hides its Submit and offers the "File it yourself" quarterly figures and SA103S/SA103F pages.
- Without the production credentials, production mode files nothing: `/hmrc/status` says `live_filing: false` and
  the VAT page offers the bridging file ("Filing to HMRC from Accnomos is planned.").

Evidence for HMRC's questionnaire: `docs/hmrc/PRODUCTION_APPLICATION.md` (draft answers and owner steps) and
`tools/hmrc/fph_validate.py` (Test Fraud Prevention Headers API report, saved to `docs/hmrc/`).

## 3. Companies House (runtime)

| Variable | Value |
|---|---|
| `COMPANIES_HOUSE_API_KEY` | a key from developer.company-information.service.gov.uk (free; "REST" key). Empty = *Look up* is hidden |
| `HMRC_RELAY_URL` | how the runtime reaches the relay; `http://relay:8787` inside the compose network (the default) |

The key is sent as HTTP Basic (key as the username, empty password). Companies House allows 600 requests per 5 minutes
per key; the runtime asks for at most 60 a minute per process and caches answers for 24 hours.

## 3a. Online payments (runtime, optional)

Payment links on invoices through each user's own Stripe or PayPal account (`services/runtime/app/online_payments.py`;
the design and its sources are in that module's docstring and `app/payment_providers.py`). All empty by default: the feature is then off and Settings says so.
Only the platform's credentials live here; a user's link is just their account id in their own OneDrive.

| Variable | Value |
|---|---|
| `STRIPE_SECRET_KEY` | the platform account's **test** secret key (`sk_test_…`). A live key is refused unless `PAYMENTS_LIVE=1` |
| `STRIPE_CONNECT_CLIENT_ID` | Connect OAuth client id (`ca_…`), Dashboard › Settings › Connect › Onboarding options › OAuth (enable OAuth there) |
| `STRIPE_REDIRECT_URI` | `https://api.accnomos.com/payments/online/stripe/callback`, also added as a redirect URI in those OAuth settings |
| `PAYPAL_CLIENT_ID`, `PAYPAL_CLIENT_SECRET` | the REST app's **sandbox** credentials (developer.paypal.com › Apps & Credentials) |
| `PAYPAL_PARTNER_MERCHANT_ID` | the platform's own PayPal merchant id (the partner) |
| `PAYPAL_PARTNER_ATTRIBUTION_ID` | the partner BN code PayPal issues; required on partner calls |
| `PAYPAL_RETURN_URL` | `https://api.accnomos.com/payments/online/paypal/callback` |
| `PAYPAL_BASE` | `https://api-m.sandbox.paypal.com` (default). The live API is refused unless `PAYMENTS_LIVE=1` |
| `PAYMENTS_STATE_KEY` | optional; signs the connect `state` (default: derived from the provider's secret) |
| `PAYMENTS_LIVE` | leave empty. `1` allows live keys; not to be set until live payments have been reviewed and tested |

PayPal's partner onboarding and acting for a merchant (`PayPal-Auth-Assertion`) work only once PayPal has approved
the platform as a partner; until then leave the PayPal variables empty and users can still use a PayPal.me link.
Stripe and PayPal webhooks are **not** used (no endpoint to register): payments are found when the user opens Invoices.
## 3b. Website chat "Ask about Accnomos" (runtime)

The public pages' chat calls `POST /public/chat` on the runtime (`services/runtime/app/public_chat.py`). It needs no
sign-in and answers only from `services/runtime/app/public_kb.md`. All variables are optional; the defaults are safe.

| Variable | Default | What it does |
|---|---|---|
| `PUBLIC_CONTACT_EMAIL` | `admin@zaytunauk.co.uk` | Where off-topic or unanswerable questions are referred (also returned to the page). An invalid value falls back to the default |
| `PUBLIC_CHAT_PER_MIN` | `6` | Questions per minute per visitor IP, on top of `RATE_LIMIT_PER_MIN`. `0` turns this limit off (the e2e suite does) |
| `PUBLIC_CHAT` | `on` | `off` makes the route answer 503 with the contact address |
| `PUBLIC_CHAT_AI_MODE` | `local` | The chat's model: the server's own local model (`OLLAMA_BASE`, `OLLAMA_MODEL`, the local open-weights model on our own server). `key` spends the operator's `META_API_KEY`, so set it only on purpose. Visitors' `X-AI-*` headers are always ignored |
| `PUBLIC_CHAT_MODEL` | (`OLLAMA_MODEL`) | A different model name for the chat only |
| `PUBLIC_SITE_HOSTS` | `accnomos.com` | Hosts an answer may link to (comma-separated, subdomains included); any other link is removed |

Web build: `NEXT_PUBLIC_CONTACT_EMAIL` (default `admin@zaytunauk.co.uk`) is the address shown under the chat and in the
footer before any answer arrives; keep it equal to
`PUBLIC_CONTACT_EMAIL`.

**What the website offers.** The public pages and the pricing table describe only what a customer can use today. Four
build settings change that, all empty by default (repository variables in `.github/workflows/deploy-web.yml`):

| Web build | Set to `1` when | What appears |
|---|---|---|
| `NEXT_PUBLIC_LIVE_PAYPAL` | the runtime has live PayPal credentials and `PAYMENTS_LIVE=1` | Sync PayPal, pay links and bill pay on the home page and *How it works* |
| `NEXT_PUBLIC_LIVE_BANK_FEEDS` | the runtime has live TrueLayer credentials, `TRUELAYER_ENV=live` and `BANKFEEDS_LIVE=1` | *Live bank feeds* in the pricing table (otherwise *Bank statement import*) |
| `NEXT_PUBLIC_LIVE_EBAY` | the runtime has live eBay credentials and `EBAY_ENV=production` | *Marketplace connections* in the pricing table |
| `NEXT_PUBLIC_HMRC_SANDBOX` | development only | the HMRC sandbox filing screens (otherwise greyed out) |

On the runtime, `TEST_CONNECTIONS=demo` (the compose default) keeps PayPal's, TrueLayer's and eBay's sandboxes inside the
demo: a customer's own books are told the connection is not available. Live credentials are not affected.

Direct filing to HMRC is greyed out on `/vat`, `/self-employment` and `/property`. VAT and Income Tax switch separately: VAT
filing appears by itself once the relay runs in production with live filing on (§ 2); Income Tax also needs code.

Wording such as "coming soon", "beta" and "launching" is checked twice: `e2e/public-wording.spec.ts` reads every page of
the test build, and CI runs `node scripts/prelaunch-words.mjs out` on the production export. When a product claim changes,
change `public_kb.md` and the landing page (`apps/web/src/components/marketing/Landing.tsx`) too.

## 3b. Live price search (runtime)

Cheaper options and the shopping list compare prices from the user's own books. A live price search can add offers
from elsewhere; it is a provider interface in `services/runtime/app/price_search.py`, chosen by one variable on the
**runtime** service:

| Variable | Value |
|---|---|
| `PRICE_SEARCH_PROVIDER` | empty or `none` (the default): **off**; the app says "Live price search is off" and shows history only. `fake`: the deterministic test fake, which is refused (stays off) unless `ACCNOMOS_TEST_MODE=1`. Any other name is unknown in this version: off, with a warning in the runtime log |

**No real provider ships in this version.** To switch one on later: implement `PriceSearchProvider.search(query, specs)`
returning `Offer`s (supplier, title, unit price in pence, pack, URL, `retrieved_at`, `source`), register it in
`PROVIDERS` under a name, put any API key in the server's `.env` (never the repo), set
`PRICE_SEARCH_PROVIDER=<name>`, and `docker compose -f deploy/docker-compose.yml --env-file .env up -d runtime`. Code
does all the unit-price maths on the offers, keeps them apart from the history, and labels each with its source and
time; a provider that fails or takes over 8 s only loses its offers. Check the provider's terms allow showing its
prices this way, and add its host to whatever egress allow-list the server uses. `tests/test_prices.py` and
`tests/test_shopping.py` cover the switch and the fake.

## 3c. Plan payments: Stripe and PayPal (runtime)

Customers pay for their Accnomos plan through the business's own Stripe and PayPal accounts. Nothing is taken until
`PAYMENTS_PROVIDER` is set; keys go only into the server's `.env`, never into chat, email or the repository. The accounts
registry (Supabase) must be on first: without it there are no plans to sell.

The live keys have their own settings, `PLANS_STRIPE_SECRET_KEY` and `PLANS_PAYPAL_CLIENT_ID`, `PLANS_PAYPAL_CLIENT_SECRET`,
`PLANS_PAYPAL_BASE=https://api-m.paypal.com`, read only with `PAYMENTS_LIVE=1`. The shared `STRIPE_SECRET_KEY` and `PAYPAL_...`
settings keep their test values: the demo's invoice links use them and refuse live keys (`PAYPAL_DIRECT=1`).

**What the owner does**

1. Stripe, live mode: activate the account. Under Settings, Tax: turn on Stripe Tax, check the head office address, choose
   the preset tax code, and add the UK VAT registration. Without the registration Stripe adds no VAT
   (https://docs.stripe.com/tax/set-up).
2. Stripe, API keys: create a secret key. A restricted key (`rk_live_`) needs write access to Customers, Checkout Sessions,
   Customer portal, Coupons, Products, Prices, Subscriptions and Webhook Endpoints, and read access to Invoices and Charges.
3. PayPal, with a verified business account (https://developer.paypal.com/api/rest/production): Apps & Credentials, Live,
   create an app with Subscriptions on.
4. Save the keys in the server's `.env` with `set-payments.ps1` (kept with the server kit, not in this repository). It
   checks each with Stripe or PayPal first.

PayPal could also come through Stripe (https://docs.stripe.com/payments/paypal/activate). The owner chose to keep them separate
(22 Dec 2026): Stripe adds 0.2% + 10p to PayPal's own fee, and approving recurring payments can take five working days.

**What the setup script does.** On the server, in the folder with `.env`:

    uv run --all-packages --env-file .env python tools/plan_payments_setup.py stripe paypal --write .env [--live]

It makes the Stripe prices, webhook and customer portal settings, and PayPal's product, plans and webhook, then saves the ids and
the webhook secret in `.env`. It takes no money and turns nothing on. Without `--live` it uses the test keys. `.env` holds
one mode's ids at a time, so run it again when changing between test and live (going back to one already set up, add
`--new-webhook`).

**Switch on.** Try the whole path with test keys and the PayPal sandbox first (nothing has reached either from this code
yet: docs/HONESTY.md), with an account made for the trial: its Stripe customer exists only in test mode. Then run the script with
`--live`, set `PAYMENTS_LIVE=1` and `PAYMENTS_PROVIDER=stripe,paypal`, recreate the runtime container, and set the GitHub
repository variable `PAYMENTS_PROVIDER` to the same list so the pricing and privacy pages name both. Buy one plan with each,
check the account shows it, cancel and refund. `PAYMENTS_LIVE=1` also allows live accounts for invoice payment links (3a).

**Accountant referrals.** Run `supabase/migrations/0003_accountant_partners.sql` on the live database before deploying this
version of the runtime. Commission needs the webhooks' `invoice.paid` and `charge.refunded` events (Stripe) and sale events
(PayPal); the setup script registers them. Then add accountants in Admin, Accountants. Commission is paid by
hand (bank transfer, say) and recorded there.

A discount lasts the client's first 12 months. PayPal needs a second set of plans for that (`PAYPAL_PLAN_…_INTRO`): run the
setup script again after deploying this version. It keeps the plans that exist and adds the missing ones. Until then a
PayPal checkout with a code answers "Prices are not set up in PayPal yet".

**Missed payments.** From this version an account that is not paying is read-only for 30 days and then locked. For accounts
already in that state, the 30 days start when the migration runs.

After changing a price in Admin, Plans, run the script again with `--live --new-plans`: Admin moves only Stripe's price, not
PayPal's plans or the portal's list. VAT is added on top of the plan prices by both (PayPal: `PAYPAL_VAT_PERCENT`, 20): right only
while the business is VAT registered.

## 4. What must NOT change

- **No production value as a default anywhere in the repo**: not in `Settings` (`services/hmrc-relay/relay/settings.py`),
  `deploy/docker-compose.yml` or `.env.example`. Defaults stay sandbox, so a server with no `.env` can only reach the sandbox.
- **No secret in the repo or the image**: HMRC client secret and the Companies House key come from the server's
  environment only. The relay never reads a `.env` file itself.
- **No personal data in the repo or the image**: the early-adopter list lives only on the `runtime-data` volume
  (§ 6); `.gitignore` and `.dockerignore` exclude list files and exports.
- **The browser never holds the HMRC client secret**, and the runtime never calls HMRC directly: everything goes through
  the relay.
- **AI proposes, user approves, code calculates.** Going live changes where the relay sends requests, nothing else: the
  boxes are still calculated by code, nothing is filed without the declaration tick, and a VAT check or a Companies House
  match still only fills a form for the user to save.
- **One relay worker.** One-time OAuth state and the rate limit are in memory.
- **The demo stays a sandbox.** `DEMO_MODE` never touches a real OneDrive, mailbox or HMRC, and must not be given a
  way to: do not add a shared Microsoft account or refresh token for the demo; that is what the sandbox replaces.
  `DEMO_SECRET` is its own secret, never reused from `ACTIONS_SIGNING_KEY` or anything else.
- **Sandbox tests stay sandbox.** The test suites fake HMRC and Companies House; never point them at production.

## 5. Demo sandbox (runtime)

Anyone can use the whole app on the sample books without a Microsoft sign-in: *Try the demo — no
sign-in* on the signed-out Home and on Connect, or the demo guide at `/demo`. Each visitor gets their own copy of the
fictional Bramblewood Joinery Ltd books in the runtime's memory (`services/runtime/app/demo.py`); nothing is stored
about them and no Microsoft or HMRC account is involved. Off by default; production turns it on.

| Variable | Value |
|---|---|
| `DEMO_MODE` | `1` turns it on (anything else: off, and `/demo/*` does not exist) |
| `DEMO_SECRET` | 32+ random characters, e.g. `openssl rand -hex 32`, used only to sign demo session ids. Required: with `DEMO_MODE=1` and no (or a short) secret the runtime refuses to start. Changing it ends every demo session |
| `DEMO_MAX_SESSIONS` | 200: past it, the least recently used session goes |
| `DEMO_IDLE_TTL_S` | 7200 (2 h without a request ends a session; the banner promises "changes reset after 2 hours") |
| `DEMO_MAX_SESSION_BYTES` / `DEMO_MAX_SESSION_FILES` / `DEMO_MAX_FILE_BYTES` | 20 MB / 300 new files per session; 10 MB a file (413 past any of them) |
| `DEMO_MAX_TOTAL_BYTES` | 512 MB added across all sessions; past it the least recently used go |
| `DEMO_SESSIONS_PER_IP_PER_MIN` | 5 session starts (and resets) a minute per IP; `0` turns the limit off |
| `DEMO_GRAPH_PER_MIN` | 600 calls a minute per session to the browser's Graph look-alike (`/demo/graph/`), which is exempt from `RATE_LIMIT_PER_MIN` |
| `DEMO_SEED_TIMEOUT_S` | 600: how long a session start waits for the day's books to be seeded |

How it behaves:
- On its first `/health` request (the container healthcheck, within seconds of start) the runtime seeds the day's sample books once, in a background thread (the whole `tools/seed_demo.py`
  plan, planned for today, then six inbox documents read into Review). `GET /health` says `"demo": {"enabled": true,
  "ready": …}`. A session start before it is ready waits ("Preparing the sample books…"); every session after that is
  a copy taking microseconds. The books are re-seeded on the first session of a new day.
- AI: a demo uses the AI this server is configured with (`AI_MODE`, `OLLAMA_*`, `MODEL_API_*`, or `AI_PROVIDERS` once
  it lands), exactly as for a signed-in user. The six documents waiting in Review were pre-read by the seed; scanning
  the 19 still in `00 Inbox`, Ask and the planner call the server's model, at the owner's cost.
- Never real: mail is recorded, not sent ("Sent (demo — not actually sent)"); Companies House and VAT-number look-ups
  answer 403. Filing to HMRC is greyed out in the demo as it is for everyone; a build with `NEXT_PUBLIC_HMRC_SANDBOX=1`
  files the demo's return to HMRC's sandbox with a test user (docs/HMRC_SANDBOX_DEMO.md).
- The edge must let `/demo/graph/` uploads through at 11 MB (`deploy/nginx.conf` has the location) and `CORS_ORIGINS`
  must include the web origin as before (`X-Demo-Session` is in the allowed headers).
- One runtime process (as the image runs): sessions live in that process's memory. A restart ends every demo.
- The web app shows the *Try the demo* entries only when `/health` reports the demo on, so turning it off hides them.

## 6. Not tested live

Nothing here has run against HMRC production. The VAT check and the MTD calls have been run only against fakes in the
test suites; HMRC's sandbox has not been called from this branch (no sandbox credentials in the session that built it).
Companies House has been called only through a faked transport. See `docs/HONESTY.md`.

## 6. The closed waiting list (runtime, operator data)

People could leave their email before Accnomos opened. The list is closed: the forms and routes are gone, and new
customers start a free trial instead. The addresses already on it stay in one file until they are contacted and deleted.
It is the operator's marketing list, not anyone's books: the controller is Zaytuna Business Services Ltd. Lawful basis:
consent (UK GDPR Art. 6(1)(a); PECR reg. 22 for sole traders and personal addresses). What the privacy page promises is
binding: see [`/privacy`](../apps/web/src/app/privacy/page.tsx) and [`docs/SECURITY.md`](SECURITY.md) § The closed waiting list.

`EARLY_ACCESS_FILE` names the list, JSON lines. Default `/data/early-access.jsonl`, on the `runtime-data` volume
(`deploy/docker-compose.yml`), so it survives `up --build`.

**Owner tools** (no web admin; run on the server, inside the runtime container):

```sh
docker compose -f deploy/docker-compose.yml exec runtime python -m app.early_access count
docker compose -f deploy/docker-compose.yml exec -T runtime python -m app.early_access export --csv - > early-access.csv
docker compose -f deploy/docker-compose.yml exec runtime python -m app.early_access delete --email someone@example.co.uk
```

- `count`: people on the list (one per email).
- `export --csv FILE|-`: the current list, one row per email (newest details, first sign-up time, the consent text
  they ticked). `-` writes to stdout, as above, because the container's root filesystem is read-only. Cells starting
  `=`, `+`, `-` or `@` are prefixed with `'` so a spreadsheet does not run them. The CSV is personal data: keep it
  off shared drives and out of the repo (`.gitignore` covers `early-access*.csv`), and delete it after the mail-out.
- `delete --email`: **right to erasure and unsubscribe.** Removes every line for that address (the one rewrite of
  an otherwise append-only file). Do it within a month of the request (sooner is better); reply to confirm.
- `--file PATH` before the command reads another file (e.g. a backup).

**Rules for the list** (these are what the privacy page says; changing them means changing it first):

1. **One email**, from Accnomos / Zaytuna Business Services Ltd, saying who it is from, saying the app is open, with
   a working unsubscribe (a reply-to address you read, or a link). No newsletters, no other products, no
   sharing or selling the list. Anything more needs fresh consent.
2. **Unsubscribe = delete.** Anyone who asks (reply, email to admin@zaytunauk.co.uk) is removed with `delete --email`.
3. **Retention:** delete the whole list by the end of November 2027, except people who became customers
   (their account then has its own basis). `export` first if you need the converted ones, then
   `docker compose exec runtime rm /data/early-access.jsonl`.
4. **Bulk email provider:** if you use one for that email, it is your processor: use one with a UK GDPR data
   processing agreement, upload only the email column, and delete the upload afterwards. Name it on the privacy
   page before you upload.
5. **Backups** of the volume hold the list too: keep them encrypted and apply the same deletion date.

Each record holds the email, name (optional), business type, how they heard (optional), the consent wording they ticked,
the page and the time in UTC. No IP address is stored.

## 7. The AI provider chain (runtime)

**Production setting from 22 Dec 2026: `AI_PROVIDERS=spark,anthropic,gemini`** (owner's decision), once the web server
runs this version and the privacy page names both backups. Our own server's model answers first; `anthropic`, then `gemini`, only
when it is down, slow or full. To change the order, change that one line and restart the runtime. "Full" means
`SPARK_MAX_SESSIONS` calls are running: the next call goes to a backup, and waits for our own server only when no
backup answers. A call on the local-only route always waits.

**Second look (owner's rule, 22 Dec 2026; off until `AI_SECOND_LOOK=anthropic` is set).** When our own server has read a
document but the reading does not hold together, one backup reads the same document afresh. That is when: the totals, lines
or VAT do not add up; the VAT rate, VAT number or date looks wrong; no supplier name was read; the model says it is unsure;
our server's two readings differ; or its reply could not be used at all. A VAT number that is simply not printed, a foreign
currency and a duplicate do not count. The document passes only when two readings agree, otherwise it still "needs a look".
It covers receipts and invoices, not questions, voice, CIS or property documents. Documents then leave our server while it
is working normally, so the privacy page must say so first.

**11 Nov to 22 Dec 2026: `AI_PROVIDERS=spark,anthropic`.** Owner's decision: customer documents no
longer go to the hosted model's API (the live server's Contributor-tier hosted model is one its provider may train on). Every AI
call that names no backend of its own (no `X-AI-*` headers, or `X-AI-Mode: auto`) is read by the local open-weights model on our own
server first; only when it is down, times out or refuses does the same request go to Anthropic's Messages API
(`app/ai/anthropic.py`), under Anthropic's Commercial Terms (no training on customer content). Zero data retention is
not on by default for an Anthropic organisation (it is arranged with Anthropic's sales team); without it Anthropic
deletes API inputs and outputs within 30 days unless its usage policy or the law needs them longer. The X-AI-Route
choices keep the Anthropic backup last; local only never reaches it. A user who chose their own backend in Settings
(their local agent, or their own API key for the hosted model via `X-Meta-Api-Key`) gets exactly that backend, with no failover, as before.
The older `modal,meta,spark` order still works.
Code: `services/runtime/app/ai/providers.py` (the chain), `app/ai/chain.py` (failover, circuit breaker, call record),
`app/routes_ai.py` (`GET /ai/health`, `GET /ai/calls`, `POST /ai/warm`).

| Variable | Value |
|---|---|
| `AI_PROVIDERS` | ordered, comma-separated: `spark`, `anthropic`, `gemini`, `modal`, `meta`. Unset = no chain (the single `AI_MODE` default, as before) |
| `SPARK_LLM_BASE`, `SPARK_LLM_MODEL` | our own server's chat-completions model server (a `.../v1` URL) and its model (default `qwen4-35b-a3b`). Unset = the server at `OLLAMA_BASE`, as before |
| `SPARK_MAX_SESSIONS` | default `8`: calls at once before a backup takes the next one; `0` = no limit |
| `AI_SECOND_LOOK`, `AI_SECOND_LOOK_PER_DAY` | the provider that takes the second look (`anthropic`; default empty = off) and the most documents a day for the whole server (default `100`; counted in memory, so a restart starts it again: also set a spend limit on the provider's account) |
| `SPARK_PRIORITY`, `SPARK_MAX_TOKENS` | defaults `-10` (lower goes first; the server's own default is 0) and `8192` |
| `GEMINI_API_KEY`, `GEMINI_MODEL`, `GEMINI_BASE` | the second backup (default model `gemini-3.5-flash-lite`). No key = left out. Use a key from a project with billing: the provider's terms (23 March 2026) allow only paid services for apps offered in the UK, and on paid services it does not use the content to improve its products. Name the provider on the privacy page first |
| `ANTHROPIC_API_KEY` | the Anthropic provider's key (server environment only; sent only as `x-api-key`). No key = Anthropic left out |
| `ANTHROPIC_WORKSPACE_ID` | only for a key that is not scoped to one workspace, which is otherwise refused with HTTP 400: the workspace its calls and spend count towards |
| `ANTHROPIC_MODEL` | default `claude-haiku-5-5` (the cheap vision model; checked on `platform.claude.com` 11 Nov 2026) |
| `ANTHROPIC_VERIFY_MODEL` | the Verifier's model when it reads on Anthropic; default `ANTHROPIC_MODEL` |
| `ANTHROPIC_BASE`, `ANTHROPIC_VERSION`, `ANTHROPIC_MAX_TOKENS` | defaults `https://api.anthropic.com/v1`, `2026-10-21` (the `anthropic-version` header), `4096` |
| `VERIFIER_PROVIDER` | who reads second: `chain` (default, the chain's order: documents stay on our server while it is up, but the reader and the Verifier are usually the same model), `anthropic` (a different model, but every document goes to Anthropic and costs a call: update the privacy page first), `spark` |
| `STT_PROVIDER`, `STT_BASE` | voice: `local` (default) = the Spark's spark-voice service, `POST {STT_BASE}/v1/audio/transcriptions`, `STT_BASE` default `http://host.docker.internal:8890`, model from `GET {STT_BASE}/v1/models`; `meta` = the speech-to-text model first (sends recordings to the hosted model's provider). `STT_BASE=off` = no voice |
| `SAM_CROP` | keep `0`: the receipt-crop image model runs on the hosted model's API, so every photo would go to the hosted model's provider |
| `MODAL_GLIMMER_URL` | the URL `modal deploy tools/modal_glimmer.py` prints, `https://<workspace>--accnomos-glimmer-serve.<region>.modal.run`. Unset = the hosted GPU left out of the chain |
| `MODAL_MODEL` | default `muse-glimmer:30b` |
| `MODAL_PROXY_TOKEN_ID`, `MODAL_PROXY_TOKEN_SECRET` | A hosted GPU proxy-auth token, sent as `Modal-Key` / `Modal-Secret`; needed when the endpoint was deployed with `MODAL_PROXY_AUTH=1` (recommended). Secrets: server environment only |
| `META_API_KEY`, `MODEL_API_BASE`, `MODEL_API_MODEL` | the hosted model's API provider (defaults `https://api.meta.ai/v1`, `muse-spark-1.3`). No key = the hosted model left out |
| `OLLAMA_BASE`, `OLLAMA_MODEL` | our own server (defaults `http://localhost:11434`, `muse-glimmer:30b`) |
| `<NAME>_CONNECT_S`, `<NAME>_FIRST_TOKEN_S`, `<NAME>_REQUEST_S` | per provider (`MODAL`, `META`, `SPARK`, `ANTHROPIC`, `GEMINI`), seconds: connect; the longest wait for a reply to start; the longest one attempt may take. Defaults hosted GPU 10 / 150 / 240 (a cold start is 60-120 s), the hosted model's API 10 / 90 / 120, Spark 5 / 180 / 200, `anthropic` and `gemini` 10 / 90 / 120 |
| `AI_BREAKER_FAILURES`, `AI_BREAKER_COOLDOWN_S` | circuit breaker: after this many failures in a row a provider is skipped for this long (defaults 3 and 120) |
| `AI_HEALTH_PROBE_MODAL` | `1` = `/ai/health` probes the hosted GPU for real. Off by default: a probe would start a paid GPU container |
| `BASETEN_API_KEY` | unchanged: with the chain, the Verifier tries the open-weights verifier model (hosted open weights) first, then the chain |

Failover happens on a timeout, a connection error, HTTP 5xx, 402 or 429 (billing, rate limit), and 401/403/404/408
(that provider's own credentials, model or gateway), and on a 400 whose message is about the key, workspace, credit
balance or billing; never on any other 4xx (our own bad request) or on a reply that does
not parse (Anthropic's 529 "overloaded" is a 5xx). A streamed Ask answer fails over only before its first token.
Voice transcription has its own chain (`app/ai/stt.py`): our own server's speech-to-text by default (`STT_PROVIDER=local`,
`STT_BASE`, or a full `SPARK_WHISPER_URL`; `SPARK_WHISPER_MODEL`, `SPARK_WHISPER_KEY`, `WHISPER_STT_TIMEOUT_S`), the hosted speech-to-text model
only with `STT_PROVIDER=meta` (or `STT_PROVIDERS`) or a user's own API key for the hosted model (`MUSE_STT_TIMEOUT_S`).

Hosted GPU side (deploy-time options of `tools/modal_glimmer.py`): deploy with `MODAL_PROXY_AUTH=1`, so a stranger who learns
the URL gets a 401 before any GPU starts. `MODAL_KEEP_WARM=08:00-18:00` keeps one container up in that window (about
$2.00/h: the cloud GPU is $0.000542/s = $1.95/h on the GPU host's pricing page, checked 28 Oct 2026, plus a few cents of CPU and
memory); without it the web app's `POST /ai/warm` (sent when someone signed in opens Home or Review without their own AI)
starts a cold container while they look at the page.

`/health` shows the chain and which providers are configured (names and models, never keys or URLs).
