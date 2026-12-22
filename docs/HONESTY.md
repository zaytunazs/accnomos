# Honesty: every known gap

A flat list, grouped by area, from the code on `main` and the "What remains" section of every `docs/reviews/*/REVIEW.md`
(duplicates merged). Severity-ordered tables are in `docs/REMAINING.md`; what each feature does and how it is tested is the
README table. The live site and API were checked on 4 Nov 2026 (`docs/reviews/final-audit-4nov/REPORT.md`, `evals/runs/live_checks_2026-11-04/report.md`).

Gates 4 Nov 2026 (`main` at `8debc2e9`, every CI job green on GitHub): `pytest --collect-only` gives runtime 2789, ledger 101, connectors 67, evals 383, relay 181; web e2e about 300 tests in 84 spec files; Flutter about 470 tests (counted from the spec files; `flutter analyze` and `flutter test` run in CI on every push). Older rows below quote the 28 Oct gates (runtime 1260, evals 258, relay 119, e2e 208, Flutter 248). On Windows, set `PYTHONUTF8=1` first: four source-scanning test files read UTF-8 with the cp1252 default otherwise.
`pnpm run build` and `npx eslint src` pass in `apps/web`; `pnpm run e2e` passes whole (208 tests) with `E2E_PYTHON` pointed at the
project venv (no `python3` on this machine's PATH). `ruff` has not been run.

## What is real, and what is not

- **Real runs** are the maintainers' own, on 26–27 Oct: Microsoft sign-in on a personal account, folder creation, upload → scan →
  the local open-weights model on our own server → approve → ledger event → VAT boxes. No log is committed. The committed evidence is the eval reports in `evals/`.
  **Run live with a committed record (4 Nov 2026):** the hosted-model paths on the public server in a demo session (Ask typed and spoken, the Home summary, the goals note, a scan: `evals/runs/live_checks_2026-11-04/report.md`), the receipt-crop image model on 20 synthetic scenes (`evals/runs/sam_crop_live/report.md`), the demo's VAT return to HMRC's sandbox (`docs/HMRC_SANDBOX_DEMO.md`) and the demo's bank feed against TrueLayer's sandbox (`docs/BANK_FEED_SANDBOX_DEMO.md`); the Android app on the owner's own phone and the emulator.
- Everything else is **tested on fakes** (in-memory OneDrive, mailbox, calendar and address book; stubbed model; mocked HMRC and the hosted model's API).
- **Demo data is synthetic**: Bramblewood Joinery Ltd, the receipts, bank CSVs and the gold set are generated. Signed out, Home, Review, Ask, VAT return and Files show static mock-ups under a "SAMPLE — FICTIONAL COMPANY" banner (`DemoBanner.tsx`); other pages label their own sample fallbacks. Once signed in the banner is hidden. In the demo sandbox (*Try the demo — no sign-in*) every page instead carries "SAMPLE — FICTIONAL COMPANY · Demo sandbox with sample data" (`DemoBar.tsx`) over the live app on a per-visitor copy of the seeded books.
- **Evals are synthetic renderings**, so real phone photos will score lower. Extraction: 200 documents, every field right on 85 % clean / 80 % messy for the local open-weights model and 91 % / 93 % for the open-weights verifier model (hosted), all with repairs, re-read and Verifier on (27 Oct; the earlier local open-weights model run without them scored 88 % messy, and the 60-document run 73 %). Verifier: 20 documents, 0 extra catches, 1 false alarm. The AI judge agrees with the code score on only 79/200 documents (it grades line wording and category, which the code does not); the code score is the headline.
- **Repairs and the re-read are now measured live (27 Oct), together with the Verifier:** all fields 85 % clean / 80 % messy for the local open-weights model, 91 % / 93 % for the open-weights verifier model (hosted), side 100 %; status falls from 98 % to 83–97 % with the Verifier on because its false alarms send right readings to *Needs a look* (`docs/AI_MODELS.md`). The local open-weights model's messy score is below the earlier 88 % run without them, mostly through status. Earlier note, kept for the record and superseded by the sentence above: **repairs and the re-read were not measured live.** Code now repairs VAT-inclusive totals and doubled quantities before the checks (the card says "Figures repaired by code from the receipt's own arithmetic") and re-reads unsure or non-adding documents once at higher resolution. At the time neither had had a live 200-document run. A replay of the stored readings through the repairs (`evals/harness/replay.py`, no model, so it cannot measure the re-read) gives all fields 88 % → 91 % and net 93 % → 97 %, but false passes 9 → 11: two receipts with no VAT number and no VAT, which the eval expects in *Needs a look*, used to fail only on bad arithmetic and now pass.
- **A missing VAT number with no VAT is now flagged only for suppliers the books don't know (owner's rule, 27 Oct).** Over £250, no VAT, no VAT number, unknown supplier: *Needs a look* with "Is &lt;supplier&gt; VAT-registered?"; ticking "isn't VAT-registered" on Approve records it in `contacts.json`, and a VAT number seen on an approved receipt records "registered", so later receipts are decided without asking. On perfect readings of the 200 gold documents false passes go 6 → 2 (`evals/runs/supplier_vat_replay/report.md`). **The replay of the stored the local open-weights model readings was not re-run** (the records were not in that checkout): the check only adds fails when the books are empty, so the 11 cannot rise except through gold 176/184, whose expectation moved to *Needs a look* (overseas SaaS suppliers over £250; the reading has no address, so code can't tell they are overseas, and the user is asked once per supplier). The two remaining false passes, 038 and 060, are under £250 with no VAT, which the rule passes and the older gold rule does not. Supplier lookup at scan time reads the saved `contacts.json` only: a supplier whose VAT number is in the ledger but who was never saved (approved before this change, Contacts never refreshed) counts as unknown until *Refresh from books*. Whether the business is VAT-registered is a new setting in the invoice profile (default yes; a VAT number always means yes).
- **Feature evals use the same synthetic data**, built from the gold documents rather than real exports or mailboxes: bank matching precision 83/83, recall 83/106; Outlook intake 12/17 documents kept, 11/11 decoys dropped; Ask numbers exact 32/32 for both the local open-weights model and a second open-weight model (28/32 and 31/32 before the routed facts pack). Each has its report under `evals/runs/` and one command to reproduce it. The triage expectation was written for the run, not taken from the fixtures.
- Everything was written during the build period with coding assistants (coding assistants and other AI tools); every merge was reviewed (`docs/reviews/`). The owner's own AI server and its local model runtime predates the event.
- **Runtime speed numbers are on fakes with simulated latency.** `evals/harness/bench_runtime.py` seeds the full demo book onto an in-memory OneDrive and sleeps 120 ms per `list`/`read` to stand in for a Graph round trip. The before/after table in `evals/runs/bench_runtime/report.md` compares code paths (repeated reads, parallelism, caching), not the network: real OneDrive latency varies, and the seed's book is one size. Re-run with `--mode before` / `--mode after` to reproduce it.

## HMRC

- **Sandbox only.** The relay defaults to `test-api.service.hmrc.gov.uk`; no production credentials, no real filing.
- **Company and VAT look-ups are built and tested on fakes only.** Companies House (search, profile) and HMRC's Check a UK VAT number v2.0 (through the relay) have never been called for real from this code: the session that built them had no Companies House key and no HMRC sandbox credentials. The VAT check is sandbox-only like everything HMRC (answers say "(HMRC sandbox)"); untested live. HMRC's own sandbox test numbers (e.g. 553557881) fail the mod-97 check, so the checksum is shown as information and never blocks a check. Whether HMRC expects fraud-prevention headers on this application-restricted API was not verified; the relay sends none there. Switching to production is environment-only and written down in `docs/PRODUCTION.md`, not done.
- The browser flow (connect → obligations → declaration → submit → receipt in `06 VAT returns/`) was run end to end against HMRC's sandbox once, on 4 Nov 2026, from a script that made the demo's exact calls through the public relay and drove HMRC's real sandbox sign-in pages (`docs/HMRC_SANDBOX_DEMO.md`: a sandbox receipt with its form bundle number); the live site's card made a test user in the 4 Nov audit. A signed-in user's own `/vat` card has not been run end to end by hand. Relay tests mock HMRC.
- **The runtime holds no HMRC token, so it learns obligations second-hand.** When connected, the web app fetches HMRC's obligations through the relay and posts them to `POST /books/vat/obligations` (stored in `_System/vat/obligations.json`). `/books/vat/periods` and `/books/vat` then mark a period submitted when HMRC says fulfilled (source `hmrc`, with HMRC's period key, due date and received date) or when our own receipt exists (source `accnomos`); a fulfilled period cannot be submitted again from the web. Dates that match none of our periods warn in plain English (our stagger differs from HMRC's). Until the web app has fetched the list, a return filed elsewhere still shows as open — and the whole round trip is **sandbox-only**: run once against HMRC's sandbox from the demo's call sequence on 4 Nov 2026 (`docs/HMRC_SANDBOX_DEMO.md`), not from a signed-in user's books (built and type-checked against a faked relay; relay tests mock HMRC).
- The runtime's own period key (`26A4` style, saved as `calculated_for`) is still a placeholder; HMRC's key is used on `/books/vat` and `/books/vat/periods` when its dates match, and submission uses HMRC's key. For monthly returns all three months of a quarter get the same placeholder.
- **Self-employment (MTD Income Tax) is sandbox only and has never been run against HMRC.** The relay routes (`services/hmrc-relay/relay/itsa.py`), the runtime figures (`services/runtime/app/itsa.py`) and the `/self-employment` page were built and tested on 28 Oct 2026 against fakes that answer with HMRC's own published example payloads; no call was made to HMRC's sandbox (or production) from this machine, and no sandbox credentials were present. Against HMRC production every Income Tax route answers 403, whatever `HMRC_ENV` says (since 11 Nov 2026 `RELAY_ITSA_PRODUCTION` is no longer honoured); the page offers the "File it yourself" quarterly figures and SA103S/SA103F pages instead. HMRC has also stopped taking production credential requests for new 2026–27 quarterly-update products (warning on the Individual Calculations page, 28 Oct 2026). On 15 September 2026 HMRC's Making Tax Digital for Income Tax developer guide added a warning that it is no longer accepting production credential requests for new 2026-27 quarterly-update products (https://developer.service.hmrc.gov.uk/guides/income-tax-mtd-end-to-end-service-guide/): the market window has closed. VAT (MTD) is a separate API and unaffected. So live Income Tax filing from Accnomos cannot start before the 2027-28 year; live VAT filing needs a separate HMRC production application. (Noted 1 Nov 2026.)
- **Cash basis by default; built and tested on fakes only.** Self-employment figures use the accounting basis in Settings: cash (HMRC's default for sole traders from 6 April 2024, gov.uk/simpler-income-tax-cash-basis, checked 28 Oct 2026 through a fetcher because gov.uk is blocked on the build machine) or traditional. Cash figures are *derived* from the ledger and the payment allocations (`app/cash_basis.py`); switching basis never changes an entry. Limits: one basis per set of books (HMRC allows one per business); HMRC's own record of the method (Business Details 2.0 Accounting Type) is not read or updated, so the user must keep it the same; no transitional adjustments on a switch; VAT is always excluded (gov.uk allows either, consistently); an overpayment not applied to an invoice is listed, not counted; a bad debt written off and depreciation are not counted on the cash basis; equipment (asset accounts 0xxx) goes in box 30 by Accnomos's choice, and cars, land, buildings and intangibles are recognised only by the asset account's *name*, so a car posted to "0050 Motor vehicles" would be claimed as an expense (the page warns to check). Payroll journals and other adjustments count on their own dates on both bases (wages when paid is not modelled). The P&L's cash option leaves out assets bought, which the self-employment summary claims.
- **Receipts saved in the same second share a file name** (`update-to-{end}-{yyyymmddThhmmssZ}.json`), so the second overwrites the first; the index keeps both entries. Found while testing the cash basis; not fixed here.
- **Account-to-box mapping is by account code and a few name words** (`app/itsa.py`: entertainment, depreciation, subcontractors, bad debts, interest, repairs). There is no private-use split: disallowable means client entertainment and depreciation in full, plus accounts named "disallowable", "private" or "personal". Consolidated expenses (turnover under £90,000) are accepted by the relay but never produced; Accnomos always itemises. Other tax taken off trading income, CIS deductions, annual adjustments, allowances, losses and the end-of-period statement are not sent.
- **Tax and NI shown on the page are HMRC's, copied from its calculation response, never Accnomos's.** If HMRC leaves a figure out the page shows a dash. The calculation summary picks fields from Individual Calculations 8.0 by name; a version change could move them.
- Final declaration: built (HMRC's declaration text word for word, checked in relay, runtime and web by a test) but only exercised against a fake. The page does not check that every quarterly update and the annual submission are in before offering it; HMRC does.
- `GET /books/vat` accepts `?today=`, so a client can move "current" and with it `can_submit`; the web gate is advisory and HMRC decides what can be filed.
- **VAT schemes (flat rate, cash accounting, annual accounting) are worked out by code and tested only on fakes and HMRC's
  own worked examples** (`claude/vat-schemes`, rules read on gov.uk 28 Oct 2026; `docs/reviews/vat-schemes/REVIEW.md`).
  No return under a scheme has been filed, even in HMRC's sandbox, and no accountant has checked a real set of books
  under one. What is not done: the flat rate's retailer's turnover method, stock adjustments on leaving the flat rate
  (Notice 733 §12.8-12.9), flat rate bad debt relief (§14), capital goods sold later (§15.9), reverse charge and import
  VAT outside the flat rate (§6.4-6.5), and partial exemption. The 30-day "forward look" test for leaving the flat
  rate cannot be checked from past books and is shown as a reminder. Cash accounting: documents are taxed on the
  payments the app knows about (recorded payments, matched bank lines, credits applied); cheques, card vouchers and
  part exchange dates (Notice 731 §4.4, §5.9) are not told apart, a refund of an overpayment does not undo VAT
  already accounted for, and an undone (reversed) invoice that was partly paid in an earlier, already submitted
  period is dropped from the scheme rather than corrected. Capital goods for the flat rate are only those the user
  ticks in Settings; "relevant goods" for the limited cost test are guessed from account codes (5000 Materials,
  7200 Utilities, 7500 Office supplies) unless the business lists its own. Annual accounting instalments are
  worked out from the figure the user copies from HMRC's letter (rounded down to £5, HMRC internal manual
  VATAAS4100); HMRC's letter is what counts. The annual period's start must be a start of the saved VAT quarters,
  and the quarters after leaving must line up with the saved stagger. The eligibility tests use the last 12 months
  of sales in the books unless the user gives an estimate; capital asset sales are not told apart.
- No fuel scale-charge calculation.
- The runtime's "today" is the **London date** (`books.today()`, Europe/London via `zoneinfo` + `tzdata`): `GET /audit` `from`/`to` filter by London day too. Both clients send `today` to the dashboard, so this mostly affects direct API callers and chat actions.

## Receipts, review and the ledger

- **No separate LLM Reviewer.** The card's "why" line is composed by code ("Checker, code"). Models write words only in *Ask*, inbox triage, reminder drafts and the planner rationale, each checked by code. The signed-out mock-up on `/vat` has a "Reviewer's note (the hosted model)"; it is labelled sample but no such reviewer runs.
- Extraction on the hosted model is measured on synthetic documents only (Contributor tier, the live server's model until 11 Nov 2026: 95 % clean, 96 % messy, `evals/runs/spark13_200`, `spark13_messy_200`); the standard tier, which a user's own key asks for, has not been run in an eval.
- **Ledger files are not tamper-evident** (no signatures, no hash chain). An undo is a reversing entry dated like the original — unless that VAT period was already submitted, when the correction is dated today and lands in the current, open period instead (the undo response carries `dated_today`, `reason` and both period labels; `test_undo_submitted.py`).
- `/books/vat` entry counts put a reversal against the box it reverses, and the page header says how many of the period's entries are undone (e.g. "3 entries, 1 undone").
- **No real HEIC from a phone has been read, and no real supplier PDF.** HEIC → JPEG (`pillow-heif` 1.8.1) and PDF
  reading (`pypdfium2` 5.14.0, locked in `uv.lock`) are tested with the real libraries, but only on files the tests make
  (a HEIC written by `pillow-heif`, PDFs written by `fpdf2`). The Docker image has not been built with them.
- A multi-page PDF is read from page 1 only (a total printed only on page 2 is missed); a scanner batch of several
  receipts in one PDF is read as one document and not split.
- Receipts in an email body are found by a code rule tested on six fictional emails, not on real Uber, Amazon or SaaS
  mail, nor on Graph's HTML-to-text conversion of them.
- **Background scan jobs** (`app/scan_jobs.py`, docs/INBOX.md) are tested with a slow fake model, fake storage, the
  test-mode stub AI and the demo sandbox in Playwright; one scan ran on the live server in a demo session on 4 Nov
  2026 (type by the hosted model in 6 s, reading in 12 s, `evals/runs/live_checks_2026-11-04/report.md`), but not
  against a real OneDrive or a real Graph token that expires mid-job. The time limits (45 s for the type, 180 s a
  document, 90 s an AI call) are judgement, not measured on the live chain. The document-type classifier
  (`app/ai/classify.py`) is measured on synthetic documents only (96.5 % of 434, `evals/runs/classify`): its accuracy
  on real receipts, bills and statements is unknown, which is why the user always confirms the type. A job lives in one runtime process; with more than one worker, polls could
  reach a worker that does not run it (the job file in the books still answers, but a restart reads as interrupted).
  The Android scan screen and its widget tests (`test/scan_jobs_test.dart`) were written without a Flutter SDK in the
  session and have not been run.
- `POST /books/approve/{id}` is kept as an alias for web builds deployed before the integration review; remove it after the next deploy.
- `POST /reports/export` saves one spreadsheet in `07 Reports/` from the web and from Android More → Reports (a same-day file of the same name gets ` (2)`; it never posts), but only fake storage has been written in tests. The folder names now have one source (`services/runtime/app/paths.py`); existing users' old-named folders are renamed once on first contact (`app/layout.py`), which has only been tested on fake storage, not on a real OneDrive.
- `services/runtime/tests/test_integration.py` holds the runtime to the documented folder layout only for the features its scenario exercises (not invoicing, payroll, planner, to-dos, action audit).

## Models

- **Since 11 Nov 2026 the live chain is `AI_PROVIDERS=spark,anthropic`, and the Anthropic backup is tested on fake transports only.** Owner's decision: customer documents no longer go to the hosted model's API (the live server's Contributor-tier hosted model is one its provider may train on). The local open-weights model on our own server answers first; Anthropic's Messages API (`ANTHROPIC_MODEL`, default `claude-haiku-5-5`) only when the Spark is down, times out or refuses (`app/ai/anthropic.py`). The translation from our chat-completions bodies (system prompt, base64 image blocks, PDF document blocks, `output_config.format` structured outputs, `output_config.effort`, the `anthropic-version: 2026-10-21` header) follows `platform.claude.com` as read on 11 Nov 2026; every test fakes the HTTP and no live Anthropic call has been made from this repo. Not measured: Anthropic's reading accuracy on our gold documents, its latency, or what a backup call costs. A Spark reply that comes back but does not parse is not sent on to Anthropic (only under the local-first route); the reader's own repairs handle it. Structured outputs refuse some JSON Schema keywords: they are removed before sending, and a schema the API still refuses (HTTP 400) is sent once more with the schema in the system prompt. Zero data retention is not on by default for an Anthropic organisation and is not arranged: Anthropic deletes API inputs and outputs within 30 days unless its usage policy or the law needs them longer. Its Commercial Terms say it may not train models on customer content. The live server set `AI_PROVIDERS=spark` and `SAM_CROP=0` as a stop-gap before this change; the backup needs `ANTHROPIC_API_KEY` on the server.
- **The Verifier still follows the chain by default (`VERIFIER_PROVIDER=chain`), so with the local open-weights model reading it is usually the local open-weights model checking the local open-weights model.** `VERIFIER_PROVIDER=anthropic` makes the second reading a different model (`ANTHROPIC_VERIFY_MODEL`, else `ANTHROPIC_MODEL`), but then every document goes to Anthropic and costs a call, which the privacy page would have to say; it is off for that reason. `VERIFIER_PROVIDER=spark` puts our own server first.
- **Provider chain (`AI_PROVIDERS=modal,meta,spark`) is tested on fake transports only.** Failover order, the circuit breaker, no failover on our own 4xx, the user's own key staying single, the record of who served each result, `/ai/health` and `/ai/warm` are unit-tested with `httpx.MockTransport`; the e2e suite runs the chain with every provider pointed at the stub AI. Live calls through the chain on the public server are recorded in `evals/runs/live_checks_2026-11-04/report.md` (the hosted model's API and the Spark; the hosted GPU is not deployed). Not measured: the hosted GPU cold start inside the runtime (the 60-120 s figure is from the eval runs on a hosted GPU), and whether 150 s covers it under load.
- **The hosted model was the live server's first provider until 11 Nov 2026 and is measured on synthetic documents only** (4 Nov 2026, Contributor mode, with repairs, re-read and a same-model Verifier: 95 % clean, 96 % messy, 200 documents each, `evals/runs/spark13_200`, `spark13_messy_200`). A same-model Verifier is less independent. Its other jobs (Ask, voice Ask, Home summary, goals note, a scan) ran live on the live server on 4 Nov 2026 but were not scored (`evals/runs/live_checks_2026-11-04/report.md`); CIS, property, bank coding, triage and reminders are not measured on it.
- **A document read by the hosted GPU and verified by the hosted GPU is the local open-weights model checking the local open-weights model** (same model, different prompt) unless the owner sets `BASETEN_API_KEY`, in which case the open-weights verifier model verifies first.
- **The chain sends documents to a third party the user did not pick when the Spark cannot answer.** With the live chain (`spark,anthropic`) a request with no AI choice goes to Anthropic only after our own server failed; the X-AI-Route choices keep the backup last, and local only never reaches it. With the older `modal,meta,spark` order it went to the hosted GPU or the hosted model's API first. Inbox triage still uses only a backend the user chose (`routes_mail.chosen_ai`).
- **The hosted GPU health line is a guess unless `AI_HEALTH_PROBE_MODAL=1`:** "warm" means a call succeeded in the last 5 minutes, "idle" means none did; probing for real would start a paid GPU container each minute someone has `/models` open.
- **`/ai/calls` is shared across all users of one runtime** (provider, model, task, latency only; no content, no user id) and lives in memory: a restart or a second worker shows a different list. The circuit breaker is per process too.
- **`MODAL_KEEP_WARM` is untested:** it uses the GPU host's documented `Function.autoscaler.update(min_containers=...)` from two scheduled functions; it has not been deployed. The price ($1.95/h for the cloud GPU) is the GPU host's list price on 28 Oct 2026, not a measured bill.
- **Verifier needs a hosted-verifier key.** The open-weights verifier model runs only in key mode and only if the server owner sets `BASETEN_API_KEY`; the demo deployment now sets one. Without one, key mode verifies with the request's model (the standard hosted model by default) and local mode with the local open-weights model. The server has a hosted-verifier key since 27 Oct 2026, and a real call through `ai/verify.py` read a gold receipt correctly in 7 s; the eval over the 200 gold receipts has landed: all fields right 91 % clean (`evals/runs/spark_open_200`) and 93 % messy (`evals/runs/spark_open_messy_200`), about 13 s per document. No real hosted-model verifier call has been made. The open-weights verifier model's id (`VERIFIER_MODEL`) is the one the host's `/v1/models` lists (checked 27 Oct 2026).
- The verifier's catch rate is small and measured on synthetic documents only: over 200 clean plus 200 messy documents the open-weights verifier model caught 1 wrong reading, missed 6 (both readings agreed on a wrong figure) and raised 11 false alarms; the local open-weights model checking the local open-weights model caught 8, missed 4 and raised 44 (`docs/AI_MODELS.md`). The first run, the local open-weights model checking the local open-weights model on 20 documents, had 0 extra catches. Mixed-rate receipts give false alarms (it reads the standard-rated subtotal as net); the prompt needs a mixed-rate hint. All six fields are decisive, which is stricter than the original brief.
- The card cannot adopt the second reading: on a disagreement the user can approve the first reading or reject.
- **The image model's receipt crop runs only with `SAM_CROP=1`, which is off again since 11 Nov 2026**: the receipt-crop image model runs on the hosted model's API, so every photo would go to the hosted model's provider. The code crop does the work; the Anthropic backup never runs the receipt-crop image model. (It was set on the live server on 4 Nov 2026.) Its wire format now follows the provider's documentation and was checked live: on 20 synthetic scenes it returned a box every time (mean IoU 0.90 against 0.88 for the code crop, median 1.5 s a call), but the hosted model read 19 of 20 right after the model crop, the code crop and no crop alike, so there is no measured reading gain; real phone photos are untested (`evals/runs/sam_crop_live/report.md`). It costs one or two extra hosted-model calls per photo and about 1.5 s; it is skipped under the local-first and local-only routes. Only the box is used, not the mask. No separate crop chip: the crop note is appended to the card's verifier line.
- **The speech-to-text model is used live** (from the Android app on the owner's phone on 4 Nov 2026, and in `evals/runs/live_checks_2026-11-04` with two synthetic-speech clips, where `/ask/transcribe` doubled one word in one clip) **but not from CI.** The one-shot request (`POST /asr/transcribe`, multipart `request` JSON with `mode`, `model`, `audioEncoding`, `languageBias`, `keywords`; reply field `transcript`) follows the provider's own published examples (commit 0a99b98, read 29 Oct 2026), because the provider's documentation site is not reachable from our build sandbox; every test fakes the HTTP. That `languageBias: ["english"]` is the accepted value is taken from the cookbook's example only. Pricing (USD 3.00 per 1,000 minutes) is from third-party listings, not a provider page. No live mic run in Chrome/Edge, Firefox or Safari/iOS; on Android only the owner's own phone. The product uses no text-to-speech model: the hands-free assistant reads answers aloud with the device's own built-in voice (browser speech synthesis on the web, Android text-to-speech on the phone), never an AI model or a third-party service; tested on the web with a faked mic and speech engine, and on the Android emulator, whose mic is silent, so spoken read-back on a real phone is not yet tested.
- **Since 11 Nov 2026 voice is transcribed on our own server by default (`STT_PROVIDER=local`), and that path is unproven live.** `app/ai/stt.py` sends the recording to the Spark's speech-to-text service (`POST {STT_BASE}/v1/audio/transcriptions`, `STT_BASE` default `http://host.docker.internal:8890`, the model the service lists at `GET /v1/models` unless `SPARK_WHISPER_MODEL` is set), tested on faked HTTP only. The speech-to-text model is used only with `STT_PROVIDER=meta` or a user's own API key for the hosted model. There was no local speech-to-text model path in the code before 29 Oct; it is a client for a standard-API `/audio/transcriptions` server (`SPARK_WHISPER_URL` or `STT_BASE`). Whether the Spark serves one, and with which model id, is the owner's to set up and check. No WER, number accuracy or latency figure exists for either provider until `tools/spark_queue.sh --only stt` runs on the Spark; its 20 accounting clips are synthetic an open-source voice model speech, so they will flatter both.
- **Voice provenance stops at a follow-up question.** A spoken request that ends in a clarification ("Which week were the hours?") shows who heard it, but the card made after the typed or tapped answer does not carry `transcribed_by`; asked again by voice, it does.
- In key mode with no `X-Meta-Api-Key` header, `AiConfig` falls back to the server's `META_API_KEY`, so typed and voice Ask would run on the operator's key. **Voice now uses the server's `META_API_KEY` in local mode too** (the speech-to-text model first, by design): leave it unset on a public server whose operator does not want to pay for strangers' audio.
- **"On my own machine" means the machine running the runtime.** Our demo runtime and the local model server are on our own server; a user's laptop is not reachable from `api.accnomos.com`.
- Harness gold issues: `015_zero` (VAT number not printed); `038` and `060` (`no_vat_number`, under £250, £0 VAT) still expected to need a look, which the owner's rule does not do.
- A bad `X-AI-*` configuration makes inbox triage silently run without a model ("No AI is set up") instead of naming the setting.
- The planner's rationale model sees calendar event subjects as well as job names, and with no `X-AI-*` headers `/plan/day` falls back to the server's default model (`AI_MODE`, or `META_API_KEY` in key mode), not only the user's own (`routes_plan.optional_ai`).

- **The public `/ai-models` page is a summary written from the code, not a live readout.** Jobs, screens, call
  order and checks were read from `services/runtime/app/ai/*.py` and the callers on 29 Oct 2026 and are typed into
  `apps/web/src/lib/ai-models-page.ts`; only the figures are read from `evals/runs/*` at build time (the run dates of
  the extraction, Ask, Autopilot and triage runs are their commit dates, typed in). A new AI call site will not appear
  there until someone adds it. On that page the hosted model, the speech-to-text model, the image model that crops receipts and bank-line coding
  said "Not measured yet" when the page was built; the hosted model, the speech-to-text model, the receipt-crop image model and bank coding now show figures from their committed runs (`evals/runs/spark13_200`, `stt`, `sam_crop_live`, `bank_ai`). Inbox triage uses only a backend the user chose, not the server
  chain, which the page does not spell out per job.

- **Live order and Contributor mode (owner, 29 Oct 2026).** The live server ran `AI_PROVIDERS=meta,spark` until 11 Nov 2026:
  the hosted model on the hosted model's API first, the local open-weights model on the owner's server last; the hosted GPU is supported by the code but not
  deployed. The hosted model, the model answering most live calls, is measured as a reader (95 % clean, 96 % messy, 4 Nov, above) and on the document-type step; its other jobs ran live but are not scored; the rest of the figures on `/ai-models` are the local open-weights model's, the open-weights verifier model's, the speech-to-text model's and the receipt-crop image model's. **The live server uses Contributor mode**
  (the Contributor-tier `MODEL_API_MODEL`) for the demo and testers: the provider may use the content sent to it to
  improve its models. The demo's books are fictional sample data, but a tester who signs in with their own books sends
  their own documents and questions there too. The owner will switch the server to the standard tier before
  real customers; nothing in the code enforces that, it is a server setting. A user's own key in key mode asks for
  the standard tier, but a key-mode request without its own key falls back to the server's `META_API_KEY` with
  that same standard model id, and a direct API caller can send any `X-AI-Model`. The Contributor model id is the
  owner's setting and was not checked against the provider's documentation. `/privacy` now says so in "Where your documents go
  for AI reading" and the third-parties list (the server chain, Contributor mode, the optional processors: the IONOS web host,
  TrueLayer, Stripe, PayPal); the public chat notes do not yet mention Contributor mode. The privacy wording about
  what TrueLayer, Stripe and PayPal receive is written from the code's request shapes, not from their contracts.

## Chat and voice actions, Autopilot

- **Cards can be approved by a spoken yes (owner's change, 4 Nov).** In the assistant (web and Android, hands-free and push-to-talk) a card is read back in words, then "Shall I go ahead? Say yes or no." Only a whole-reply yes ("yes", "yes please", "go ahead", "do it", "confirm", "approve"; `app/actions.py` `YES_WORDS`) approves, with the same signed `POST /actions/approve` as the button plus `via: "voice"` and the transcript, both in the audit line; the runtime checks the words again and refuses anything else (422). No, cancel or silence does nothing; an unclear reply is asked once more, then the card is left. What needs a tap is decided in one place, `app/actions.py` `needs_tap` (cards carry it as `tap_only`): pay runs and overtime, bank matches, closing a month, payment reminders and invoices that will be emailed. The HMRC VAT submission is not an Ask card at all (its own declaration). Speech-to-text can mis-hear a "no" as a "yes"; the card was already on screen and the result is spoken back, but the approval goes through. The yes is heard by the same the speech-to-text model chain (`POST /books/ask/transcribe`); tested with faked audio and transcripts, not a live mic.
- **Notes, to-dos and calendar from the assistant** (`app/assistant_tasks.py`): spotted by code patterns, not the model, so phrasings outside them fall through to the normal Ask. Times are read in Europe/London ("at 3" means 15:00 in working hours); an event with no time is all day. A new event's clashes are read from that day's calendar when the card is made; approving the card adds it anyway. A calendar the token cannot read (no `Calendars.Read`/`ReadWrite` yet) gives a message to grant the permission; nothing is added.
- Without `ACTIONS_SIGNING_KEY` (the deploy file passes it through, empty by default), each runtime process makes a random key: after a restart, or with several workers, a card can fail with 403.
- If the runtime dies between the `approving` and `executed` audit lines, that action is never re-run on its own (409). After 10 minutes, rejecting the card clears it; the user checks whether it happened and asks again.
- Invoice drafts for chat actions can end as drafts when `Mail.Send` has not been granted; the card cannot request consent.
- The Autopilot level lives in the browser's `localStorage` (`accnomos.autopilot`; only L2 turns posting on). The Android app stores its own level the same way and sends `X-Autopilot: off` on every runtime call below L2, so phone scans post nothing without the user.
- Autopilot only handles purchases that match a rule; it never makes rules itself.
- Autopilot never posts a PDF of more than one page. Only page 1 is read (the other pages' text is extracted but not given to the model), so the proposal carries `source_pages` and Autopilot leaves it for a person with the reason "2 of 3 pages were not read". Approving by hand is unaffected, and the Review card still shows the "page 1 read" chip.

## Invoicing, jobs, contacts

- **Part payments, overpayments and credit notes are modelled by code** (`app/settlement.py`), tested on fake storage only. *Record payment* / *Mark paid* posts Dr 1200 Bank (or 1210 Cash) / Cr 1100 Debtors; *Remove* reverses it; a paid invoice can be voided only after its payments and credit notes are removed. A credit note (CN-0001…) is posted as a reversal with the invoice's VAT codes on its own date — or, for a stand-alone credit note with its own customer, lines and descriptions, with its lines' VAT codes; with no invoice to reduce, the amount is left as a credit on the customer. *Mark paid* on a part-paid invoice records only the balance (a stale full total never overpays); a paid invoice's PDF carries a PAID stamp with the date, while the emailed copy in `sent/` stays as the customer got it. A credit left on a contact (overpayment, or a credit note over what was owed) can be applied to another of that contact's open documents (an allocation: nothing is posted) or refunded (posted Dr 1100 Debtors / Cr 1200 Bank, or Dr 1200 Bank / Cr 2100 Creditors for a supplier), web only; the payment or credit note behind a used credit cannot be removed until the use is. Credit note PDFs have not been opened in a real viewer or emailed from a real mailbox.
- A bank line matched straight to invoices on the Bank page still posts nothing until *Post as payment* turns it into a recorded payment. A statement line for money already recorded is suggested to that payment (same amount, 5 days before to 14 after) and a match to a settled document is refused, so the same money is not counted twice; outside those rules it is up to you. A supplier credit note is linked to its bill only when its printed "original invoice" number matches exactly one standing bill of that supplier; otherwise it is a credit on the supplier. Payment terms per contact are in the web *Edit*. The extraction eval was not re-run since `credit_note` and `original_invoice_number` were added.
- An invoice made from a job's hours marks only the entries whose hours and rate still match their sent line; voiding the invoice frees its entries again.
- "Invoiced" value and margin use each person's *current* charge rate; changing a rate restates past jobs.
- If saving the sent copy fails after the email has gone, the invoice is saved as sent but the sale is not posted until the user retries (the retry exists). `GraphMailSender` checks the encoded request against 4 MB and refuses larger ones with an error (about 3 MB of attachments); big attachments (draft plus upload session) are not supported. In the send dialogs the tick stays ticked if the user edits the message afterwards.
- Ageing counts what is still owed from the due date: the invoice's own, else the contact's terms, else 30 days from the document date (bills carry no due date from the reader). Customer VAT numbers are only set with *Edit*. Outlook contacts added with "also add" are always customers. Every `contacts.json` is rewritte re-reads and merges on an ETag conflict, so two tabs editing different contacts both win; two saves colliding twice over get a 409 asking for a reload. After *Edit* the side panel reloads the statement in place.
- **Possible duplicates are AI-assisted, not AI-decided.** Code finds the candidates and their evidence; your model (the local open-weights model in local mode, the hosted model in key mode) gives `{same, confidence, keep_name, reason}` beside it, and only your tap merges. Judgement has run on the test stub only, never a real model. A merge across different VAT numbers is refused; after a merge the *Undo* button lasts until you reload the page (the record stays for the API). Merging is on the web and only, not Android (the phone is a thin client over the same routes; its sheets are new and have not been run on a real phone).
- Plain timesheet edits do not rebuild Books.xlsx. A timesheet whose date moves month is written to the new file before the old one is cleared; a failure between leaves a duplicate, never a loss. A purchase can be tagged to a closed job through the API (on purpose).
- **Payment chasing drafts; the base rate is a config value.** Reminder steps (`_System/chasing.json`: 3 days before, due day, 7/14/30 days overdue) render editable email drafts that become to-dos; nothing is sent until the user approves it in *Send*. Statutory interest (base rate + 8%, plus GBP 40/70/100 compensation under the Late Payment of Commercial Debts (Interest) Act 1998, checked 28 Oct 2026) is figured for business customers only; the Bank of England base rate is a config value with its effective date in the same file, not a live rate — update it when the Bank moves.
- The web mileage log can add, edit and delete journeys; vehicles can be renamed, deactivated or deleted from the page (deletion is refused, with the reason, while journeys or tagged receipts reference the vehicle). The Review vehicle picker offers *Add a vehicle* when no business vehicle is active. Vehicle pre-fill at scan uses a category plus keyword list.

## CIS and the VAT reverse charge

- **Rules were checked on GOV.UK on 28 Oct 2026, but not in a browser:** `www.gov.uk` is blocked from the build container, so the pages were read through a page-reading service (the CIS contractor and subcontractor guides, CIS 340, the CISR61190–61230 manual pages on the CIS300, the SA103S/SA103F 2026 notes, and both reverse charge guides). URLs are in `services/runtime/app/cis.py` and `packages/ledger/src/accnomos_ledger/vat.py`. Re-check them before relying on the figures.
- **How a deduction is rounded is not written down by HMRC** in the pages read. Code rounds down to the penny (never withholding more than the rate); the contractor's statement is the authority, and a penny either way is accepted by the checks.
- **Nothing is filed.** The CIS300 is prepared as figures and a CSV/JSON in `07 Reports/CIS/`; the user files it through HMRC's CIS online service or CIS software, and verifies subcontractors there. Paying the deductions to HMRC (by the 22nd) is not a feature: match the bank line against `2220 CIS deductions owed` by hand. No inactivity requests, no CIS refunds, no CITB levy, no gross-status turnover test.
- **The AI reading of statements and reverse-charge bills has run on a faked model only** (and the e2e stub never reads one). The prompt and schema are new and unmeasured. `evals/gold/gen_gold_cis.py` makes the documents to measure it with (generated names, code figures, distractors) but has not been run on the Spark: only with the stub model. No harness scores the reader against that gold yet.
- **Statements post nothing.** The deduction is posted when the payment is recorded with it; a statement is the evidence the year totals use, and a difference between statements and books is shown, not corrected. A payment matched straight to an invoice on the Bank page carries no deduction; record it with *Record payment* instead.
- **Reverse charge:** the user ticks it; code checks only that both VAT numbers are present and a line is at 20% or 5%. Whether the customer is CIS-registered or has sent an end-user notice is the user's call (the page shows HMRC's wording for that notice). Credit notes against a reverse-charge invoice are refused (not built). The 5% disregard, scaffolding, and supplies of staff are explained, not modelled. Flat Rate and Cash Accounting interactions are explained on the page; the VAT engine has neither scheme.
- **Contractor side:** a payment against a bill already in the books goes through *Record payment* (so the bill shows paid); one with no bill posts the cost, VAT and deduction in one entry. A subcontractor's own VAT (standard or reverse charge) is worked out at 20% or 5% half up from the gross typed in. Removing a payment on the Invoices or Contacts page shows it removed on the CIS page too.
- **Not on Android**, and not in Ask's facts pack or Books.xlsx. Never run against a real OneDrive.
- **Reverse charge under a VAT scheme (merged in `claude/batch-tax`, 28 Oct 2026) is not checked against HMRC.** Under standard accounting the scheme engine gives exactly the boxes `compute_vat_return` does (tested). Under cash accounting and the flat rate it counts a reverse-charge purchase's VAT on the invoice date, in box 1, and in box 4 only outside the flat rate (Notice 733 §6.4-6.5 says how the flat rate treats it; not re-read here because gov.uk was unreachable from that session). Every such return carries a warning to check it; a reverse-charge *sale* on the flat rate stays in flat rate turnover as before.
- **Cash accounting and the income tax cash basis read the same money** (`cash_basis.document_money`, merged in `claude/batch-tax`): payments, matched bank lines and overpayments applied, dated when the money moved. A credit note's credit applied to an invoice is not money and no longer counts as a payment for VAT cash accounting.
- Gates on `claude/cis` (28 Oct 2026, Linux): runtime 1437 passed, ledger 53, evals 332, web e2e 253 passed (58 skipped); ruff, pyright and eslint clean. Flutter not touched.

## Online payments (payment links)

- **Never run against live Stripe or PayPal.** The tests and test mode use fakes (`services/runtime/app/online_fakes.py`) written from the documented shapes; since 11 Nov 2026 some PayPal calls have also been run against PayPal's real **sandbox** (table below). Stripe has never been called (it is hidden from users and on hold).
- Stripe is connected with Connect OAuth (Standard accounts). Stripe says OAuth "isn't recommended for new Connect platforms" but is still the way for an application that needs access to an *existing* account; Accounts v2 onboarding would create a new account controlled by the platform instead of linking the user's own. Revisit before going live.
- PayPal partner onboarding and `PayPal-Auth-Assertion` need PayPal to approve the platform as a partner; not applied for. That a PayPal invoice payment's `payment_id` can be read with `GET /v2/payments/captures/{id}` (for the fee) is unverified: when it fails the user types the fee.
- PayPal.me links (`paypal.me/<name>/<amount>GBP`) are only checked by a redirect on 28 Oct 2026 (the decimal form kept its path); PayPal documents whole amounts in its example. Those payments are never found by code.
- **PayPal against the real sandbox (11 Nov 2026), GB sandbox business account, direct mode:**

  | Call | Real sandbox | Notes |
  |---|---|---|
  | OAuth token, Invoicing v2 create / send / read (GBP) | Run | Create answers 201 with only a `self` link; the id is read from it (fixed) |
  | Transaction Search `GET /v1/reporting/transactions` | Run | `+0000` dates accepted; opening balance (T1900) listed and not posted |
  | Balances `GET /v1/reporting/balances` | Run | Used by the tie-out; PayPal's figure lags (seen ~1.5 h) and is shown with its time |
  | Payouts `POST /v1/payments/payouts`, batch read, reused `sender_batch_id` | Run (£1 to an unregistered email: PENDING/UNCLAIMED; £1 to a registered sandbox personal account: PENDING → PROCESSING → SUCCESS in about 30 s, item fee £0.02, 11 Nov 2026) | The duplicate refusal links the original batch inside `details[].link` (fixed) |
  | Invoicing `/remind`, itemised invoices with invoicer details, Disputes (all calls), capture read for the fee | Not run | Fakes only |
  | Partner mode (`PayPal-Auth-Assertion`, partner referrals) | Not run | Needs PayPal partner approval |

  Payments are found up to **3 hours** after they happen (PayPal's documented Transaction Search delay), so a sync straight after a payment can show nothing yet.
- **Direct mode (`PAYPAL_DIRECT=1`, `STRIPE_DIRECT=1`, added 11 Nov 2026)** skips partner onboarding and Stripe Connect: links are made on the server's own PayPal sandbox REST app / Stripe test account, so every user's links pay into that one test account. It exists for the sandbox demo and refuses live credentials. Its tests (`tests/test_online_payments_direct.py`) check the requests against a mock (no `PayPal-Auth-Assertion`, no partner attribution, no `Stripe-Account`); `tools/payments_sandbox_smoke.py` runs the same calls against the real PayPal sandbox and Stripe test mode. A spoken or typed "send … an invoice" adds the link before the email when PayPal or Stripe is connected; the card says so before it is approved. **In the public demo this means every visitor's PayPal links pay into the one Accnomos sandbox business account.**
- **PayPal disputes (`app/paypal_disputes.py`, added 11 Nov 2026) are checked against fakes only.** The list, show, provide-evidence, send-message and accept-claim calls follow PayPal's Disputes v1 schema (1.12, read 11 Nov 2026) but have never met PayPal, sandbox included: no sandbox dispute was available. PayPal's own pages disagree on the provide-evidence multipart part names (the schema names only `evidence-file`; the description and community answers use an `input` JSON part); Accnomos sends `input` + `evidence-file`, unverified. The 10 MB evidence limit in the fake is remembered, not read. That a PayPal invoice payment's `payment_id` is the dispute's `seller_transaction_id` is assumed (matching also uses the PayPal invoice number). Evidence is always `evidence_type: OTHER` with notes and one PDF. The model's draft is checked by code (figures, dates, invoice number, no links); dates written without a year are not checked. Nothing about delivery exists in the books, so evidence never claims delivery. A lost dispute's reversing entry takes the whole PayPal payment back (only on a full refund PayPal reports, only on the owner's yes); partial refunds and PayPal's fee are left to the owner. The demo sandbox shows one SAMPLE dispute, built by code, that is never sent to PayPal.
- **Itemised PayPal invoices (11 Nov 2026) are checked against the fake only.** The invoice's lines go to PayPal with VAT as item tax, and the business name, address (UK postcode only), phone (UK numbers only), VAT number, note, terms and memo from Settings › Business. How PayPal rounds item tax is not documented: the fake rounds per item like Accnomos; if PayPal's read-back total differs, Accnomos cancels that PayPal invoice and makes a single-line one for the exact amount owed. `invoicer.email_address` is not sent (PayPal requires it to be on the merchant's PayPal profile); the email goes in the note.
- Payments are found only when the user opens Invoices (no webhooks: the runtime holds no token to write to OneDrive). A customer's payment is invisible to the books until then, and is posted only when the user approves it. The gross goes to the provider's clearing account (1230 Stripe clearing or 1240 PayPal clearing, not 1210, which is Cash) and the fee is a separate exempt expense out of it. The provider's payout is matched on the Bank page as **Payout from Stripe/PayPal** (Dr 1200 Bank / Cr clearing; unmatching reverses it), so the money is counted once and 1200 Bank only moves when the statement shows it. A payout larger than the clearing balance is refused. Not handled: payouts in another currency, Stripe or PayPal balances used for refunds or disputes (chargebacks), and reserves held back by the provider: those leave a clearing balance the user must journal by hand. Fees on payments approved before this change sat in 1200 Bank; nothing migrates them.
- **Sync PayPal (`app/paypal_sync.py`, added 11 Nov 2026) is checked against fakes and, for reading transactions and the balance, the real sandbox (table above).** `PayPalApi.transactions` (`GET /v1/reporting/transactions`) has run against the real sandbox (table above: `+0000` dates accepted, the opening balance listed and not posted) as well as the fake in `app/online_fakes.py`. Still unverified there: that `payer_info` names the other party on money *out* (we fall back to the email and subject), that a payment through one of our PayPal invoices is listed with our invoice number in `invoice_id` and the same transaction id the Invoicing API gives (when it is not, the payment still matches by number and the invoice is paid once), and that `PayPal-Auth-Assertion` is accepted on this API for a partner's merchant (direct mode sends none). Event codes are read by family (T04 withdrawal, T03 bank deposit, T11 refund or reversal, T01 fee, T02 conversion, T00 payments) from PayPal's published list as we remember it, not re-checked. Every transaction is a proposal; nothing posts until the user approves. Sales with no invoice take 20% VAT as included when the books are VAT registered (code's assumption, shown on the card). Purchases are coded by the user's rules, the bank rules, then their AI (at most 12 calls a sync), then a short list of names in code; VAT defaults to N (no reclaim) and the card says a VAT receipt is needed. "No receipt" means no receipt or bill proposal of the same amount within 7 days or from a supplier with a word in common. Withdrawals, deposits, refunds, reversals, holds, conversions and other currencies are shown and never posted. Pending transactions are not kept until PayPal completes them. A demo session without PayPal connected syncs a fixed sample history, labelled on the page; it is not PayPal data. **VAT on a sale with no invoice is never assumed (since 11 Nov 2026):** a VAT-registered owner must choose standard, reduced, zero, exempt or outside the scope before it can be approved. The tie-out (`GET /payments/paypal/tieout`) compares PayPal's own GBP balance with 1240 PayPal clearing and explains the gap as items waiting for approval plus items Accnomos never posts (withdrawals, refunds, conversions, holds, the opening balance); refunds, reversals and returned payouts are not posted, so 1240 does not tie to PayPal's balance without that explanation.
- A link has a fixed amount. If the balance changes (a bank payment, a credit note) the old link still asks for the old amount until the user makes a new one; the list shows "Not the amount owed now". A payment that arrives on an invoice already paid another way is not proposed (paid invoices are not checked); it stays in Stripe/PayPal for the user to refund or record by hand.
## PayPal in the reports and summaries (11 Nov 2026)

- **What was added.** `app/paypal_reports.py` works out, in pence and by code, the figures Home, the dashboard, the cash flow page, the month-end summary, Ask's profit answers and the report downloads quote about PayPal: the 1240 PayPal clearing balance (shown as **PayPal (books)**, its own line beside the bank balance and never added to it), PayPal's fees (7900 Bank charges entries from PayPal) and the money received through PayPal for a period, payments waiting in Sync PayPal, open PayPal disputes, and bills the owner approved and planned to pay through PayPal that fall due now, in 7 or in 30 days. Ask also answers PayPal questions about disputes, payments waiting in Sync PayPal, bills due through PayPal and the last payout. An AI, when one is set up, only words these figures and its words are checked against them; with none, code writes them. Books that never touched PayPal show no PayPal line anywhere.
- **"PayPal (books)" is not PayPal's balance.** It is what the ledger says PayPal holds: payments you approved, less fees, less payouts matched to the bank. Refunds, reserves, holds and PayPal's opening balance are not in it (see Sync PayPal above); only the tie-out compares it with PayPal's own figure. It is left out of the cash forecast and the bank balance on purpose.
- **Fees and money received are by the books, not by PayPal.** They count entries already approved; payments still waiting in Sync PayPal are counted separately (as items to do), not in the fees. The P&L's PayPal lines are memo lines already inside 7900 Bank charges and the income accounts; the cash-basis P&L carries none, because its derived entries split part payments.
- **Open disputes are read from PayPal on each Home visit** (a few seconds at most; a slow or failed answer leaves the line out, never fails Home). They are checked against fakes only, as the disputes section above says. The demo's SAMPLE dispute is counted in the demo only.
- **Bills due through PayPal** are bills a person approved with PayPal as the way to pay (a plan, or the supplier's PayPal email saved), not paid and with no payout on their way; due dates are the supplier's terms, else 30 days (see Paying bills below). Nothing is paid from a summary: each payout still needs the owner's approval on Purchases.
- **Exports.** Package imports (Xero, Sage 50, QuickBooks) flag 1240 PayPal clearing as "Check": the owner chooses or creates a PayPal account in the package, because Accnomos does not know one. No package's own PayPal account code is assumed. The cash book, bank summary, balance sheet and P&L sheets say what 1240 and 7900 are. Package imports of 1240 are untested against the real packages.
- **Not done.** The Android app shows these figures only where it reads the same Home and dashboard fields; it was not changed here. Ask's general "what is my bank balance?" still says the books it was given do not show it.

## AI search in Ask (11 Nov 2026)

- **What it does.** Ask (typed or spoken, web and Android: `POST /books/ask` and `/books/ask/voice`) answers "there was a payment via PayPal last month, around £100 for stationery: how much exactly?" and "did that client pay all the arrears? check PayPal" (`app/ai_search.py`). Code spots these questions; PayPal's fee, balance, payout, dispute, Sync PayPal and bills questions, "who owes me", profit questions and instructions keep their own answers.
- **What the AI does, and what code checks.** The user's AI makes one strict-JSON call that turns the words into a query (kind, a name, an amount, a tolerance, money in or out, a named date range, keywords, sources). Code keeps an amount only when the question itself says it, clamps the tolerance to 0-50% (20% by default, 5% when the user says "exactly £…"), keeps a name only when it is in the question or the conversation, and works out every date itself in Europe/London ("last month" in January is December of the year before); the AI may only pick a named range. With no AI, or a reply that does not parse, code reads the question itself (amounts, "around", relative months, "PayPal", "for <thing>") and the answer says so. The AI never writes the answer: every figure, date and name in it is code's, from the books or PayPal.
- **What is searched.** Approved ledger entries that moved money (bank, card and PayPal clearing accounts; undone entries left out), the payments Sync PayPal holds (waiting for approval, posted or rejected), and, when PayPal is connected, PayPal's Transaction Search for the window (31 days per call; PayPal can take up to three hours to list a transaction, and the answer says so). The answer always ends with what was searched: the sources, the dates, the amount range and the words. Matches are ranked by amount, then name and keywords, then date; two or three close ones are listed with the closest named. A match not in the books says so and points to Sync PayPal; nothing is ever posted from Ask.
- **"That client".** The customer named most recently in the conversation; else the one customer whose overdue balance (the aged balances Home shows) is close to the amount said: it is picked only when it is within 10% and at most half as far off as the next one, and the answer names the others. Otherwise Ask asks which, listing up to three. "Paid in full" compares what PayPal and the books show since the last 90 days with what is overdue by the books; it does not read the customer's own statement.
- **Unverified.** The live Transaction Search call from Ask has run against fakes and the demo's sample history only, not the real sandbox (Sync PayPal's own reads have: see above). Names are matched by words, so a PayPal payer name unlike the customer's (a director's personal account) is found only through the invoice number in PayPal's invoice id. Bank lines not yet matched or posted are not searched. The demo's sample history now also carries a stationery order last month and a payment for one demo invoice (`Wrenfield Dental Studio`, fictional): it is not PayPal data.

## Paying bills through PayPal (Payouts)

- **Checked against fakes, with the Payouts calls also run on the real sandbox (11 Nov 2026).** `app/billpay.py` and the Payouts v1 calls in `app/payment_providers.py` (`create_payout`, `payout_batch`, `payout_item`) were written from PayPal's published Payouts 1.9 spec (`developer.paypal.com/api/payments.payouts-batch/v1/schema.json`, read 11 Nov 2026) and tested against the fake in `app/online_fakes.py` and a MockTransport (`tests/test_billpay.py`). Since then `create_payout` and `payout_batch` have run against the real sandbox (table above): a payout to a registered sandbox account reached SUCCESS, and a reused `sender_batch_id` is refused with `USER_BUSINESS_ERROR` linking the original batch in `details[].link`, which the code recognises. The full `billpay.pay` → posting path has run on the fake only.
- **Partner mode is unverified.** In direct mode (`PAYPAL_DIRECT=1`) payouts come from the server's own sandbox account, with no `PayPal-Auth-Assertion`. Whether PayPal lets a partner send payouts for an onboarded merchant with an auth assertion was not checked.
- **No scheduler.** Writing to the books needs the user's sign-in, so automatic payments are made by `POST /billpay/run` when the Purchases page or Home opens: a bill is paid the next time Accnomos is open on or after its due date, not at midnight. A payout waiting at PayPal is followed only on those visits too (no webhooks).
- **Due dates for bills are the contact's terms, else 30 days** (bills carry no due date from the reader). The owner can mark a bill "not through PayPal"; there is no per-bill due date override.
- **Changed payment details are found by simple code rules**, only in a bill's own text: a PDF's text layer or a text file (an email body), and only an email on a line mentioning PayPal, or a sort code with an 8-digit account number, or a UK IBAN. A photo has no text, so nothing on it is checked; Autopilot leaves such bills for the owner. The model does not read payment details, so a scanned PDF with no text layer is a photo here. Comparisons are against the details the owner saved, or for bank details against this supplier's earlier bills. Payees are never filled from a document.
- **What posts and when.** Only PayPal's SUCCESS posts (Dr 2100 Creditors / Cr 1240 PayPal clearing via `payments.record_payment`, plus PayPal's `payout_item_fee` as Dr 7900 / Cr 1240). UNCLAIMED money has left the PayPal balance but is not posted until claimed. A payout PayPal later marks RETURNED, REFUNDED or REVERSED after it was posted is not reversed by code (only payouts still waiting are followed): remove the payment on the bill by hand. The clearing-balance warning compares with 1240 in the books, not the real PayPal balance (no balance API call). The fakes' fee (2%, at most £1) is made up.
- **Monthly caps count by the month the payout was sent** (UTC timestamp of the claim), and only Autopilot's own payouts.
- **Web panel** (`apps/web/src/components/trade/BillPay.tsx`, on /purchases) was type-checked and linted, not run in a browser or covered by an e2e test.

### Upcoming PayPal payments (approve in advance, schedule, calendar)

- **PayPal cannot hold a payment for a future date.** Checked 11 Nov 2026: the Payouts API sends at once, and PayPal's "scheduled payouts" are a limited-release automatic withdrawal to the merchant's own bank, not a future-dated payment to a supplier. So "Approve now, pay on due date" (`app/billpay_schedule.py`) keeps the owner's approval in the books (`_System/Payments/billpay-scheduled.json`) and `POST /billpay/run` pays it **the next time Accnomos is open (Home or Purchases) on or after the due date** — not at midnight, and not at all while nobody opens the app. Every screen and calendar entry says so.
- **Paid only if nothing changed.** On the day, code compares the amount owed now, the supplier's saved PayPal email and a hash of the bill's own ledger entry (date, lines, totals, supplier) with what was approved. Any difference, a bill no longer open, a "not through PayPal" mark, changed payment details on the bill, or PayPal not connected moves it to Due today with the reason (audited `billpay_scheduled_held`, and a notice); nothing is sent. The payout itself is the owner path of `billpay.pay` (same `sender_batch_id`, same posting), audited `billpay_scheduled_sent`. Autopilot is separate. Its kill switch (and the server-wide `BILLPAY_AUTOPILOT_OFF=1`) also holds back payments approved in advance: they stay approved and go out on the first visit after the switch is lifted, or the owner cancels them or pays by hand. Autopilot merely being off does not stop them. An approval can be cancelled until its payout is sent. The bill-changed check is tested by altering the stored hash, since bills in these books change by being undone and posted again (which the "no longer open" check covers).
- **Opening Home now runs bill pay too** (the Home card calls `POST /billpay/run` before reading the schedule), so Autopilot and approvals in advance act on any visit to Home as well as Purchases.
- **The schedule's totals and shortfall are books figures.** "Money leaving PayPal in the next 7/30 days" adds approved-in-advance and planned payments (a planned one still needs the owner's yes on the day, or Autopilot) not yet paid, overdue ones included. The shortfall compares it with 1240 PayPal clearing in the books, not the live PayPal balance: Accnomos does not read the PayPal balance, and a payout PayPal is still processing has left PayPal but is not yet posted.
- **Calendar.** The `.ics` file (RFC 5545: all-day VEVENT on the due date, UID `billpay-<bill id>@accnomos.com`, SEQUENCE rising with time, text escaped and lines folded) is tested for its content only; whether a given calendar app updates rather than duplicates on re-import was not tried. Accnomos cannot change or remove an event added from a file, and the panel says so. The connected calendar (Google or Outlook through the existing `CalendarProvider`, events tagged `billpay:<bill id>`) is written only on the user's tap and tested against `FakeCalendarProvider` only, not against Google or Microsoft. A cancelled or paid payment's event is not removed by code on its own: the panel lists such events and removes them on the user's tap. A downloaded file and a calendar event are not updated by themselves when the amount or date changes; the panel marks a connected event as outdated and "Update" rewrites it.
- **Web** (`apps/web/src/components/trade/UpcomingPayments.tsx`, `apps/web/src/components/home/UpcomingPaymentsCard.tsx`, the approve-in-advance control in `BillPay.tsx`) was type-checked and linted, and its copy helpers unit-tested; not run in a browser.

## Power grid add-on (AG Grid)

- **Third-party grid.** The add-on uses AG Grid Community (MIT, `ag-grid-community` and `ag-grid-react` 36.3), Community
  modules only: no Enterprise module, no licence key, no watermark. Row grouping is Enterprise, so the ledger explorer
  sorts by account and draws a rule where the account changes instead. It is off by default, saved on this device only
  (not in the books), and loaded only when on, so other pages do not download it.
- **Bulk approve is the same approve.** *Approve selected* calls `POST /payments/paypal/sync/{id}/approve` once per ticked
  row, one after another, after one browser confirmation; the runtime does every check and works the journal out again.
  Rows that are not waiting cannot be ticked. A changed account or VAT code is sent as the existing endpoint allows
  (purchases only). There is no batch endpoint and no undo beyond what each approval already has.
- **The AI only filters.** `POST /ai/grid-filter` asks the user's AI (or the server's) for conditions and a sort as strict
  JSON; code keeps only allowlisted columns and operators with valid values (`app/ai/grid_filter.py`) and the browser
  checks again (`grid-core.ts`). It cannot write, post or approve. On any failure the words become a plain search.
  The prompt was not evaluated against a set of real requests; only the stubbed model is tested.
- **Not covered.** The e2e test (`apps/web/e2e/power-grid.spec.ts`) runs against the fake PayPal and the stub AI
  only; no phone layout test beyond the fallback to the card list. Bank lines and the Review queue have no
  grid yet. Totals in the PayPal grid add GBP rows only. The ledger explorer reads the newest 500 lines.

## Sales and purchases: items, quotes, orders, repeating, overviews, statements

- **Products and services** (`app/items.py`, `_System/Items/items.json`) fill invoice, quote, order and repeating lines. The *income account* is stored and exported but **invoices still post every sale to 4000 Sales** (the VAT package finds sales by that name), so changing it changes nothing in the books. A bill or purchase order uses one *expense account*: a bill whose lines come from items with different expense accounts posts them all to the account with the most net, which the Review card shows and the user can change. CSV import reads our own columns and Xero's inventory export; rows it cannot read are skipped and listed; it has not been tried on a real Xero file.
- **Quotes** (`app/quotes.py`) post nothing: an offer is not a sale. *Expired* is worked out from the expiry date each time a quote is read; nothing changes the file. *Convert to invoice* makes a draft invoice first and then records the link on the quote; if the runtime stops between the two, an orphan draft invoice with the quote's lines can exist (the quote can then be converted again, and the orphan voided).
- **Purchase orders** (`app/purchase_orders.py`) are not commitments in the books either. *Convert to bill* writes a proposal in Review with the order's lines and totals; the user still approves it, and a bill with a failed check still shows *needs a look*. A bill the model read from a scan is **not matched to an open order automatically**: the user picks *Match a received bill*, which lists that supplier's bills with the difference from the order, and only links them. One bill per order. The same crash caveat applies between making the proposal and saving the link (the proposal id is derived from the order, so a retry finds it, it does not make a second).
- **Repeating invoices and bills** (`app/repeating.py`) run **only when something asks**: opening Sales, Purchases or Repeating in the app, or a call to `POST /repeating/process` (for example from a Power Automate timer). There is no background server, so nothing is made while the user is away; the next visit catches up, at most 12 occurrences per schedule per call, each dated on its scheduled day. *Approve automatically* is a standing approval: an invoice is emailed to the customer from the user's Outlook and posted without another question (if it cannot be sent it stays a draft and says why, so a repeating invoice needs the mail permission on the visit that makes it); a bill is approved and posted unless a check fails. Every occurrence is in the audit log and an item made this way carries `repeating:<id>` as its approver. Not tried against a real mailbox or across a long gap in real use; month-end dates are covered by unit tests only.
- **Sales and Purchases overviews** (`app/overview.py`) are computed from the same invoices and ledger as Contacts and the aged reports, with a 30-day window for money in/out and invoiced. Money out and the bills owed are only as complete as the payments the user has recorded or matched; a bill paid at the time counts as paid.
- **Customer statements** (`app/statements.py`) show customer-side documents only. The list of unpaid invoices appears only for statements that run to today, because open items describe the books now. Sent statements are kept in `03 Sales/statements` and audited. Tested on fake storage and a fake mailbox; not sent through real Outlook.

## Import history and opening balances

- **No export from a real Xero, QuickBooks Online, Sage 50, Sage Accounting or FreeAgent account has been read.** The sample files in `services/runtime/tests/fixtures/import/` (one fictional company, SAMPLE — FICTIONAL COMPANY) were written by hand from what the vendors' help pages say their exports contain. Those pages (central.xero.com, quickbooks.intuit.com, help.sbc.sage.com, support.freeagent.com) could not be opened from the build machine on 28 Oct 2026; their content was taken from web search summaries, partly via third-party guides (TinyTax, QuickFile). The parser accepts many spellings of each column (`FIELDS` in `import_formats.py`), but an export whose header uses none of them is refused, and the FreeAgent Summary CSV layout (code, category, signed total) is a guess.
- Xero's invoice export has one row per line item; open items are de-duplicated by contact and number, so an invoice is counted once, but two different invoices with the same number for the same contact would collapse into one. Credit notes and receipts in an aged list are left out (each is listed as skipped): the list must be of what is still owed per invoice.
- Mapping suggestions are name rules and type words, not a model. A name rule can be wrong (an account called "Vehicle hire" goes to 7300 Motor expenses); every suggestion is shown and editable, and an account whose type we cannot tell blocks posting.
- **Open items are documents, not ledger events.** They live in `_System/Import/opening.json` and appear in aged balances, statements, Books.xlsx and *Record payment*. They cannot be matched straight to a bank line on the Bank page (that needs a posted entry), and a credit note cannot yet be raised against one from Invoices; record the payment instead. Undo is refused while a payment, credit use or credit note points at one.
- Converting part way through a year posts this year's income and costs so far as one entry on the balance date, so a P&L for a period containing that date shows them all at once ("keep"); "retained" folds them into 3200 Retained profit instead. Neither is a tax rule; the VAT treatment (opening balances are on no return) follows VAT Notice 700/12, read through a search summary only.
- Not imported: transaction history before the conversion date, fixed-asset registers and depreciation, payroll year-to-date figures, stock, multi-currency balances, VAT already submitted (the VAT control balance comes across as one figure). Android has no import screen.

## Bank feeds (TrueLayer)

- **Run against TrueLayer's sandbox only, never a real bank.** On 4 Nov 2026 the demo on `accnomos.com` connected TrueLayer's
  sandbox Mock Bank (public login `john` / `doe`): consent, callback, connection and a fetch of its sample lines
  (`docs/BANK_FEED_SANDBOX_DEMO.md`). Before that the request and response shapes in
  `services/runtime/app/truelayer.py` came from TrueLayer's documentation as quoted in search results (28 Oct 2026), and
  the tests still use the fake in `services/runtime/app/bankfeed_fakes.py`, so a shape the sandbox did not exercise
  (`/connections/extend`, token refresh) is still an assumption. Least certain: `POST /connections/extend` (request fields, the
  `user_input_link` answer) and whether a refresh answers a new refresh token (the code keeps one if it does).
- **Why TrueLayer and not GoCardless** (which would need no secret in the user's books): GoCardless reportedly stopped
  taking new Bank Account Data customers in July 2025. That comes from a third-party project's docs; no GoCardless
  notice was found. None of the four providers publishes UK prices for small volumes. `docs/research/BANK_FEEDS.md`.
- **No 2025 FCA change to the 90-day rule was found.** The code follows PS21/19 (reconfirm with the app at least every
  90 days, stop reading otherwise); the FCA's 2026 consultation on the long-term open banking framework was not read.
- **The refresh token is stored**, sealed with the server key `BANKFEEDS_TOKEN_KEY` in the user's
  `_System/bankfeeds.json`. Whoever holds both the key and a user's file can read that user's transactions until the
  consent ends. Rotating the key makes every connection "connect again". There is no key rotation with re-sealing.
- Duplicates between a feed and a statement CSV are found by code (same amount, dates within 2 days, same reference or a
  word in common), tested on the gold Barclays CSV and six made-up feed lines only. Two payments of the same amount to
  the same payee within 2 days, one only in the CSV and one only in the feed, would be taken as one. Same amount and
  date with no word in common are kept as two (a duplicate the user can ignore is safer than a lost payment).
- Fetched on app open at most hourly per tab, and only on a device where the Bank page has seen a feed. Two tabs
  syncing at the same moment could both add the same new lines (no lock across requests; there is no server state).
- Pending transactions are not read (booked only). Only GBP lines are kept; others are counted as skipped.
- Android shows the bank feed's status and *Sync now* only (connecting happens on the web; the web demo and the phone demo are separate sessions); the phone still imports CSVs through the runtime.

## Payroll

- **Not HMRC-recognised for RTI, and never files.** PAYE RTI is not on HMRC's REST Developer Hub: it is GovTalk XML sent to HMRC's Transaction Engine (Document Submission Protocol, IRmark), and live filing needs HMRC software recognition (HMRC "How to use the Internet services: RTI" v1.94, read 28 Oct 2026). Accnomos has neither recognition nor SDST test credentials. It generates FPS and EPS files to the 2026-27 schemas ("RTI RIM 2027 v1.0", vendored in `services/runtime/tests/fixtures/hmrc_rti_2026_27/`, and every generated file in the tests validates against them with `xmllint`) for the user to check. The page says, beside every RTI download: *File with HMRC's Basic PAYE Tools or your payroll provider. Direct submission from Accnomos is currently not available.* Every FPS and EPS file also opens with an XML comment saying it was not submitted to HMRC, must be filed using HMRC's Basic PAYE Tools (or a recognised provider's software) and that direct submission is not available. Basic PAYE Tools cannot import these files; they are a checklist of what to type or what the provider should send. There is no GovTalk envelope, no IRmark and no submission path; `EmployerSettings.rti_test_submission_enabled` is a switch typed `Literal[False]` (it cannot be turned on) for a future External Test Service path, which would need SDST credentials (owner work).
- **Rates verified on 28 Oct 2026** (re-read independently the same day on branch claude/payroll-finish, through a web reader since that container could not reach gov.uk directly: every figure on the employer rates page, including the final Scottish bands, the SSP £123.25 / 80 % of AWE from day one, SMP £194.32, student and postgraduate loan per-period thresholds, Employment Allowance £10,500, and TPR's 2026-27 auto-enrolment table, matched the code) against GOV.UK and HMRC's technical specifications for 2026-27, each cited in `app/paye_rates.py` and pinned a second time in `tests/test_paye_rates.py`: rates and thresholds for employers (updated 1 Sep 2026), PAYE Tax Table Routines v24.0 (Scottish parameters "subject to parliamentary approval" when issued), NI guidance for software developers v1.1, student loans from 6 April 2026, the DWP/TPR auto-enrolment thresholds. Re-check every spring; pay dates outside 2026-27 are refused.
- **What is tested against HMRC's own figures:** Tables A free pay, all twelve 2026-27 NI worked examples (HMRC's example 3 prints a total of £47.94 where its steps add to £47.69; the steps are tested), the full SSP amounts table, two director examples. **What is not:** HMRC publishes no 2026-27 PAYE worked examples and its calculators could not be scripted, so income tax goldens are hand-worked from the routines spec (each step written in the test). A payroll professional should run a sample through HMRC's calculator or Basic PAYE Tools before relying on it; every figure is labelled "Estimate — check before filing".
- Not covered (said on the page): quarterly, annual or irregular pay; directors on the alternative NI arrangements; SPP, SAP, ShPP, SPBP, SNCP; benefits in kind, Class 1A, court orders, apprenticeship levy, off-payroll workers; pension refunds after an opt-out and three-yearly re-enrolment (flagged, not calculated). New starters' suggested tax codes follow HMRC's long-standing starter-checklist rules, which the 2026-27 CWG2 no longer prints, so they are marked unverified. Directors with student loans are calculated per period and flagged.
- Pension provider files, checked against the providers' current published specifications on 28 Oct 2026 but **never uploaded to a live provider account**: Nest from the Employer payroll guide on Nest's site (contribution schedule, file version 4; frequency "Tax Weekly"/"Tax Monthly" schedules are not written; the paper opt-out notice fields are left blank); The People's Pension from its Contributions file data requirements v9 (still the version it publishes; details-section headings and its refused characters handled); Smart Pension from its "CSV Specification – PAPDIS 1.0 – PAP01" (43 fields; a heading row is written although the spec does not say whether one is expected; net pay arrangement only, relief at source is refused with a message); NOW: Pensions from its undated online guide. Missing/partial contribution codes are derived for leavers, opt-outs and nil earnings only (not family leave, group or payment-source changes). The generic CSV is Accnomos's own layout.
- **Property tests** (`tests/test_payroll_properties.py`, Hypothesis): pence rounding helpers, NI within a penny of the exact percentage, loans in whole pounds, SSP caps, cumulative PAYE summing to the month-12 liability, every payslip's net = gross − sacrifice − deductions and the journal balancing, over thousands of generated inputs. They prove internal consistency, not agreement with HMRC.
- **End-to-end:** `e2e/paye.spec.ts` (settings → employee → pay run → Review → approve → FPS with its notice, EPS, Nest and Smart Pension files, payslip PDF, P32 XLSX) was first run on the payroll-finish branch, where it found and fixed two bugs: the settings panel collapsed as soon as a PAYE reference was typed, and amounts showed without thousands separators.
- Employee records hold personal data HMRC requires (NI number, date of birth, address, gender as HMRC holds it) in `_System/Payroll/employees.json` in the owner's OneDrive only; audit lines carry ids, never those details.
- The older *quick estimate from timesheets* is still on the page for owners whose provider runs payroll: monthly, 1257L month 1, England/NI, category A; its constants now come from `paye_rates.py`. Undoing its ledger entry from outside the Payroll page leaves that run "confirmed" until it is reopened.

## Accounting tools (chart, journals, fixed assets, recode, tracking, budgets, cash flow)

- **Tested on fakes only** (runtime unit and route tests, Playwright against the test-mode runtime); never run on a real
  OneDrive or reviewed by an accountant.
- **No multi-currency.** Dropped by the owner (28 Oct 2026): a non-GBP receipt still cannot be posted, there are no
  currency fields, no exchange rates and no FX gains or losses.
- **Fixed assets are book depreciation only.** Capital allowances (AIA, writing-down allowances) are not calculated; the
  page and the API say so. Disposals take catch-up depreciation for whole periods only (no part-month), proceeds go to a
  bank-type account, and output VAT on the sale is whatever the user types. Registering an asset posts nothing: if the
  purchase was coded to an expense it must be moved with Find and recode.
- **Find and recode** changes a VAT code only for a sale or purchase whose VAT is on one line, keeping the gross; mixed-rate
  entries must be undone and posted again. Credit notes, payments and journals can be recoded by account but not VAT.
  Lines on bank and control accounts are refused.
- **Chart names are fixed once used**: entries keep the "code name" they were posted with, so a used account can't be
  renamed (add a new one and recode). Account types must fit the code ranges the reports use; 9000–9999 is not allowed.
- **Cash flow** includes only open invoices and bills on account (overdue ones counted as due now). There are no repeating
  invoices or bills in Accnomos yet, and pay runs, VAT payments and card spending are not forecast.
- **Tracking** on bills is set on approval and applies to every cost line of the bill; credit notes, payments and recodes
  copy no tags from the user (a recode keeps the original line's tags).
- Manual journals attach a document by its path in the books folder (no upload from the journal form).
- A journal with VAT (and its void, automatic reversal or a VAT recode) counts on the side it names: boxes 1 and 6 for
  sales, 4 and 7 for purchases, with its signed figures; the VAT page lists each one with the boxes it moved, and Ask's
  totals use the same rule. Boxes 2, 8 and 9 (NI/EU) cannot be reached by a journal. A reversal into a later period can
  make box 4 (or box 1) negative there; that HMRC's MTD VAT API accepts negative box values was **not re-checked**
  against HMRC's specification on 28 Oct 2026 (developer.service.gov.uk is not reachable from the session that made
  this change); the ledger allowed negative boxes before it.

## Bank statements

- **Bank formats are modelled, not verified.** Barclays, Starling, Tide, Monzo and HSBC/Lloyds layouts follow public formats and have not been checked against real exports; unknown headers fall back to `bank`.
- A re-export that overlaps an earlier one gets a different sha256; if every line was already imported, the CSV is still filed but has no stored lines and does not appear under Statements.
- **Part payments are never suggested**: one entry paid by two bank lines finds no match (20 of 106 gold pairs), and *Confirm* refuses a second line for the same entry. Supplier refunds more than 5 days after the credit note are missed, because the Tide parser drops the `Transaction Type` column. Payments on terms (up to 60 days after the document) are suggested only when the counterparty's name is in the line, and never as `exact`.
- *Confirm all exact matches* skips matches a penny out (fixed in the integration review) but that rule has no web test. `suggested_filename` on bank-line proposals is the date and a filesystem-safe description with no extension; nothing reads it.

## Personal finances

- **Basic and estimated, not advice.** `/personal/*` (services/runtime/app/personal.py) gives household budgets, spend against budget, regular bills and subscriptions, savings goals and a monthly summary. It gives no investment advice, no tax advice and no credit score. Every figure is worked out by code in whole pence; no model is called.
- **Only what is in an imported statement is counted.** Cash, a card never imported and anything outside the CSVs are missing from every total, and the summary says so. Lines marked transfer or ignored on the Bank page are left out. Money in is all "income" (a refund is not netted against its category); only money out is categorised.
- **Categorisation is a separate rule set** in `_System/personal/rules.json` (contains / equals / safe regex, amount range, money out only), matched with the same code as the business bank rules but never mixed with them. The first matching rule wins; a payment no rule knows sits under Other and is counted as uncategorised. "Add common UK merchants" adds a fixed list of about two dozen shop and utility names: those are guesses at what the name means, not facts about your spending.
- **Recurring bills are a guess from patterns.** Same payee (a name cleaned of dates and reference digits), a regular gap (weekly, fortnightly, monthly, quarterly, yearly) and a similar amount; at least three payments (two for a yearly one). Monthly and quarterly bills that move up to 30% (energy) are kept and marked "about". "Next due" is the last payment plus one cycle, not a date from the provider, and ignores weekends and bank holidays. A payee the cleaning cuts differently on two statements (a changed merchant name) will be missed or split. "Looks stopped" means more than a cycle overdue; it does not mean cancelled. The monthly total is an estimate.
- **Goals:** the user enters the target, date, what is saved so far and optionally a planned monthly amount; code divides the rest by the monthly payments left (days to the date / 30.4375, a part month counting as one, rounded up to the penny). It ignores interest and inflation and does not read savings balances from the bank: "saved so far" is the user's own number.
- **Not run:** tests use fake storage and a hand-made statement; nothing here has been tried on a real OneDrive or against a real bank export, and the recurring detector has not been tuned on real statements. The web page is hidden behind Settings › Business › *Show personal finances* (off by default, stored on this device) until profiles decide where it lives. On a phone it is reached from that Settings link, not the tab bar.

## Landlords and property income

- **Built on fakes, never run against HMRC.** `/property/*` (`services/runtime/app/property.py`) and the relay's UK property routes (`services/hmrc-relay/relay/itsa_property.py`) are tested on the in-memory OneDrive and a mocked HMRC. The relay tests use HMRC's own example request bodies from github.com/hmrc/property-business-api (6.0), not a recorded sandbox exchange. No sandbox UK property business has been created or updated from this code. Direct submission is **sandbox only** (403 against production, always); for real use the page saves a JSON file in `07 Reports` with the exact bodies to submit through other MTD software or an agent.
- **The tax rules were checked through gov.uk search results, not by opening gov.uk** (this session's network could not reach gov.uk, developer.service.hmrc.gov.uk or assets.publishing.service.gov.uk; 28 Oct 2026). HMRC's API definitions and the SA105 mapping file were read from HMRC's GitHub repositories. Each rule cites its page in `property.py`; re-check them on gov.uk before relying on them.
- **The finance cost credit is an estimate.** 20 % (22 % from 2027-28) of the lowest of finance costs plus brought forward, property profits and, only if the user types it in, adjusted total income above the personal allowance. Accnomos has no view of other income, so by default the third limit is not applied and the page says so. Brought-forward amounts are typed in by the user per tax year.
- **As approved, not cash basis.** Each entry counts on its own date. HMRC's default for landlords with receipts up to £150,000 is the cash basis; the summary warns, it does not convert.
- **Ownership:** spouses and civil partners are taxed 50:50 unless the user ticks that a Form 17 declaration is in force; Accnomos does not check that HMRC holds one. Other joint owners use their stated shares. Splits are exact to the penny (largest remainder); only the user's own share goes to HMRC. A property's other owners file their own returns: Accnomos holds no books for them.
- **What is left out:** capital allowances, structures and buildings allowance, losses brought forward, the non-resident landlord scheme (`taxDeducted`), lease premium working sheets (the user enters the taxable part), foreign property, the property income allowance in the submission (shown as a comparison only), Rent a Room "jointly let" flags, and furnished holiday lettings before 2025-26 (refused: the regime ended on 6 April 2025).
- **Quick entries are kept off the VAT return** (VAT code O). A VAT-registered landlord with commercial lets opted to tax should record those through Invoices and Review instead.
- **An ordinary receipt reaches a property only when it is tagged** on the Property page (`_System/Property/tags.json`); untagged entries on the property accounts go to the only property when there is one, otherwise they count as 100 % the user's with a warning. Mortgage interest in an ordinary account counts as a finance cost only if the account name says interest or mortgage.
- **Self-employment overlap:** branch `claude/self-employment` maps 4000–4899 to turnover and 8000–8099 to depreciation; the property accounts (4700–4740, 8500–8580) would be counted there too when both are merged, unless its mapping skips them (noted in `docs/reviews/landlords/REVIEW.md`).
- **Android:** nothing yet; the Property page is web only.

## Tenants and rent due

- **Rent owed is arithmetic on your own entries** (`services/runtime/app/tenancies.py`): rent days since the date you chose, less the rent in the books for that property. A payment that reached the bank but was never recorded shows as owed. With several tenants on one property an entry with no tenant named waits to be placed. A part period at the start or end is not worked out, and a rent change is one new amount for the whole count, so end the tenancy and start another when the rent goes up.
- **Deposits and certificates are what you type.** Nothing is checked with a deposit scheme, the Gas Safe register or the EPC register. The 30-day reminder is the England and Wales rule (gov.uk/tenancy-deposit-protection); Scotland and Northern Ireland differ.

## Private hire drivers

- **No live connection to Uber, Bolt, Addison Lee or FREENOW.** Uber's Driver API is limited access, by application, and no public earnings API was found for the others (checked 22 Dec 2026). Statements come in by email intake, upload or typing.
- **Not tried on a real statement.** The reader (`app/ai/driver_read.py`) and the sender-domain rules (`app/driver.py`) are tested on made-up text only. No real Uber, Bolt or Addison Lee document has been read, so expect to correct the draft. A statement is saved only when it adds up, and only by the user. Multi-page PDFs are read as other documents are.
- **Not for VAT-registered drivers** (refused with the reason). Fares are posted with VAT code O.
- **A week that ends with money owed to the platform** (more commission than card fares, on cash jobs) cannot be saved: the amount paid cannot be below zero. Record it with a manual journal.
- **Costs:** commission posts to `5410 Platform commission`, tolls to Travel, vehicle rent to Motor expenses. The mileage allowance and vehicle costs are both shown if both are recorded; the page warns, it does not choose. "Left after these costs" leaves out every other receipt.
- **The thresholds count sales in these books only.** The VAT line is the last 12 months to today; rent is not added to the Making Tax Digital line, and the note says to count it.

## My pension

- **Records only** (`services/runtime/app/pensions.py`): nothing posts to the ledger, nothing is sent, and no pension provider is connected. Values and payments are typed, or taken from a bank line that contains the words the user gave.
- **Not worked out:** the tapered allowance, unused allowance from earlier years (typed in), defined benefit growth, the tax charge on an excess, and higher-rate relief in pounds. Relief at source is 25% of what was paid (20% of the gross) at any earnings level; a warning shows when payments pass the earnings the user typed.
- **Rules checked on gov.uk on 22 Dec 2026** for 2023-24 to 2026-27. A later tax year shows the 2026-27 allowance with a warning.

**Drivers, tenants and My pension: Android** has nothing yet; these pages are web only, and work in a phone's browser.

## Inbox, calendar, planner

- Not run against a real mailbox, calendar or address book. Admin consent for `Contacts.Read` on work accounts is untested.
- Outlook intake drops photos forwarded by a colleague on the user's own domain: they get no sender point and score 0.3 against the 0.4 threshold (5 of 17 documents in the fixtures). Triage keeps mail from the user's own address on another domain (a phone, say) and from a second company domain.
- Ask on the local open-weights model takes about 16 s (median, slowest 50 s) with 0 timeouts in the 40-prompt eval (`evals/runs/ask_40/report.md`). On the local open-weights model the streamed words arrive in one piece (the local model server holds back a schema-constrained reply), so in practice the 90 s first-chunk wait is a whole-reply timeout there. Wrong-period grounding is a phrase and label match per sentence: a sentence that names the other period ("last quarter", "Apr–Jun 2026", "26A2") may quote its figures; a figure that exists in both periods cannot be told apart. The router is keywords only; a follow-up like "why?" is routed on its own words and treated as being about the current period.
- **More mailboxes (Settings › Email intake) are untested against real mailboxes.** Linking a second Microsoft account
  (MSAL popup, multi-account cache), reading a shared mailbox (`/users/{address}` with `Mail.Read.Shared`, work or school
  accounts only), folder lookup by display name and the per-mailbox token header ran only on fakes, the test-mode MSAL
  stand-in and a mocked Graph transport. Not checked live: that `loginPopup` works with our redirect bridge in every
  browser (popup blockers), that a second account in the cache never becomes the active one (the code re-sets the
  signed-in account after every popup, but older pages pick `getActiveAccount() ?? getAllAccounts()[0]`), whether
  tenants need admin consent for `Mail.Read.Shared` despite Microsoft listing none, and how Graph names folders in a
  shared mailbox the user can open only partly. Only top-level folders can be picked by name. A preview lists a receipt
  sent to two mailboxes twice (a real check copies it once). Android lists the mailboxes and checks only the signed-in
  one. Gmail is not built.
- A triage draft is two Graph calls; if the second fails an empty reply stays in Drafts (we do not delete mail). Sent Items are not read, so an answered thread can still show *Reply*.
- **First-time calendar consent loses the plan:** MSAL redirects to Microsoft and on return the plan card is gone; plan again and tap Apply again.
- Two Applies at the same moment can both create events (no lock in a stateless runtime). Planner: Europe/London only, travel times are rules of thumb by postcode district, only VAT returns count as "due", the *Visit length* input caps at 12 h in the web (runtime 24 h), *Plan a day with these jobs* sends every open job.
- Mileage proposals from the planner appear only when active vehicles exist, use the first active vehicle, and write nothing.

## Month-end close

- **Run on fakes only**: unit tests on the in-memory OneDrive (`services/runtime/tests/test_month_end.py`) and the e2e
  spec on the test runtime (`apps/web/e2e/month-end.spec.ts`), never against a real OneDrive or mailbox. How long a run
  takes on a large real book through Graph is unmeasured; it reads the whole ledger and every bank line once.
- **Closing does not lock anything.** Nothing stops a receipt, bank line or undo being dated into a closed month: the
  app detects it afterwards (snapshot hash), says what changed with before/after figures and offers a re-close. The
  snapshot and close record are plain files in the user's OneDrive: not signed, so an edit made there by hand would be
  reported as a change, or could forge a record.
- Bank coverage is inferred from the dates of the lines in each imported statement (statement files carry no period).
  A run of up to 3 days without a statement at a month edge or between two statements is taken as days without
  transactions; a longer quiet spell shows as a missing statement. Balances are compared only between consecutive
  statements of one bank, and only when both carry running balances. Banks are told apart by the file name
  (`<date>_<bank>.csv`), so two accounts at one bank are treated as one.
- There is no suspense account in the chart: "uncategorised" means a balance on `7999 Sundry expenses`, where costs
  with no better category go. Duplicates are the same counterparty, amount and day; "unusual" is over 3× the
  supplier's median of at least three earlier purchases and £100 over it. Rules of thumb, not an audit.
- Outlook is only read in a dry run (what intake *would* copy), and only when the app says intake is on; copying is
  still the user's *Check now*. Documents in `00 Inbox` always block, because their dates are unknown until scanned.
- Cards expire after 15 minutes and are not stored; reloading the page shows the last run without its cards (run again).
  The VAT step shows the boxes for the period the month ends; filing stays on the VAT page. Corrections to a submitted
  period follow the existing Undo rule; anything else (HMRC's error-correction rules) is not handled.
- The balance sheet is the trial balance by account code with the profit to date in place of retained earnings; no
  opening balances, accruals or prepayments.
- The phone is read only (the last run, its summary and changes since the close) and its widget tests were written in
  this branch and not run here (no Flutter SDK); the web streams the steps, the phone does not.

## Load sample books

- **Never run against a real OneDrive.** *Load sample books* (`POST /books/sample`) and the seed it runs have only run on the in-memory fake OneDrive (`test_sample_books.py`, the e2e spec). **How long it takes against Graph is unmeasured.** On the fake the whole seed makes about 11,300 storage calls (most of them folder listings and reads behind each approval), and each is roughly one Graph request, so at a few tenths of a second each it could take well over half an hour, more than a token lasts; throttling (429s are retried) is untested there. (`tools/seed_demo.md` said "several hundred Graph calls"; corrected.)
- The Graph token expires after about an hour and the runtime cannot refresh it. The page hands the runtime a fresh token every four minutes and whenever the run says it needs one; if the page is closed, the run waits ten minutes, then stops, and the next press (or visit to Home) carries on from the recorded step. Resuming was checked on the fake by refusing the token at, and right after, every one of the 710 writes of a run (1,420 runs, each compared with the books the CLI writes): the first pass found 11 failures in 6 kinds of two-write action, all now repaired and each kept as a named test (an approval posted but not saved, a filed document not yet recorded, an emailed receipt copied but not recorded, a sent invoice's PDF, a filed statement whose lines were not stored, a payment's entry without its record or its record without its line match, a rule coding posted but not saved). A refusal at a read or listing between writes, and a second stop in the same step, were not swept.
- `test_sample_books.py` waits for the background run to stop (an event the run sets), not for a fixed number of
  polls; the old polling budget lost the race on loaded machines (`docs/reviews/known-fixes/REVIEW.md`).
- The background run lives in the runtime process. Progress is in the user's own `_System/sample_seed.json` (the runtime still stores nothing); with more than one runtime process, a run that went quiet is taken over after three minutes without progress.
- The documents are drawn by the evals' renderer (`evals/harness/render.py`, DejaVu Sans Mono in the image); the Inbox documents are read for real by the account's AI only when someone presses *Scan*. The business name in Connect is not set for the user: set it to *Bramblewood Joinery Ltd* before scanning, or sales may be read as purchases.
- The runtime image now carries `tools/seed_demo.py`, `evals/gold` and the renderer (fictional data only). The Docker test used to keep `evals` out of the image so that test mode's stub AI could never read receipts there; instead `ACCNOMOS_IMAGE=1` is set in the image and test mode refuses to start under it. The image was not rebuilt in the session that changed it.

## Demo sandbox (no sign-in)

- **Live on the production server** (`https://accnomos.com/demo`; the 4 Nov 2026 audit ran every demo flow on it, `docs/reviews/final-audit-4nov/REPORT.md`). `DEMO_MODE=1` (`services/runtime/app/demo.py`) is covered by `services/runtime/tests/test_demo.py` (a small stand-in snapshot) and by `apps/web/e2e/sandbox.spec.ts`, which runs the real seed: start from the landing, approve a receipt, the VAT return filed to a stand-in for HMRC's sandbox (and, in a second test, the simulated fallback), Reset demo, and leave to sign-in.
- **Seeding time, measured honestly:** the full seed plus the six pre-read documents took **125 s** on a 2-core machine shared with other builds (load average ~36), and the seed alone 68 s at a similar load. It was not measured on an idle machine, so the "about 4 s" figure in the brief is unverified here. That is why it runs once a day in a background thread, started by the first `/health` request and each session gets a copy (about 7 µs each: the file bytes are shared, only the dicts are copied). The first visitor after a restart or after midnight waits for it.
- **Six documents in Review were not read by a model.** They carry the seed's gold reading (model `seed:gold-reading`, as every seeded document does), so a visitor can review and approve at once. Scanning the other 19 in `00 Inbox`, Ask and the planner use the AI the server is configured with, at the owner's cost; nothing stops a visitor using it within the rate limits.
- **Nothing in a demo goes to HMRC**: filing is greyed out there as it is for customers, and the bridging file works. (Builds made with `NEXT_PUBLIC_HMRC_SANDBOX=1` still have the flow against HMRC's sandbox, with a simulated fallback; docs/HMRC_SANDBOX_DEMO.md has one live run.) Mail is recorded and never sent ("Sent (demo — not actually sent)"). Companies House and the VAT-number check are off.
- **Sessions are in one runtime process's memory.** A restart ends every demo, and with several runtime processes a session would exist in one only. The limits (200 sessions, 2 h idle, 20 MB per session, 512 MB in all) are per process.
- The demo's mailbox, Outlook address book and calendar are small fictional stand-ins (two messages, two contacts, one event), not the seed's.
- **Bill pay in the company demo (added 11 Nov 2026, `app/demo_recent.add_bill_pay`):** three fictional supplier bills, unpaid on account, each supplier's PayPal email saved as if the owner had typed it: one due on the demo's today (*Due today › Approve payment*), one *approved in advance* for 5 days later and one planned for PayPal 12 days later (so Home shows *Upcoming PayPal payments*). The approval in advance is written by the seed directly, because `billpay_schedule.approve` refuses while PayPal is not connected, and the demo starts unconnected. Two recent sample sales are recorded as paid into 1240 PayPal clearing (£3,300), so the books cover the £393.60 due and no shortfall warning shows; this is a books figure, not a PayPal balance. Autopilot is off and the approved bill falls due days after a session ends, so opening Home or Purchases (`POST /billpay/run`) pays nothing (`tests/test_demo_billpay.py`). Paying needs the visitor to connect PayPal first; on a server in direct mode that is the server's own PayPal sandbox account, and a payout goes to the supplier's `@example.com` address (reserved, so it stays UNCLAIMED in the sandbox; PayPal returns it after 30 days). Without direct mode a demo refuses to pay and says so. The bills are images, so the card says the payment details printed on them could not be checked.
- **Android has *Try the company demo* and *Try the personal demo* on its Welcome screen** (0.3.18+): its own demo session over the runtime's demo API, with Graph calls pointed at `/demo/graph/`. A bank connected in the web demo does not show in the phone's demo (separate sessions). On the emulator (4 Nov) the VAT tab of the company demo opened on *Jan–Mar 2025* with every box at £0.00 (it read a `due_period` hint the periods list never sent and fell back to the oldest open period) and the More screen's demo card said "nothing is sent to HMRC" while the VAT card files to HMRC's sandbox (`docs/reviews/final-audit-4nov/REPORT.md`, A1 and A2). Both fixed the same afternoon: `GET /books/vat/periods` now names the period due next, which the released 0.3.19 APK reads, so it opens on Jul–Sep 2026 once the API is deployed; the card's new wording reaches the APK at the next build.

## Spending, cheaper options, shopping list

- **Only the user's own books.** Price comparisons cover suppliers already in the ledger, from the line items of approved receipts and bills. No shop, marketplace or price site is searched or scraped. A live price search is an interface (`app/price_search.py`) switched off by default (`PRICE_SEARCH_PROVIDER` empty); the only provider that exists is a test fake, which refuses to run outside test mode. No real provider has been chosen, wired or tested, and the UI says "Live price search is off".
- **Line items are only as good as the reading.** Entries posted by hand or by a bank rule have no lines; a reader that misses a pack size ("6 pack") makes the price per item six times too high. Normalisation is regular expressions for mm/cm/m, g/kg, ml/l, "pack of", "6x1.5L", "10pk", "pair" and 17 colour words; feet, inches, "dozen" and brands are not understood, and units written as words ("fifty metres") are not read.
- **"Same product" is narrow by design.** Code joins only the same name words, size and colour; two names are joined only by the user, or by the model where code's size rules agree, and the model's view is never stored. The model's same-product judgement has run on the test stub only. Equivalence allows a different colour (noted) but not a different measure or a width more than 10 % off.
- **Savings are hindsight, not a forecast.** "Could save" is (average paid − lowest paid in the books) × the usual monthly volume over up to 12 months; it ignores delivery, minimum orders, stock, quality and price changes since. A live offer's saving (when a search is on) is labelled with its source and time and says to check it before buying.
- **Spending summary**: the figures are code's; the model's words pass Ask's number check (every figure must be in the facts; a previous-period figure must name its period), so it shares Ask's limits: a figure that exists in both periods cannot be told apart. Recurring and unusual rules are fixed thresholds (3 months, £100, 3× the median), not learnt. Spend is before VAT. Run on the stub model only.
- **Voice**: "Remember to order 2-inch bolts for the Hendon job" is tested through `/books/ask/voice` with a stubbed transcription and test mode's pattern-based intent stub, not with the speech-to-text model or a real model (so is "Andy did 2 hours overtime at double time on the Hendon job", in `tests/test_stt.py`, through faked the model and the local speech-to-text model replies); how well the local open-weights model or Spark fill `item_text` and `job_ref` from such sentences is unmeasured. A size in inches is part of what the item is (2-inch and 3-inch bolts are different products), not its unit of price.
- **Shopping list**: one list per books folder, at most 300 items, rewritten whole (an ETag conflict re-reads and retries). Turning it into a purchase order or a supplier email is not built; the buttons are disabled. Android has no screens for these features.

## Files, Books.xlsx, dashboard

- Books.xlsx has never been opened in Excel from a real OneDrive.
- **`POST /books/export` has run on fake storage only** (unit tests plus one e2e export of a single posted receipt). The zip carries an *index* of the invoice PDFs, not the PDFs themselves, which stay filed under `03 Sales`; the 2,000-file / 25 MB caps are covered by a monkeypatched unit test, not a full-size export. The CSVs have never been opened in Excel from a real OneDrive. The `account.live.com/myapps` revoke link and the OneDrive-folder *Open* link have not been clicked through on a real account.
- **Archive, backups, Clean up, search and the storage overview are untested against a real OneDrive.** Everything in `services/runtime/app/files.py`, `archive.py` and `backups.py` has run only on `FakeStorageProvider` (`test_files_archive.py`) and the test-mode fake behind the e2e specs (`files-manage.spec.ts`). Not measured or tried on Graph: how long the overview's walk takes on a big folder (one listing per folder, at most 8 in flight; a book with years of monthly receipt folders and events is hundreds of listings per visit, and the Files page asks for the overview and the index together, so it walks twice); whether `quickXorHash`/`sha1Hash` are always present in listings (personal vs work accounts differ; without them only same-size files are read and hashed); how moves of hundreds of files behave under throttling (each is one PATCH, one at a time; a run that fails part way records the moves it made, so links follow and Undo puts them back, but if the runtime process itself dies mid-run those moves are not recorded); and large zips (a year's zip and a backup are built in memory, capped at 50 MB and 100 MB, and uploaded in one upload-session PUT, which Graph allows up to 60 MiB per fragment, so a backup between 60 and 100 MB would likely fail). The redirect map only covers moves the app makes; a file the user moves by hand in OneDrive still breaks its Review link, as before. Restore compares bytes, so it reads every `_System` file once to build the preview. The monthly backup runs only from the web app, only on a device where it was switched on, and only when the app is opened in a new month: a month nobody opens the app has no backup. `_Trash` is never emptied by the app and grows until the user empties it.
- With no business settings saved, Home *Deadlines* assumes stagger 1 and now says so (`assumed: true`); the phone sends its saved stagger (or nothing, when none is saved) and shows the same note, linking to Settings. With annual accounting the tiles show "—" and "Annual VAT returns are not worked out yet". `GET /books/deadlines` returns `start_month` normalised to 1–3.
- A provider-level read failure now marks only its tiles `{"error": ...}` (Graph 401/403 still fails the whole request, so the app signs in again); the Android app does not read that marker (not run). A failed pull-to-refresh on the phone keeps the old figures under a "Could not load your figures" line; the tiles are not marked stale.
- The web's AI line (account menu; the signed-out sidebar) says "AI: AI models", "… your own key" or "… on your own computer" from the choice saved on this device (the stub in test mode), and links to `/ai-models`. It does not ask the runtime which provider actually served the last reading: a stale "own computer" choice on a hosted app still says so (and the runtime refuses a base URL that is not on its allow-list). Ask uses the period picked on `/vat` but has no picker of its own.

- **Home dashboard and its summary (`GET /books/home`, claude/dashboard-ui) are tested on fakes;** the summary was worded
  live by the hosted model on the public server on 4 Nov 2026 (`evals/runs/live_checks_2026-11-04/report.md`), but how
  often a real model's wording passes the number check, and so how often users see code's own sentences instead, is
  not measured. The number check is Ask's `KnownNumbers` (every figure must be one of the facts, whole-pound roundings
  allowed); it does not catch a right figure put in the wrong sentence ("£405.00 went out" when it came in).
  Money in and out is from imported bank lines only (transfers and ignored lines left out), so a month without a
  statement shows £0, not "unknown". The Aged card shows the Aged report's figures, which still count a sales invoice
  marked paid by hand with no payment recorded; the Today tile does not, so the two can differ. The Income Tax card
  uses standard update periods (5 Jul, 5 Oct, 5 Jan, 5 Apr; due the 7th of the next month), not calendar periods,
  and shows for every sole trader and anyone with a property, whether or not their income is over the MTD threshold.
  The deadlines were checked through gov.uk search results (gov.uk itself does not resolve from this environment).
  Payroll's "next run" is the month after the last confirmed run; the pay date is shown only for a prepared run.
  The cheaper-options line calls `GET /books/prices` on every Home visit. The Android app shows only the summary card
  from this endpoint; `flutter analyze` and `flutter test` were not run for it (no Flutter SDK in that session).

## App shell (claude/app-shell)

Review: `docs/reviews/app-shell/REVIEW.md`.

- **The live-site cause is inferred, not reproduced on the live site.** The owner's signed-in `/accountant` showed the
  signed-out sidebar with no menu bar. In code that state needs "this device is signed in" (`lib/signed-in.ts`) to be
  true while MSAL returns no account (TopBar returned null). The old sign-in test counted any `msal.*` key but
  `msal.version`, and MSAL 5.26 names its keys `msal.3.account.keys`, `msal.<clientId>.active-account-filters` and so
  on, which always passed; MSAL 5 also encrypts its localStorage cache with a key in a session cookie, so after the
  browser is closed it cannot read its own accounts (read in @azure/msal-browser 5.26, dist/cache/LocalStorage.mjs).
  The e2e spec reproduces that state with the test sign-in, not with real MSAL; no real Microsoft account was used.
- **The MSAL timeout handling has run only against the test sign-in's fake `timed_out` error** (`app-shell.spec.ts`).
  With real MSAL, two silent requests that time out at once each start an interactive redirect; MSAL refuses the second
  (`interaction_in_progress`), which then shows as that page's error until the redirect returns. The five-minute
  guard is per tab (sessionStorage).
- **The accountant link** shows only on a device where that account's portal has listed at least one client; an
  accountant on a new device reaches `/accountant` from the public Accountants page first. Nothing checks with Microsoft
  in the background, by design (it would need `Files.Read.All` on every page).
- **Back up now and earlier files have run on fake storage only** (`test_full_backup_previous_files.py`, the test-mode
  fake in the e2e). The full backup lives in `Accnomos Backups/` *inside* the books folder: a personal account's
  `Files.ReadWrite.AppFolder` reaches only `Apps/Accnomos`, so a backup outside it would need a wider permission. It is a
  separate top-level folder that Archive, Clean up and moves leave alone, not a separate OneDrive location; deleting the
  whole Accnomos folder deletes the backups too. Documents themselves are not copied (the index lists them; OneDrive
  keeps their versions). There is no retention for full backups. Progress is per step (five steps), not per byte; the
  `_System` zip is built in memory under the same 100 MB cap as the dated zips.
- **Scanning one document at a time** (Review's progress and time limit) has run only against the test-mode stub,
  with a slow reading simulated by holding the request in the browser. Against a real model, each document is now its
  own request (the server's model chain per call is unchanged); a reading that passes its 2-minute limit carries on in
  the runtime, but if the browser tab is reloaded the app no longer tracks it (the card still appears in Review).
- **Earlier files** are matched by path to what the books point at (proposals' files, bank statements' lines). A file
  the user renamed or moved by hand in OneDrive after it was read shows as "not read"; reading it again gives a
  DUPLICATE check in Review, so nothing is posted twice, but the user sees it offered. Only 00 Inbox, 01 Receipts and
  02 Needs a look are looked in.

## Profiles (linked accounts)

- **Never run with real Microsoft accounts.** Linking several accounts, switching and *Sign out of this one* have run
  only against the test sign-in (`apps/web/src/lib/msal-test.ts`) and the runtime's per-token fakes
  (`apps/web/e2e/profiles.spec.ts`, `services/runtime/tests/test_profile.py`). Real MSAL's multi-account cache, a
  personal and a work account side by side, `logoutRedirect({account})` with another account still signed in (it may
  end the Microsoft web session for the other too), and consent prompts per account are untested.
- Two real OneDrives with a profile each have not been tried; `_System/profile.json` has only been written to fakes.
- The business details this browser keeps are swapped per account in `localStorage`; a second tab open on the other
  profile during a switch is not handled (it keeps the old copy until it reloads). HMRC must be connected again after
  every switch, by design.
- Home shows the VAT tile and the (all-VAT) Deadlines card only for a VAT-registered business: `GET /books/dashboard`
  reads `_System/profile.json` and answers `vat_applies` (an unreadable profile counts as the default, a VAT-registered
  company, so VAT shows). Before the dashboard answers, the web uses the profile it last read on this device. Customers
  and Suppliers in the menu open the same Contacts page (it has no filter yet).
- Several menu pages are being built elsewhere (`/sales`, `/purchases`, `/accounting/*`, `/self-employment`, `/personal`
  and others); the menu shows each only once its page is in the build, so today those groups are shorter.
- Android has one account at a time (*Switch account*). Its More screen leaves out Invoices and Payroll for personal
  books and mentions VAT under Reports only when the books have it (`GET /profile` features, read when the tab first
  opens: after *Switch account* it follows the new books once the app restarts, or the tab is rebuilt), and Home drops
  the VAT tile on `vat_applies=false`. The bottom bar's VAT tab is still there for every profile (its screen answers
  with the runtime's sentence for books without VAT). `flutter analyze` and `flutter test` (279 tests) pass, on
  Flutter 3.47.8 in a Linux container; not run on a phone.

## The closed waiting list

People could join a waiting list until December 2026. No page or route adds to it any more. The list stays a file on the
server for the owner to count, export and erase (`python -m app.early_access`, `docs/PRODUCTION.md` § 6). Accnomos has
sent none of the people on it an email.

## Accountant collaboration

Branch `claude/accountant`; review in `docs/reviews/accountant/REVIEW.md` (gates on that branch, 28 Oct 2026: runtime
1432 passed, connectors 63, e2e 255 passed / 58 skipped, `flutter test` 274). **Nothing here has called Microsoft Graph**:
every sharing call ran against httpx mocks shaped like the Microsoft Learn examples, or the test-mode fake sharing world.

- **Sharing the personal app folder is documented, not tried.** `driveItem: invite` lists `Files.ReadWrite` as the least
  privileged scope and forbids permissions only on a personal drive's *root* item; the app folder (`Apps/Accnomos`) is not
  the root, and the app-folder page says it "supports all the standard item operations". So the web asks a personal
  account for `Files.ReadWrite` (the whole OneDrive) when they invite someone. If Microsoft refuses anyway, the client is
  told to share the folder in OneDrive by hand and record it ("I shared it myself"), or to use a work account; a
  dedicated shared folder outside the app folder is **not built**.
- **A view-only accountant's write access to `_System/queries`** is a second permission on a subfolder of a folder shared
  read-only. OneDrive documents path-addressed items and per-item permissions; whether a child can be given more than its
  parent on a personal OneDrive has not been tried.
- **`sharedWithMe` is deprecated** and "will stop returning data" after November 2026, with no documented replacement
  (Microsoft Q&A says so). The portal also lists client codes the accountant adds by hand (from the invitation email);
  after November it depends on them. `?allowexternal=true` (other tenants) is sent; cross-tenant and personal ↔ work
  sharing (a personal-account client, a work-account accountant) has not been tried.
- **Identity**: the audit names the accountant by the email Graph `/me` gives for their token (needs `User.Read`, which
  sign-in asks for). A ledger event's `approved_by` still comes from `X-User`, as everywhere, so an accountant's approval
  is attributed by the audit line, not by the event. In test mode the identity is `X-User`.
- **Read-only** is enforced by the runtime for a view-only open (403 before Graph) and by the client's OneDrive permission
  otherwise. Inside a client the browser token has `Files.ReadWrite.All` (queries are writes); the accountant's app
  registration must allow `Files.Read.All` and `Files.ReadWrite.All`, not yet added in Entra.
- **The portal summary is the client's own word**: name, kind and VAT stagger come from the profile the client saved in
  Settings › Your accountant (pre-filled from that device's business details); without one the portal shows the folder
  name and "Not set by the client". Annual VAT accounting is not worked out. **MTD for Income Tax deadlines are not
  shown**: gov.uk could not be reached from this session (blocked by the network policy), so the dates could not be
  checked against the official source and were left out. "Last activity" reads only this and last month's audit files.
- The browser's previews and file links inside a client read `/drives/{d}/items/{i}:/…`; the test-mode Graph look-alike
  does not serve that address, so client previews are untested. Upload to Inbox and onboarding refuse inside a client.
- Revoking stops future access; copies an accountant downloaded stay with them (the consent text says so). Microsoft
  sends the invitation email (`sendInvitation: true`); its delivery and wording are Microsoft's and were not seen.
- Android shows who has access and the query threads, read-only (More › Your accountant); answering is on the web.

## Reports and exports

- **Nothing has been test-imported into Xero, QuickBooks Online, Sage 50, Sage Accounting or FreeAgent.** Each import file
  follows the vendor's published template as checked on 28 Oct 2026 (golden files in `services/runtime/tests/fixtures/exports/`
  hold the headings and first rows exactly). Re-checked against the vendors' own help pages on 28 Oct 2026 in
  `claude/sales-exports-fix` (read through a page-reading service: this container cannot reach the vendors' sites, and
  Xero Central's articles mostly render only in a browser). How each was verified:

  | File | Checked against | How sure |
  |---|---|---|
  | Xero manual journals | central.xero.com/0/article/Add-import-and-post-manual-journals (-UK, -AU, -NZ, -US) would not render; headings as copied by Sequence (docs.sequencehq.com), clickentry.co.uk and Packt's *Efficient Accounting with Xero*; "debits positive, credits negative" also in Xero's API docs | **not confirmed by Xero**: download the template from a Xero demo company and compare before relying on it |
  | Xero contacts | central.xero.com/0/article/Import-contacts-into-Xero (column names, rules) | official; the full heading row comes from Xero's download, which we could not fetch |
  | Xero sales invoices | central.xero.com/0/article/Import-customer-invoices-UK (read 28 Oct 2026: required ContactName and InvoiceNumber, one row per line, DD/MM/YYYY, tax display names, every column we write is named there); the heading row's order as copied from SalesInvoiceTemplate.csv (notestoself.dev, syslumelab.com) | rules official, row order secondary |
  | Xero bills | central.xero.com/0/article/Import-bills-and-credit-notes-UK (would not render; its search snippet confirms DD/MM/YYYY and one reference per bill); headings as BillTemplate.csv downloaded by kedgework.com and counted by getutilly.com (26 columns) | secondary |
  | Xero bank statement | central.xero.com/0/article/Import-a-CSV-bank-statement | official; Xero maps columns at import |
  | Xero chart of accounts | central.xero.com/0/article/Import-a-chart-of-accounts-UK would not render; the nine columns as a Xero training manual (ajc-vanuatu.com) and accountantmaster.com list them; UK account types and tax names from central.xero.com/0/article/Chart-of-accounts-templates-in-Xero-HQ-UK (read) | secondary headings, official tax names |
  | QuickBooks journal entries, invoices, bank, chart of accounts, customers, suppliers | quickbooks.intuit.com learn-support articles, re-read 28 Oct 2026 (UK journal, invoice, chart and contact-fields articles; the bank article only in its US version) | official; QuickBooks maps columns at import, and its sample files were not downloaded |
  | Sage 50 audit trail, nominal records | gb-kb.sage.com 250321114601443 and 250321114606157 (21 Mar 2025), 200427112601918 | official |
  | Sage 50 customer and supplier records | first nine columns with the names gb-kb.sage.com 220225121155067 gives (renamed on 28 Oct 2026 from older labels; Sage maps columns at import either way); the supplier column B name is not printed there | official, except "Supplier Name" |
  | Sage Accounting journals, contacts | gb-kb.sage.com 222001000100916 (13 Feb 2025) and 240701101019900 (8 Oct 2026) | official |
  | Sage Accounting chart of accounts | ie-kb.sage.com 222001000100819 for the five headings; the UK page names the columns but not the UK tax-rate words, so "Standard / Lower / Zero / Exempt / No VAT" is our guess | headings official (Irish page), tax words unverified |
  | FreeAgent bank statement, contacts, invoices | support.freeagent.com 115001222564, 115001222864, 36670919996050 | official; the invoice importer is for Practice Partners only, and whether a multi-line invoice repeats its invoice columns on each row is not stated (we leave them blank after the first) |

- **Account mapping defaults are ours.** Xero's UK default codes come from two third-party lists that agree, Sage 50's from a
  v26 list and Sage's control-account article, QuickBooks' Debtors/Creditors from Intuit; the QuickBooks detail types for
  equity and overheads ("Owner's Equity", "Office/General Administrative Expenses") and the Xero tax names for zero-rated and
  exempt income are standard names we did not see on a vendor page. The bank account always needs the user's choice
  (quality "check"); Xero may refuse bank accounts on manual journals (not confirmed on a Xero page), so its file says to bring
  bank lines in with the statement file.
- **Journals carry no VAT code** so the new package does not count VAT already on Accnomos's returns. Bank files are the
  books' 1200 Bank entries, not the bank's own statement lines. Credit notes are in no invoice file. The Sage 50 file puts the
  single VAT control account on 2202 VAT Liability.
- **VAT reports:** box wording is HMRC's VAT Notice 700/12 (sections 3.2–3.10, page updated 19 Dec 2025) and the digital-links
  trail follows VAT Notice 700/22 paragraph 3.2.1 (updated 1 Apr 2022), both read on gov.uk on 28 Oct 2026. The return is the
  same calculation the VAT page submits: `compute_vat_return` under standard accounting, and the VAT scheme engine
  (`app/vat_schemes.py`) when cash accounting, the flat rate scheme or annual accounting is set (since
  `claude/sales-exports-fix`; tested with the flat rate). VAT detail, digital links and the VAT reconciliation still list
  entries on the invoice basis and say so under a scheme. No EC Sales List: since
  2021 only Northern Ireland goods sold to the EU need one, and the books record no NI/EU movements (boxes 2, 8, 9 are 0).
- **Reports are not statutory accounts.** No year-end close, accruals, prepayments, depreciation or stock: the balance sheet
  shows earlier profit as one brought-forward line. Fixed-asset schedules, budgets, tracking, the cash-flow forecast,
  sales by item and payroll reports exist on their own pages but are **not yet registered in Reports & exports**: the
  registry's optional hooks (`app.accounting_tools.reports`, `app.sales_purchases.reports`, `app.payroll_reports`
  registering itself, `app.income_tax.reports`) name modules those features did not create, so nothing is listed for
  them. Bank reconciliation reads the Bank page's matching against 1200 Bank
  only. Debtor and creditor days are simple ratios. The general-ledger exceptions are fixed rules (round £100s from £500,
  weekend dates, approval over 90 days late, no account code, unexpected sign), a prompt to look, not findings.
- Run on fake storage only (unit tests and the e2e spec); no PDF or XLSX has been opened in a real viewer other than by the
  tests' parsers, and nothing has been saved to a real OneDrive.

## Android

- `flutter analyze` is clean and `flutter test` passes (27 Oct 2026, incl. the payments sheets and Add from phone at 360 dp, now also the company look-up, VAT check, contact edit, review VAT gate and duplicates sheets at 360 dp); both now run on every Android merge; 0.3.4 adds the parity suite (bank-rule sheet, Your-data export, audit filters, web-link rows at 360 dp). Page-by-page parity: `apps/mobile/PARITY.md`. The app has run on one real phone (the owner's, 4 Nov 2026, APK sideloaded) and on the emulator; not on other phones.
- Bank rules can be added, edited and deleted on the phone (0.3.4); rule order, CSV upload, choosing between several matches, *Post as payment* and reconcile stay on the web behind "Do this on the web" rows. A Bank-page match still posts nothing until confirmed. No credit-note PDF/email/void, and no statement of which bill a supplier credit note will link to, on the phone.
- Settings › Your data exports everything (`POST /books/export`, fake storage only in tests) and the audit trail has the web's who/what/date filters; only the CSV download stays on the web.
- **Play signing hash → Entra: registered 27 Oct 2026.** Play re-signs with Google's app signing key (SHA-1 `54:C9:BB:EE:…:42:B0`), whose MSAL hash `VMm77tAADe8/UZxWIvqfRmMiQrA=` the owner added in Entra (Android platform, `com.accnomos.app`). Release builds from 0.3.1+4 carry it (`tools/build_release.ps1`; checked inside the 0.3.1+4 bundle). Builds up to 0.3.0+3 carried the debug hash and could not sign in from Play. Sign-in on a Play install has **not yet been tried on a real phone**. `broker_redirect_uri_registered` stays `false` (browser sign-in, no broker).
- The phone sends its saved VAT stagger (or custom start month) on every VAT call — VAT return, periods, dashboard, reports and Ask — and shows the assumed-quarters note on Home when none is saved. Covered by `apps/mobile/test/vat_stagger_test.dart` (mock transport); not yet run against a real runtime with a non-1 stagger.
- The API key for the hosted model is not in secure storage (`flutter_secure_storage` is the TODO in `apps/mobile/lib/services/settings.dart`).
- On the phone, Payroll is read-only and Bank only confirms matches the runtime is sure about. Reports (More → Reports: P&L, aged, VAT, trend, *Save to 07 Reports*) is a thin client over `GET /reports/*` with no offline copy. No HMRC filing on the phone (the VAT check only reads, on a tap).
- Mic on Ask records WAV and calls `/books/ask/voice`; used on the owner's own phone on 4 Nov 2026 (no log committed), on no other device.
- *Add from phone* (0.3.2) opens the system contact picker and reads name, emails, phones and postal address from each returned contact URI only: no `READ_CONTACTS` in the manifest, nothing written back to the phone. Covered by widget tests with a mocked picker and by runtime tests for `POST /contacts/import-phone`; the picker grant, repeated picks and the sheet have not been run on a real phone.

## Public website and "Ask about Accnomos"

- **Signed out, `/` is now the landing page** and the sample Home moved to `/try` ("Try the sample books"); signed in,
  `/` is Home as before. `/`, `/how-it-works` and `/privacy` use the public shell (top menu, footer, chat) until the
  device holds a Microsoft sign-in (the same `localStorage` test as `useSignedIn`, also run before first paint so an
  owner does not see the landing page flash). Every screenshot on the landing page is a crop or resize of a real one
  (`docs/submission/shots/`, `apps/mobile/screenshots/`; `apps/web/scripts/marketing-images.py`), from test mode with the
  fictional sample books: some show `accnomos-test-stub` as the model, and the captions say test mode. The Android
  screenshots are from an emulator, signed out, showing the app's labelled samples.
- **The chat (`POST /public/chat`) has run only against the test-mode stub and a fake model in unit tests; it has never
  been called against the local open-weights model on the live Spark.** Its answer quality, its latency there (Ask takes ~16 s median on
  the local open-weights model) and whether the local open-weights model honours the strict JSON schema for it are unmeasured. Load on the Spark is capped at two
  concurrent chat calls per runtime process, with a 60 s timeout; past that the visitor gets the matching note quoted as
  written.
- **Guards are code, but retrieval is keyword overlap**, not embeddings: `public_kb.md` sections carry a `Keywords:`
  line, and a question matching no keyword or title word gets the fixed reply (with `PUBLIC_CONTACT_EMAIL`) without a
  model call. A real question phrased in words the notes don't use is refused too; the remedy is adding keywords. The
  role-change filter is a regular expression over common phrasings ("ignore previous instructions", "you are now",
  "act as a", "system prompt" and similar); a novel phrasing reaches the model, which sees only the retrieved notes and a
  strict prompt, and an answer that mentions its instructions is dropped. Links and e-mail addresses other than
  `PUBLIC_SITE_HOSTS` and the contact address are stripped; answers are cut to 700 characters at a sentence.
- The chat logs nothing about questions (the module has no logger; the security middleware logs only the path of an
  unhandled error), but web-server access logs still record IP, path and time as for every request. Its rate limit
  (`PUBLIC_CHAT_PER_MIN`, default 6) is per process like the global one. One question at a time: no conversation
  history is sent, so follow-ups like "and on Android?" are answered on their own words.
- `public_kb.md` is curated by hand from the docs; nothing checks that it stays in step with `README.md` and this file.
- **Unfinished-product wording is checked twice.** `e2e/public-wording.spec.ts` reads every page's DOM text, title,
  description and labels, signed out and in (not the pixels of screenshots), and CI scans every file of the production
  export (`scripts/prelaunch-words.mjs`) for "coming soon", "beta", "launching", "early access" and hackathon wording.
- **PayPal, bank feeds and eBay are left out of the public pages and the pricing table** unless the web build has
  `LIVE_PAYPAL`, `LIVE_BANK_FEEDS` or `LIVE_EBAY` set, and the server refuses to connect a customer to a provider's test
  service (`app/sandbox_services.py`). None of the three has run with live credentials.
- **Site layout (28 Oct 2026, `docs/reviews/site-layout/REVIEW.md`).** `/terms` also uses the public
  shell signed out. The landing page names landlords and personal finances because the books and the Personal page
  serve them today. Its text comes from
  `docs/marketing/COPY.md` (written by the hosted model), checked line by line against the code; four lines were corrected
  where the deck claimed more than the code does (pricing in the app, "no" to model training whatever the provider,
  an always-independent second reading, an overtime rate on timesheet cards). **The terms of use (rewritten 21 Dec 2026 for paying customers) were written from this repository's docs, not by a lawyer.** MTD dates and thresholds are
  deliberately not stated on the page: gov.uk could not be reached from the session that wrote it, so nothing there
  depends on a rule that was not checked. The "before" screenshots were taken from the `site` branch (the exact export
  Plesk serves at accnomos.com) served locally, because accnomos.com itself was blocked from that session; with no
  runtime reachable they also show the "reader isn't answering" strip, which the live site would not. Lighthouse was
  run on a local production export behind a local gzip server (mobile 96 performance, 100 accessibility; desktop 100,
  100), not against accnomos.com behind Plesk. At integration (after `claude/batch-tax` reached `main`) two lines were
  corrected: landlords' property income figures and flat-rate VAT are in the build now, and only sending payroll (RTI)
  to HMRC is missing, not the FPS and EPS files.

## Video footage and how-to screenshots

- **Everything in `docs/howto/img/` was recorded from the test-mode build** (`tools/video/`, 29 Oct 2026) on the demo
  sandbox's fictional books: a stub stands in for every model and the demo simulates HMRC. The first hackathon's video
  scripts, footage and title cards were removed from the tree on 11 Nov 2026 (git history keeps them). Its later edit
  (4 Nov) used live takes on `accnomos.com` for the in-app model switch, Ask, a timesheet card and the TrueLayer sandbox
  bank feed, with the HMRC sandbox test user's password blurred; its voice-over was a text-to-speech voice made on our
  own server, not an AI model in the product.
- Captures hide one test-mode element: Home's summary card ("Test stub summary … (accnomos-test-stub)"). Proposal cards
  in the demo still say "Read by the hosted model" and "seed:gold-reading": that is the seeded demo data's label, not a live
  reading.
- That video's eval card showed "Bank lines coded to the right account 91.6 % of 459" at the owner's request; the local
  open-weights model run behind it (`evals/harness/bank_ai.py`) has no committed `evals/runs/bank_ai/summary.json` on `main`
  (checked 29 Oct 2026). Every other figure on the card was from a committed summary or report.
- The title-art step (`tools/video/muse_images.py`, an image-generation model) was written to run on the owner's PC and
  never ran in the build sandbox; its request was built from the provider's documentation and tested on stubbed HTTP only.
- 24 of the 54 how-to screenshots found no named control and show the whole page; steps that happen outside the app
  (Microsoft consent, HMRC sign-in, Basic PAYE Tools) show the app's side only (`docs/howto/img/SHOTS.md`).

## Security and deployment

- Single-worker limits: the **rate limit is per process** (in-memory buckets, cleared on restart; several replicas would each allow the full rate) and the relay's spent-state set is per process, hence one relay worker (`deploy/Dockerfile.relay`).
- The Graph provider's `_safe_path` raises a plain `ValueError`, so a hand-edited unsafe path in the user's books returns a 500 with a correlation id, not a 400 (nothing can escape the folder either way).
- Deploy files are checked by config tests only: images not built, `docker compose up` and `nginx -t` not run, `.htaccess` not tried on Apache/Plesk, base images pinned by tag not digest, nothing tried against live `api.accnomos.com`. `Permissions-Policy` lists the deprecated `interest-cohort`.
- No authentication of callers beyond holding a valid token; `X-User` is not checked against the token. No script CSP on the web app. The AI key and HMRC tokens live in browser storage, readable by an XSS on the web origin. Prompt injection beyond file names is only mitigated by checks and approval.
- The shared `.venv` on the Spark can hold editable installs from another checkout; run `uv sync --all-packages` in the checkout you serve from.

## Testing and process

- The web has no unit tests; pages are checked by `pnpm run build` and the Playwright suite. The e2e suite runs on GitHub as the `e2e` job of `.github/workflows/ci.yml` on every push and PR (first green run 28 Oct 2026, `docs/reviews/ci/REVIEW.md`); its fake calendar is seeded but no e2e flow uses it. The suite does not prove real MSAL, Graph, HMRC relay or model accuracy.
- The receipt-crop image model response fixture `services/runtime/tests/fixtures/sam_response.json` is a captured live reply (4 Nov 2026) with the mask payload shortened.

- **Calendar (Outlook through Microsoft Graph), added 4 Nov 2026.** Calendar lists the next two weeks, adds and removes events (removing asks first), and "Add to calendar" / "Add all deadlines to my calendar automatically" put the books' deadlines (VAT, MTD Income Tax, Self Assessment, CIS, a pay run to confirm, unpaid sent invoices) in as all-day events with a reminder at 9:00 the day before. `Calendars.ReadWrite` is asked for on first use. Each event Accnomos writes carries a single-value extended property (`AccnomosKey`), so a sync updates a moved date and never duplicates; deadlines the books no longer have are removed only while still ahead. Tested against fakes and Graph shapes from Microsoft Learn (httpx mock transport) and in the demos; not yet run against a real Outlook calendar. "Automatically" means when Home opens on a device where you are signed in, if the last update is over six hours old; there is no background job.

## Plans, billing and the admin area (web and Android, 11 Nov 2026)

- The pricing page, Settings › Plan & billing, the 402 limit dialog, the admin area and the Report a problem forms are
  built against `docs/billing/PLANS_AND_CONTRACT.md` and are tested only against fakes (the web's test-mode fakes and a
  stubbed 402). Nothing here has been run against a real Stripe account, a real Supabase project or the real
  backend endpoints.
- The home page no longer has the waiting-list form; it points to the 3-month free trial. `/join` and its list remain,
  and the privacy page still describes the list.
- The limits table and prices are the contract's; the market comparison on `/pricing` is dated 9 November 2026 and
  should be rechecked before it is relied on.
- VAT returns are listed on every plan as "prepare and export"; filing to HMRC is sandbox only (see the HMRC sections).

## Help centre, support assistant and tickets (11 Nov 2026)

- **Help centre** (`/help`, `/help/<id>`): 14 step-by-step articles in one JSON file (`apps/web/src/content/help/articles.json`), each with a stable id, HowTo structured data and a sitemap entry. The runtime keeps a copy (`services/runtime/app/support/help_articles.json`, made by `tools/sync_help_articles.py`); a test fails when the two differ. The wording was written from the code and the existing how-to guides on 11 Nov 2026; PayPal steps describe flows that have only met fakes (see the PayPal sections above).
- **Screenshots**: the reused ones from `docs/howto/img/` were checked by OCR for AI vendor and model names, and the ones that showed any were not reused. New ones come from `apps/web/e2e/help-shots.spec.ts` (test-mode build, demo sandbox), which replaces model names with "the AI" and hides the model-page footer links before each shot; `tools/help_shots_webp.py` OCR-checks every picture again before writing `apps/web/public/help/*.webp`. Steps without a picture have none: there are no Android pictures (no emulator here), so the Android article has none.
- **The support assistant** (`POST /support/assist`, and "how do I…" questions in the main assistant, typed or spoken) is code only: a weighted word match over the articles picks one, and the answer quotes that article's own steps word for word with its link. No model writes the steps, so it cannot invent one; it also cannot rephrase or combine articles. Below a match threshold it says it couldn't find it and offers a ticket. The thresholds were tuned on about 20 sample questions, not on real users' questions. In the books assistant, a "how do I…" only goes to the help centre on a clear match, so questions about the books ("how can I see my profit?") stay where they were.
- **Ticket card**: the assistant's `create_support_ticket` card is signed like every proposed action and checked on Create ticket (`POST /support/tickets/from-card`); one card makes one ticket (`action_id` is unique). Approving it from the main assistant (tap or a spoken yes) attaches nothing extra; the card's own boxes are where the user ticks recent errors, PayPal details or financial details. Without "financial details", amounts in the user's words are masked (`£•••`) by a simple pattern, which can miss amounts written in words.
- **Recent errors** are the last 10 failed runtime calls this browser tab saw (method, path, status, a short message), kept in memory only; the server's own error events carry no account, so nothing server-side is attached.
- **Tickets** are stored in the account registry: `supabase/migrations/0002_support.sql` (RLS on, service role only). **The migration is NOT applied to the live Supabase project**: until the owner runs it, the Supabase registry answers 404/500 on the support tables and tickets fail with a server error. Test mode and the tests use the in-memory store.
- **Email**: there is no system mail sender. An admin's reply is emailed only from the admin's own mailbox (the same Microsoft or Google sender invoices use, with the admin's sign-in) when "Also email the user" is ticked; if that fails or is unticked, the reply is in the app only and the admin is told. The user is not notified in any other way (no push, no email from a no-reply address).
- **PayPal**: PayPal offers no API for an app to open a PayPal support case for a merchant. Merchant technical support is a web form at paypal-support.com (PayPal's troubleshooting page, read 11 Nov 2026); the Disputes API covers customer disputes only, which Accnomos already uses. So the Support page's **PayPal help** panel shows what Accnomos knows (connected or not, last sync, open disputes from the disputes feature, the last problem a PayPal call reported when the panel asked) and links to PayPal's Resolution Centre, Business help, status page and developer support. "Last problem" is what PayPal said when the panel was opened, not a stored history of errors. The status-page and help links were not checked from this environment.
- **Android**: More › Help and More › Contact support open the web pages in the browser. Not built or run here (no Flutter SDK); the two More tests were updated to the new rows.

## PayPal as the payment handler (11 Nov 2026)

- **Owner decision:** PayPal is the default payment handler. Stripe stays in the code but is hidden: invoice links
  offer PayPal, then PayPal.me; Stripe only with `STRIPE_VISIBLE=1` (or to a user who already linked one, so it can be
  disconnected). Plan billing: superseded on 22 Dec 2026, customers choose Stripe or PayPal
  (`PAYMENTS_PROVIDER=stripe,paypal`). That choice, and stopping a second subscription, are checked against fakes only
  (`tests/test_billing_both.py`); nothing has been sent to Stripe or PayPal.
- **Plan billing on PayPal Subscriptions is checked against fakes only.** `app/billing/paypal_api.py` was written from
  PayPal's published OpenAPI files (Subscriptions v1, Catalog Products v1, Orders v2, Webhooks v1) and pages
  (delayed start, webhook event names), all read 11 Nov 2026, and tested against the fake in `app/billing/fakes.py`
  (`tests/test_billing_paypal.py`). Nothing has been sent to the PayPal sandbox from this code: no credentials were
  available to the branch. The fake's answers follow the schemas; they are not recordings.
- Unverified until a sandbox run: that a `start_time` up to 90 days ahead is accepted and nothing is taken before it
  (the trial is ours, so a subscription made during the trial or a comp starts at its end); that `/revise` accepts a
  switch between a monthly and a yearly plan, and which webhook (we rely on `BILLING.SUBSCRIPTION.UPDATED`) tells us the
  buyer approved it; that `PAYMENT.SALE.COMPLETED` carries the subscription id as `billing_agreement_id` (PayPal's
  samples show it; the schema files do not cover webhook resources); the error PayPal gives when an order is captured
  twice (`ORDER_ALREADY_CAPTURED` is assumed); and that verify-webhook-signature accepts the event spliced in exactly
  as received (done so nothing PayPal signed changes on the way back).
- **VAT:** one flat 20% UK VAT added by PayPal on top of the ex-VAT price (`taxes.percentage`, `inclusive: false`).
  Unlike Stripe Tax there is no address-based tax and no reverse charge for business customers outside the UK, and
  Accnomos does not issue its own VAT invoice for a plan payment: the customer has PayPal's receipt only.
- **Promo codes:** free-month codes work as before (they never touch the provider). Percent and fixed-amount codes are
  refused at a PayPal checkout with "contact us": a PayPal plan override can only change the price for the whole
  subscription, not for the first months. Applying one by hand is an admin task outside the app.
- **Cancel:** PayPal cancels at once (it has no cancel-at-period-end), so Accnomos keeps the plan until
  `current_period_end` (PayPal's `next_billing_time`) and then shows it cancelled (read-only). Subscribing again
  before then starts the new subscription at that date. The admin's "cancel at period end", "resume", "send portal
  link", "apply code" and the user's Stripe summary are still Stripe-only.
- **Storage:** no Supabase change. The PayPal subscription id is kept in `accounts.stripe_subscription_id` and PayPal
  webhook ids in `stripe_events`; the payer id is not kept. The column names are wrong for PayPal until a later
  migration renames them.
- Manage billing opens PayPal's own "automatic payments" page (`paypal.com/myaccount/autopay/`); PayPal has no
  per-merchant customer portal. The top-up is a PayPal order captured by the `CHECKOUT.ORDER.APPROVED` webhook, so a
  top-up shows only once the webhook is set up.
