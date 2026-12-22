# Release notes — Accnomos mobile

## 0.3.24 (30): reminders when a payment is missed

Play "What's new" (about 390 characters):

> If a payment doesn't go through or your trial ends, the app now tells you when you open it. Your books stay viewable
> for 30 days before the account locks, and nothing is deleted. The VAT screen shows clearly that filing to HMRC from
> Accnomos is off until HMRC approves it; you can still download your return on the web for your bridging software.

- Plan messages name accnomos.com in words. There is no button or link to the plan page, because Google Play's
  payments policy doesn't allow one without its external-links programme (`lib/services/store_policy.dart`).
- The welcome screen links only to Privacy; its links to the home page and How it works led on to pricing.
- Replaces 0.3.23 (28) and 0.3.24 (29), which were never uploaded.

## 0.3.23 (28): filing to HMRC switched off until HMRC approves it

Play "What's new" (about 260 characters):

> The VAT screen now shows clearly that filing to HMRC from Accnomos is off until HMRC approves it. Your VAT return is
> still worked out from your approved entries, and you can download it on the web for your bridging software. Clearer
> wording in the demo.

- The sandbox filing flow is only in builds made with `--dart-define=HMRC_SANDBOX=1`.

## 0.3.22 (27): clean links in answers

- Ask answers show a link such as "Sync PayPal" as plain words instead of the raw link text.

## 0.3.21 (26): no model names on screen

- The goals note, the second-reading note and Settings › AI › Test connection name the AI in plain words, never a model id.
- AI search in Ask: "did that client pay?" and "how much exactly was that PayPal payment?" (same runtime as the web).

## 0.3.20 (25): PayPal on the phone

Play "What's new" (about 390 characters):

PayPal comes to the phone. Invoices › Sync PayPal brings in your PayPal
sales, fees and purchases for you to approve one by one, and shows
PayPal's balance against your books. Invoices › Disputes builds the
evidence from your books for you to send. More › Bill pay pays
suppliers' bills from PayPal on their due date, each one approved by you,
and Home shows upcoming PayPal payments with a calendar button.

Rules kept: nothing posts or pays without your tap; a sale with no
invoice in VAT-registered books needs its VAT chosen first; every figure
is worked out by the runtime in pence. Connecting PayPal, the evidence
PDF, suppliers' PayPal emails and Autopilot limits stay on the web
(each screen links there); stopping Autopilot works on the phone.

Not yet run on a phone: the three screens and the Home card against a
real runtime and the PayPal sandbox, adding bill payments to a real
Outlook or Google calendar, sharing the .ics file to a calendar app, and
the screens at 360 dp on a real device, need a human check.

## 0.3.7 (version code 12)

Play "What's new" (about 320 characters):

Personal finances arrive on the phone, hidden until Settings › Personal
switches "Show personal finances" on. The More tab then shows Personal:
the month's money in, out and left over, budgets with progress bars,
regular bills with next due dates, and savings goals with the monthly
amount needed. Setting a budget amount is the only edit; categories,
rules and goals stay on the web.

Not yet run on a phone: the Personal screen against a real runtime with
imported statements, the budget save round-trip, and the screen at
360 dp on a real device, need a human check.

## 0.3.6 (version code 11)

Play "What's new" (about 250 characters):

Settings shows every mailbox Accnomos reads for receipts: your own,
other Microsoft accounts and shared mailboxes you linked on the web,
each with when it was last checked and how many files it brought in.
Add or change mailboxes on the web.

Not yet run on a phone: the list against a real runtime, and at 360 dp
on a real device, need a human check.

## 0.3.5 (version code 10)

Play "What's new" (336 characters):

Load sample books now works on the phone. On an empty folder, Home
offers a "Load sample books" card: one tap fills it with six months
of a fictional joinery company, with a progress bar and the step it
is on. It keeps your sign-in fresh while it runs, then Home shows a
SAMPLE banner. Folders that already hold books are never touched.

Not yet run on a phone: the card, its polling and the fresh-token POSTs
against a real runtime and Graph (a load takes minutes), and the card at
360 dp on a real device, need a human check.

## 0.3.4 (version code 9)

Play "What's new" (about 320 characters):

Bank rules can be added, edited and deleted on the phone. Settings has
Your data: export everything as one zip to your OneDrive. The audit
trail has who, what and date filters like the web. Anything still
web-only (statement upload, HMRC filing) now shows a "Do this
on the web" row with the exact page.

Not yet run on a phone: the new rule sheet, export button, audit
filters and every web link need a human check on a real device.

## 0.3.3 (version code 8)

Play "What's new" (248 characters):

Your VAT stagger now works on the phone: Home, the VAT return, the
period picker, Reports and Ask all use the stagger or custom start
month saved in Settings. With none saved, Home says it is assuming
Mar/Jun/Sep/Dec quarters and links to Settings.

Not yet run on a phone: a non-1 stagger against a real runtime, and
the assumed-quarters note at small widths, need a human check.

## 0.3.3 (version code 7)

Play "What's new":

Contacts catch up with the web: look up a company on Companies House from
Edit (pick a match to fill the legal name, company number and registered
address; nothing saves until Save), check a VAT number on a contact or a
Review card (HMRC's answer only, never a block on Approve), and work through
Possible duplicates with Merge, Not the same and Undo. Each look-up stays
hidden while the reader is not configured for it.

Not yet run on a phone: the look-up sheets, the VAT answer and the
duplicates flow need a human check on a real device.

## 0.3.3 (version code 6)

Play "What's new" (440 characters):

Invoices take payments on the phone: record a payment (part, all or more),
remove one, raise a credit note for the whole invoice or chosen lines, and
void with the reason kept. Contacts show credit on account with Apply credit
and Refund, Bills to pay with Record payment, and Payment terms (days).
Every action confirms first with the runtime's figures, shows its refusal
sentence, and refreshes afterwards. Figures stay the runtime's job.

Not yet run on a phone: every payments sheet needs a human check on a real device.

## 0.3.2 (version code 5)

Play "What's new" (256 characters):

Contacts can now be added from the phone: pick people with Android's
own contact picker, mark each Customer, Supplier or Skip, and import
them to your books. Only the contacts you pick are read. No new app
permission, so no data-safety change for contacts.

## Emulator release check (0.3.2+5, pending a device run)

- `flutter analyze` clean, `flutter test` green (incl. the new
  `phone_import_test.dart`: mocked picker, kinds, duplicates, failure
  and 360 dp with no overflow).
- `uv run pytest services/runtime -q` green for the new
  `POST /contacts/import-phone` (`test_contacts.py`).
- No `READ_CONTACTS` in `AndroidManifest.xml`: the picker returns one
  contact URI with a one-time grant, read for name, emails, phones and
  postal address only; nothing is written back to the phone.
- Not yet run on a real phone: picker grant behaviour, repeated picks,
  the review sheet at small widths, the import summary and audit line,
  and sign-in-gated visibility still need a human check (see the five
  checks in the handover).

## 0.3.1 (version code 4)

Play "What's new" (361 characters):

Contacts show balances, statements and VAT status for each supplier
and customer. Settings is grouped into connection, AI, autopilot and
business. Capture queues several receipt photos, then reads them
together. Home lists your to-dos and inbox. Review approves all rule
matches at once, with undo. Signed out, everything is a clearly
labelled fictional sample.

## Emulator release check (0.3.1+4, debug APK, AVD accnomos_pixel)

- Signed-out walk of Home (to-dos, inbox), Review (bulk approve,
  edit sheet, image viewer, undo), Ask (sample thread), VAT,
  More → Files, Contacts (list, detail, VAT status), Invoices, Jobs,
  Vehicles, Bank, Payroll, Settings groups (Connection, AI,
  Automation, Business): no exceptions and no RenderFlex overflows
  in `adb logcat`.
- Capture multi-shot: two photos queued, "Read with AI" offered.
- Landscape on Home, Review, Ask and Contacts: no overflow, state
  kept (Review stayed on its card, Ask kept its thread and draft).
- System dark mode: the app stays on its light theme
  (`ThemeMode.light`), so everything stays readable.
- AI Test connection needs sign-in: the button is disabled with an
  explanation while signed out. The connected and not-connected
  result lines are covered by widget tests.
- The live Ask action card and day-plan sheet need a signed-in
  account, so they were verified by widget tests, not on the device.
- Fixed: the contact VAT-number helper was cut to one line; it now
  shows in full. No crashes or overflows remained.
- Screenshots in `screenshots/` (1080×2400 PNG, each under 1 MB),
  adding `contacts.png` and `more.png`.
- `flutter analyze` clean, `flutter test` green.

## 0.3.0 (version code 3)

Play "What's new" (433 characters):

Check receipts anywhere: approve, edit or reject each proposal, with undo
if you change your mind. Ask about your books and see the figures behind
every answer. Browse VAT, invoices, jobs, vehicles, bank and payroll from
the More tab. Figures are worked out by code from the books in your own
OneDrive. Sign in with Microsoft works only after the Entra hash is
registered; until then the app shows clearly labelled fictional samples.

## Emulator release check (0.3.0+3, debug APK, AVD accnomos_pixel)

- Signed-out walk of Home, Review (approve, edit sheet, undo), Ask
  (sample thread and action chips), VAT, More → Files, Contacts,
  Invoices, Jobs, Vehicles, Bank, Payroll, Settings: no exceptions and
  no RenderFlex overflows in `adb logcat`. No app fixes needed.
- Landscape on Home, Review and Ask: no overflow, state kept
  (Review stayed on its card, Ask kept its thread).
- Settings → Test connection against `http://10.0.2.2:8780`: connected;
  the reader answered with its local model list.
- Screenshots in `screenshots/` (1080×2400 PNG, each under 1 MB).
- `flutter analyze` clean, `flutter test` green.
