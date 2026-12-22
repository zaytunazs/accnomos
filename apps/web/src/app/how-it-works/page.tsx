import Link from "next/link";
import PageHeader from "@/components/PageHeader";
import SignInCta from "@/components/SignInCta";
import { FOLDER } from "@/lib/folders";
import { LIVE_PAYPAL } from "@/lib/live-features";
import { GUIDES as guides, GUIDES_URL } from "@/lib/howto-guides";

export const metadata = { title: "How it works · Accnomos" };

interface Feature {
  id: string;
  title: string;
  does: string;
  ai: string;
  code: string;
  /** What a customer should know before relying on it: a limit, in plain words. */
  limits: string;
}

const ALL_FEATURES: Feature[] = [
  {
    id: "receipts",
    title: "Receipts: snap, check, approve",
    does: "Photograph or upload a receipt, or drop it in 00 Inbox. It is read, checked against plain rules, and held on the Review page until you tap Approve or Reject. Approval writes one balanced ledger event that is never edited or deleted; Undo adds a reversing event.",
    ai: "The AI reads the document into a strict list: supplier, VAT number, date, lines, net, VAT and total. It also guesses the category.",
    code: "Code checks the reading: lines and totals add up, VAT maths and rates are right, the VAT number has the right shape, it is not a duplicate, it is in pounds, the date is valid and confidence is high enough. A purchase over £250 with no VAT and no VAT number from a supplier the books do not know yet also waits, asking “Is <supplier> VAT-registered?” — the tick teaches “not registered”, a VAT number seen on an approved receipt teaches “registered”, undoing the approval takes the tick back, and Contacts can change the stored answer. Anything that fails waits in Needs a look.",
    limits: "Reading is not perfect: in our tests on made-up receipts most were read right in every field, and creased or faint phone photos score lower. That is why each one waits for you. A PDF of several pages is read from page 1.",
  },
  {
    id: "books",
    title: "Books.xlsx: a copy you can read",
    does: "After every approval, rejection, undo, bank match, invoice, payroll, mileage or job change, the app rebuilds Books.xlsx from the event files. It has 12 sheets (Summary, Ledger, Accounts, VAT, Customers, Suppliers, Bank, Proposals, Jobs, Vehicles, Payroll and a README). It is a read-only copy: do not edit it, it is overwritten.",
    ai: "No AI. The file is built by code from the ledger events.",
    code: "Code reads every event file, works out each sheet, and writes the whole workbook again. If one rebuild fails it is logged and your action still stands.",
    limits: "Change things in Accnomos, not in the spreadsheet: edits there are overwritten.",
  },
  {
    id: "vat-periods",
    title: "VAT periods and deadlines",
    does: "The VAT page shows a period picker (the current period and the 8 before it) based on the stagger saved in Settings, and works out the nine boxes for the picked period. Home shows the next return date, the payment date and Box 5 so far.",
    ai: "No AI. Dates and boxes are worked out by code.",
    code: "Code picks the period from your stagger (1, 2, 3, a custom start month, or monthly), counts only approved sales and purchases, and truncates boxes 6 to 9 to whole pounds.",
    limits: "Standard, cash accounting, flat rate and annual accounting schemes are covered. Fuel scale charges are not worked out. A return you filed elsewhere still shows as open.",
  },
  {
    id: "file-it-yourself",
    title: "File it yourself: VAT and Income Tax",
    does: "The VAT page gives your return as a bridging file (CSV or XLSX, the nine boxes in fixed cells) to upload to HMRC-recognised bridging software. Self-employment and Property give the quarterly Income Tax figures for MTD software and the Self Assessment pages box by box.",
    ai: "No AI anywhere in this flow.",
    code: "Code works the figures out from your approved entries in pence and writes them to the file, with the ledger lines behind each box.",
    limits: "Submitting straight to HMRC from Accnomos is not available, so that button is greyed out. You file with bridging or MTD software, and filing on time stays with you.",
  },
  {
    id: "ask",
    title: "Ask, typed and spoken",
    does: "Ask answers questions about your books (“how much did I spend with Screwfix?”) and can plan a day (“plan my Thursday”). The web streams the answer: key figures first, then the wording. On the mic button you can speak the question instead of typing it.",
    ai: "The model only writes the words. Key figures and quotes come from a facts pack that code builds from your ledger, and code checks every figure the model writes.",
    code: "Code routes the question to the right books and period, checks each figure against the facts, and replaces any invented or wrong-period figure with the quoted facts.",
    limits: "Payroll, jobs and deadlines have their own pages; Ask answers best on sales, purchases, VAT and who owes what.",
  },
  {
    id: "actions",
    title: "Actions: words become a card you approve",
    does: "Say or type “send a £100 invoice to JM Trading” or “log 7.5 hours for Sam on Elm Road” and Ask shows a card saying what will happen, to whom, the amount and VAT. Nothing is created, logged or sent until you tap Approve. Change puts the question back; Reject is logged.",
    ai: "The model returns only a structured intent: names as said, amounts as said, dates as said. It never prices a line.",
    code: "Code finds each name in your own lists (fuzzy match, asks “which Hartley?” when unsure), refuses any figure you did not say, sets the VAT code, prices every line in pence, signs the card (15-minute expiry) and runs it exactly once.",
    limits: "A card expires after 15 minutes: ask again and you get a fresh one.",
  },
  {
    id: "autopilot",
    title: "Autopilot L1 and L2",
    does: "Level L1 (the default) only proposes: matching cards say they match your rule and you can approve them together. At L2 a receipt from a saved supplier posts without a tap, only when every check passes with no warnings. Every post is logged and has Undo for 30 days.",
    ai: "No AI. The decision is a list of plain checks.",
    code: "Code teaches the rule from your ticked approval (one per supplier), then on each scan requires: same supplier, same VAT number and treatment, total above zero and at most twice the usual, and every check passing with no warning.",
    limits: "Autopilot is off until you save a rule and choose L2. Look through what it posted now and then: Undo works for 30 days.",
  },
  {
    id: "verifier",
    title: "Verifier: a second reading",
    does: "When the first reading passes every code check, a second model reads the same image again with a different prompt, without seeing the first answer. Code compares six fields (supplier, VAT number, date, net, VAT, total). If all six agree the card says so; any disagreement sends the proposal to Needs a look with both readings side by side.",
    ai: "The second model only reads the image again. It never sees the first answer and it never decides.",
    code: "Code compares the six fields (names ignoring case and Ltd/Limited, dates by value, money to the penny, VAT numbers by digits). Nobody picks or merges values: you approve the first reading or reject.",
    limits: "A second reading catches some mistakes, not all, and now and then sends a correct reading to Needs a look. Your check still matters.",
  },
  {
    id: "outlook",
    title: "Outlook intake: emailed bills",
    does: "Switch on Outlook intake in Settings, then tap Check my inbox now. Likely receipts and invoices from the last 14 days are copied into 00 Inbox, deduplicated, with a log in _System/Intake. Mail is never sent, moved, marked read or deleted.",
    ai: "No AI. Plain code filters decide what looks like a receipt.",
    code: "Code reads message dates, senders, subjects and attachments (PDF, JPEG, PNG, HEIC between 10 KB and 25 MB; HEIC saved as JPEG), keeps senders outside your domain with receipt-like words, and skips what was already copied. An email with no attachment is kept as text when a total or VAT line shows an amount.",
    limits: "Photos forwarded by a colleague on your own email domain are not picked up: upload those yourself.",
  },
  {
    id: "inbox",
    title: "Inbox triage and to-dos",
    does: "Home’s Inbox card lists the last 7 days of business email (customers, suppliers, HMRC, your accountant), each thread with a one-line summary, a suggested reply and the to-dos in it. Draft in Outlook saves a reply to your Drafts; Add puts a to-do in _System/Todos. Nothing is ever sent.",
    ai: "Your own AI (your key or your local model) suggests the category, summary, reply and to-dos. Email text is passed as untrusted data and the model is told never to follow instructions inside emails.",
    code: "Code reads only the Inbox folder’s sender, subject, date and 255-character preview (never full bodies), drops newsletters, no-reply senders and your own domain, then checks everything the model returns: one of five categories, one line, no links, no figures the emails did not contain, real dates only.",
    limits: "It reads the Inbox only, so a thread you have already answered can still say Reply.",
  },
  {
    id: "bank",
    title: "Bank statements",
    does: "Drop a CSV or PDF statement on the Bank page (in CSV: Barclays, Starling, Tide, Monzo-style and HSBC/Lloyds paid-in/paid-out layouts). The file is saved, the same file twice is a no-op, and each line gets a suggested match to a posted entry. Confirm records which entry the line pays for; unmatched lines can become an expense proposal, a transfer, or be ignored, each undoable.",
    ai: "No AI. Matching is amount (±1p), date (±5 days) and counterparty name.",
    code: "Code parses the CSV, files it by last date and bank, suggests matches, and records your Confirm without posting anything new.",
    limits: "CSV layouts differ between banks and change; if yours is not recognised, tell us. One entry paid by two bank lines is not matched for you.",
  },
  {
    id: "contacts",
    title: "Contacts",
    does: "Customers and suppliers are built from your ledger (one contact per VAT number, else per name). Each has a statement with a running balance and an Aged balances tab (0–30/31–60/61–90/90+ days from the document date). Edit keeps your changes across Refresh; Import contacts brings in Outlook contacts or the people who email you, all or the ones you tick (the Android app adds the phone’s address book); a contact already here only gains a missing email or phone.",
    ai: "No AI.",
    code: "Code rebuilds contacts from the event files on each call; only names and details are saved, in _System/Contacts/contacts.json. Money is always worked out again from the events.",
    limits: "On a work account, your IT administrator may need to allow the Outlook permission.",
  },
  {
    id: "invoices",
    title: "Sales invoicing",
    does: "New invoice → draft saved with the next number → preview renders an A4 PDF (your details, logo, VAT summary by rate, bank details) → Send via Outlook only after you tick the confirmation → the sale is posted once, with the sent PDF kept. Reminder drafts, Mark paid and Void (a reversal, never a delete) are on each invoice.",
    ai: "The model only drafts the reminder wording from facts code gives it (never your bank details); code checks every figure. Everything else is code.",
    code: "Code prices each line (net = qty × price, VAT per line, half up to the penny), numbers drafts in order, emails first then marks sent then posts, so a retry never emails twice or posts twice.",
    limits: "Applying a customer's credit to another invoice, or refunding it, is on the web app, not the phone.",
  },
  {
    id: "paypal",
    title: "PayPal: pay links, Sync PayPal and disputes",
    does: "Connect your own PayPal business account in Settings › Business › Online payments. An invoice can carry a PayPal Pay online link; a payment found when you open Invoices waits there until you approve it, with PayPal’s fee as its own bank charge. Sync PayPal reads the PayPal history and proposes each sale, purchase and fee with the journal approving makes; a sale with no invoice waits until you choose its VAT, and a tie-out compares PayPal’s balance with 1240 PayPal clearing. A customer’s PayPal dispute on an invoice payment gets an evidence PDF built from your books and a draft response; nothing goes to PayPal until you press Send.",
    ai: "The AI may suggest the account for a PayPal purchase that no rule of yours covers (at most 12 a sync), words the dispute response, and words the assistant’s PayPal answers. It never chooses the VAT on a sale, never posts and never sends.",
    code: "Code reads the PayPal transactions, matches payments to invoices by link and number, works out fees, nets and journals in pence, skips anything already synced, refuses to approve a sale with no VAT chosen, explains the tie-out gap (waiting, never posted, unexplained), and checks every figure and date in a dispute draft against the books.",
    limits: "Payments are found when you open Invoices, not in the background, and PayPal lists some up to 3 hours late.",
  },
  {
    id: "billpay",
    title: "Bill pay with PayPal",
    does: "Bills you approved in Review can be paid from your PayPal account (PayPal Payouts) to the supplier’s PayPal email that you typed yourself. Pay one that is due, or Approve now, pay on due date: it is paid the next time Accnomos is open on or after that date, only if the amount, the email and the bill are unchanged. Upcoming PayPal payments lists what leaves PayPal in the next 7 and 30 days, with Cancel approval and Add to calendar. Autopilot for bills pays chosen suppliers within per-bill and per-month limits; Stop all automatic payments now switches it off and holds back payments approved in advance.",
    ai: "No AI. Payees are never read from a bill or an email.",
    code: "Code works out what is owed in pence, re-reads it before paying, claims the payout before calling PayPal so a retry pays once, flags a bill whose payment details differ from the ones on file, and posts the payment and PayPal’s fee only after PayPal says it succeeded.",
    limits: "Payments go out when Accnomos is open on or after the due date: one that falls due while it is closed is made the next time you open it. Calendar events go to the calendar you signed in with, or an .ics file.",
  },
  {
    id: "power-grid",
    title: "Power grid add-on",
    does: "Off by default, on this device only (Settings › Business › Power grid). On a wide screen, Reporting › Ledger explorer shows your journal lines in a grid you can filter by typing what you want (“sales over £500 this year, biggest first”).",
    ai: "The AI only turns your words into a proposed filter and sort.",
    code: "Code checks the proposed filter against the grid’s columns before using it; the grid cannot change your books.",
    limits: "The ledger explorer shows the newest 500 journal lines. Phones and narrow windows keep the usual lists.",
  },
  {
    id: "jobs",
    title: "Jobs, staff and timesheets",
    does: "The Jobs page lists jobs with hours, labour, materials and what is still to invoice. Staff and their cost/charge rates live in Settings. Each job has a timesheet (staff, date, hours in quarter steps, note, billable). Review can tag a purchase to a job on Approve; Invoice these hours prefills an invoice draft.",
    ai: "No AI.",
    code: "Code stores jobs, staff and timesheet entries in _System/Jobs, _System/Staff and _System/Timesheets, tags purchase nets as job materials, and proposes one invoice line per person (hours × charge rate).",
    limits: "Invoiced value and margin use each person's current charge rate, so changing a rate changes the figures on past jobs.",
  },
  {
    id: "vehicles",
    title: "Vehicles and mileage",
    does: "The Vehicles page lists personal and business-owned vehicles and a mileage log (vehicle, date, from, to, miles in 0.1 steps, purpose). Business miles build up the HMRC approved allowance (cars and vans 45p to 10,000 miles then 25p; motorbikes 24p; bikes 20p). Claim this quarter’s mileage makes one expense proposal per quarter for you to approve in Review.",
    ai: "No AI.",
    code: "Code holds the rate table in one place, works out the allowance per tax year (6 April to 5 April), locks claimed journeys until the claim is undone, and tags fuel receipts to your only active business vehicle at scan time.",
    limits: "The fuel scale charge is not worked out: ask your accountant.",
  },
  {
    id: "payroll",
    title: "Pay runs (estimates only)",
    does: "Payroll prepares a month’s pay run from timesheets (hours × each person’s rate), shows estimated PAYE, employee NI, net pay and employer NI, exports a CSV for your payroll provider to 05 Payroll, and on Confirm posts the provider’s actual gross and employer NI as two balanced adjustments. Accnomos does not run payroll, file RTI or pay HMRC.",
    ai: "No AI.",
    code: "Code works out the estimates from one 2026–27 rate table, saves the run in _System/Payroll/runs, labels every figure an estimate, and only posts the actuals you type in.",
    limits: "The quick estimate is monthly pay on tax code 1257L with England rates and NI category A. It leaves out loans, pensions, statutory pay, benefits and salary sacrifice. Nothing is sent to HMRC.",
  },
  {
    id: "planner",
    title: "Day planner",
    does: "Plan today on Home, Plan a day with these jobs on Jobs, or “plan my Thursday” in Ask proposes a working day from your Outlook calendar, open jobs and any VAT return due within 7 days. Apply writes the new items as [Accnomos] events. Nothing is written before Apply.",
    ai: "The model only writes the plain-English rationale from the finished plan. Code rejects any rationale quoting a time or figure not in the plan and writes its own instead.",
    code: "Code groups open jobs by postcode district, orders districts so the route sweeps, allows 2 h visits (or the job’s visit length), 30/60 min travel, lunch and an admin hour, never overlapping existing events, in Europe/London on the quarter hour.",
    limits: "Travel times are rules of thumb, not directions, and only your default calendar is read.",
  },
  {
    id: "files",
    title: "Files: your folder, shown as is",
    does: "The Files page lists the real books folder from OneDrive (00 to 07 with file counts, plus _System collapsed), with Open links and Rebuild Books.xlsx on demand. Signed out it shows the sample tree.",
    ai: "No AI.",
    code: "Code lists the folder through Graph and rebuilds the spreadsheet from the events when asked.",
    limits: "A folder's count can include the folders inside it.",
  },
  {
    id: "android",
    title: "Android app",
    does: "The phone app signs in, captures receipts, and covers Review (approve, edit, reject, Autopilot undo), Ask with mic and action cards, Home, VAT with a period picker, and Files, Contacts, Invoices, Jobs, Vehicles, Bank and Payroll under More.",
    ai: "Same split as the web: the AI reads documents and writes words; code checks and posts.",
    code: "The phone calls the same runtime routes as the web.",
    limits: "Reconciling and detailed settings are on the web app. There is no iPhone app; the web app works in an iPhone browser.",
  },
];

/** PayPal is described only where customers can connect it (lib/live-features.ts). */
const PAYPAL_ONLY = new Set(["paypal", "billpay"]);
const features = ALL_FEATURES.filter((f) => LIVE_PAYPAL || !PAYPAL_ONLY.has(f.id));

const faqs: { q: string; a: string }[] = [
  {
    q: "Where is my data?",
    a: "In your own OneDrive, in a folder called Accnomos (Apps/Accnomos on a personal account, /Accnomos on a work account). We keep no copy of your books. Open the folder any time: receipts by month, invoices, bank statements, VAT returns, Books.xlsx and the _System ledger underneath.",
  },
  {
    q: "Can it file my VAT by itself?",
    a: "No. The nine boxes are worked out by code, and File it yourself on the VAT page gives you a bridging file to upload to HMRC-recognised bridging software. Submitting straight to HMRC from Accnomos is not available.",
  },
  {
    q: "What if the AI is wrong?",
    a: "Three things stand between a wrong reading and your books: plain code checks (maths, VAT, duplicates, currency, dates, confidence), a second independent reading that code compares field by field, and your Approve tap. Anything unsure waits in Needs a look with the reason shown.",
  },
  {
    q: "When is a missing VAT number questioned?",
    a: "When your business is VAT-registered and a purchase over £250 shows no VAT and no VAT number from a supplier the books do not know yet. The card asks “Is <supplier> VAT-registered? Over £250 they should give a VAT invoice”, with a tick for “isn't VAT-registered”. The tick teaches “not registered”; a VAT number seen on an approved receipt teaches “registered”; undoing the approval takes the tick back; you can change the stored answer any time on Contacts.",
  },
  {
    q: "What does the verifier do?",
    a: "It reads the same photo again with a different prompt, without seeing the first answer. Code compares supplier, VAT number, date, net, VAT and total. All six must agree or the proposal waits for you with both readings side by side. It never picks or merges values.",
  },
  {
    q: "Why do I need an API key or a local model?",
    a: "You don't: by default the reading and answering run on our own server. If you prefer, you can point Accnomos at an open-weights model on a machine you control, so documents go only there, or paste in your own API key for the hosted model.",
  },
  {
    q: "Can I delete everything?",
    a: "Yes. Delete the Accnomos folder in your OneDrive and sign out: we hold no copy of your books. To remove your account record as well, email us. Undo inside the app never deletes: it adds a reversing entry so the trail stays complete.",
  },
  {
    q: "What does Autopilot post on its own?",
    a: "Only a receipt matching a rule you saved (same supplier, VAT number and treatment, total at most twice the usual) with every code check passing and no warnings, verifier agreeing, at level L2. L1 (the default) only proposes. It never invents rules and never posts sales, mileage or anything unsure.",
  },
  {
    q: "Does it ever send email by itself?",
    a: "No. Invoices, reminders and inbox replies are drafts until you confirm each one in turn: invoice sending needs your ticked confirmation, replies wait in Outlook Drafts for you to press Send, and triage never sends at all.",
  },
  {
    q: "What does “estimate” mean on Payroll?",
    a: "The tax and NI figures are a rough guide for monthly pay under tax code 1257L (month-1 basis, England/NI rates, NI category A). Your payroll provider works out the real amounts; Confirm posts the actuals you type in, not the estimate. Accnomos never files RTI or pays HMRC.",
  },
  {
    q: "What can it see in my mailbox and calendar?",
    a: "Only what each feature asks for, when you first use it: Outlook intake and triage read the Inbox list (triage sees sender, subject, date and a 255-character preview, never full bodies); drafts need Mail.ReadWrite; sending invoices needs Mail.Send; planning reads the calendar first and only writes on Apply. Details are in the privacy policy’s data map.",
  },
];

const tree: { name: string; note: string; children?: { name: string; note: string }[] }[] = [
  { name: FOLDER.inbox, note: "new uploads and Outlook copies wait here" },
  { name: FOLDER.receipts, note: "filed purchase documents, by month" },
  { name: FOLDER.needs_a_look, note: "flagged files, nothing posted" },
  { name: `${FOLDER.sales}/`, note: "scanned sales documents; invoices/ holds the invoices you raise, invoices/sent/ what was emailed" },
  { name: FOLDER.bank, note: "imported CSV statements" },
  { name: FOLDER.payroll, note: "pay run exports for your payroll provider" },
  { name: `${FOLDER.vat_returns}/<periodKey>/`, note: "the saved return for each period" },
  { name: FOLDER.reports, note: "generated reports" },
  { name: "Books.xlsx", note: "read-only projection, rebuilt after every approval — do not edit" },
  { name: "README.txt", note: "says what the folder is" },
  {
    name: "_System/",
    note: "app data — rules, audit trail and the books themselves",
    children: [
      { name: "Ledger/events/<yyyy-mm>/", note: "the books: one balanced journal file per approval" },
      { name: "proposals/ and docs/", note: "proposals with their decisions, one record per document" },
      { name: "audit/ and audit/autopilot/", note: "append-only trail of who did what" },
      { name: "Rules/rules.json", note: "the Autopilot rules you saved, one per supplier" },
      { name: "Contacts, Jobs, Staff, Timesheets, Vehicles, Mileage, bank, Intake", note: "working data — money is always recomputed from the events" },
    ],
  },
];

const models = [
  {
    name: "Local open-weights model",
    job: "Reads receipts and invoices, categorises them, and answers Ask: on our own server, or in local mode on your machine. Also does the second reading (Verifier) in local mode, so the document never leaves your machine.",
  },
  {
    name: "Hosted model",
    job: "Same reading and answering jobs when you bring your own API key for it (key mode). Stands in as the Verifier when the open-weights verifier model is not set up.",
  },
  {
    name: "Open-weights verifier model (optional)",
    job: "Independent second reading in key mode, only if the server owner set it up (hosted open weights).",
  },
  {
    name: "Speech-to-text model",
    job: "Turns a spoken Ask question or instruction into text, which then goes through the normal Ask. Runs on our own server, or on the hosted speech-to-text model with your own key. Audio is not kept.",
  },
  {
    name: "Receipt-crop image model",
    job: "Finds and crops the receipt inside a messy phone photo — only when switched on. Off by default; plain code crop is the default.",
  },
];

const neverAutomatic = [
  "Posting to your books — every entry waits for your Approve, except Autopilot L2 postings that match a rule you saved.",
  "Creating an Autopilot rule — only your ticked approval writes one, one per supplier.",
  "Filing with HMRC — Accnomos gives you the file; you send it.",
  "Sending or chasing an invoice email — drafts only; you read, edit and confirm each one.",
  "Deleting or editing a ledger event — corrections are new reversing events, never edits.",
  "Auto-approving sales, mileage claims, or anything with a failed or warned check — these always wait for you.",
  "Inventing numbers — Ask answers are computed by code from your ledger; the model only writes the words, and every figure is checked against the facts.",
];

function FolderTree() {
  return (
    <div className="overflow-x-auto rounded-xl border border-border bg-white">
      <ul className="min-w-[300px] p-4 font-mono text-[13px] leading-7">
        <li className="font-bold">OneDrive › Apps › Accnomos</li>
        <li className="text-muted">Work accounts use /Accnomos instead.</li>
        {tree.map((entry) => (
          <li key={entry.name} className="mt-1">
            <span className="font-bold text-ink">├── {entry.name}</span>{" "}
            <span className="font-sans text-muted">— {entry.note}</span>
            {entry.children && (
              <ul className="ml-6 border-l border-border pl-3">
                {entry.children.map((child) => (
                  <li key={child.name}>
                    <span className="font-bold text-ink">{child.name}</span>{" "}
                    <span className="font-sans text-muted">— {child.note}</span>
                  </li>
                ))}
              </ul>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}

export default function HowItWorksPage() {
  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title="How it works"
        description="Snap a receipt, check what the AI read, approve it, and code does the books. Your data stays in your OneDrive throughout."
      />

      <nav aria-label="Contents" className="rounded-2xl border border-border bg-white p-5">
        <h2 className="text-lg font-extrabold tracking-tight">Contents</h2>
        <ul className="mt-2 grid grid-cols-1 gap-1 text-[15px] min-[560px]:grid-cols-2">
          <li>
            <Link href="#guides" className="font-semibold text-teal-dark underline hover:text-teal">
              Step-by-step guides
            </Link>
          </li>
          {features.map((f) => (
            <li key={f.id}>
              <Link href={`#${f.id}`} className="font-semibold text-teal-dark underline hover:text-teal">
                {f.title}
              </Link>
            </li>
          ))}
          <li>
            <Link href="#data" className="font-semibold text-teal-dark underline hover:text-teal">
              Where your data lives
            </Link>
          </li>
          <li>
            <Link href="#models" className="font-semibold text-teal-dark underline hover:text-teal">
              Which model does what
            </Link>
          </li>
          <li>
            <Link href="#never" className="font-semibold text-teal-dark underline hover:text-teal">
              What is never automatic
            </Link>
          </li>
          <li>
            <Link href="#faq" className="font-semibold text-teal-dark underline hover:text-teal">
              FAQ
            </Link>
          </li>
        </ul>
      </nav>

      <section id="guides" aria-labelledby="guides-heading" className="rounded-2xl border border-border bg-white p-5 sm:p-6 scroll-mt-24">
        <h2 id="guides-heading" className="text-xl font-extrabold tracking-tight">
          Step-by-step guides
        </h2>
        <p className="mt-1 text-[15px] leading-7 text-muted">
          Short guides with a screenshot for every step, taken from fictional sample books, and the Android app where it differs. They open on
          GitHub; the{" "}
          <Link href="/help" className="font-semibold text-teal-dark underline hover:text-teal">
            help centre
          </Link>{" "}
          has the short versions.
        </p>
        <ul className="mt-3 grid grid-cols-1 gap-2 min-[560px]:grid-cols-2">
          {guides.map((g) => (
            <li key={g.file} className="rounded-xl bg-ground p-3">
              <a
                href={`${GUIDES_URL}/${g.file}.md`}
                target="_blank"
                rel="noopener noreferrer"
                className="text-[15px] font-bold text-teal-dark underline hover:text-teal"
              >
                {g.title}
              </a>
              <p className="mt-0.5 text-[14px] leading-6 text-muted">{g.who}</p>
            </li>
          ))}
        </ul>
      </section>

      {features.map((f) => (
        <section key={f.id} id={f.id} aria-labelledby={`${f.id}-heading`} className="rounded-2xl border border-border bg-white p-5 sm:p-6 scroll-mt-24">
          <h2 id={`${f.id}-heading`} className="text-xl font-extrabold tracking-tight">
            {f.title}
          </h2>
          <p className="mt-2 text-[15px] leading-7">{f.does}</p>
          <ul className="mt-3 space-y-2 text-[15px] leading-7">
            <li>
              <span className="font-bold">The AI: </span>
              <span className="text-muted">{f.ai}</span>
            </li>
            <li>
              <span className="font-bold">The code: </span>
              <span className="text-muted">{f.code}</span>
            </li>
            <li>
              <span className="font-bold">Good to know: </span>
              <span className="text-muted">{f.limits}</span>
            </li>
          </ul>
        </section>
      ))}

      <section id="data" aria-labelledby="data-heading" className="flex flex-col gap-3 scroll-mt-24">
        <div>
          <h2 id="data-heading" className="text-xl font-extrabold tracking-tight">
            Where your data lives
          </h2>
          <p className="mt-1 text-[15px] leading-7 text-muted">
            Your books are files in your own OneDrive folder, readable
            whether or not our services are running. Accnomos has no copy of them: delete the folder and they are gone.
          </p>
        </div>
        <FolderTree />
      </section>

      <section id="models" aria-labelledby="models-heading" className="rounded-2xl border border-border bg-white p-5 sm:p-6 scroll-mt-24">
        <h2 id="models-heading" className="text-xl font-extrabold tracking-tight">
          Which model does what
        </h2>
        <p className="mt-1 text-[15px] leading-7 text-muted">
          The “Why” line on each proposal card is written by code, and a model only writes words in Ask.
        </p>
        <ul className="mt-4 flex flex-col gap-3">
          {models.map((model) => (
            <li key={model.name} className="rounded-xl bg-ground p-4">
              <p className="text-[15px] font-extrabold">{model.name}</p>
              <p className="mt-0.5 text-[14px] leading-6 text-muted">{model.job}</p>
            </li>
          ))}
        </ul>
      </section>

      <section id="never" aria-labelledby="never-heading" className="rounded-2xl border border-teal bg-white p-5 sm:p-6 scroll-mt-24">
        <h2 id="never-heading" className="text-xl font-extrabold tracking-tight">
          What is never automatic
        </h2>
        <ul className="mt-3 list-disc space-y-2 pl-5 text-[15px] leading-7">
          {neverAutomatic.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      </section>

      <section id="faq" aria-labelledby="faq-heading" className="rounded-2xl border border-border bg-white p-5 sm:p-6 scroll-mt-24">
        <h2 id="faq-heading" className="text-xl font-extrabold tracking-tight">
          FAQ
        </h2>
        <div className="mt-2 flex flex-col gap-5">
          {faqs.map((f) => (
            <div key={f.q}>
              <h3 className="text-[16px] font-extrabold">{f.q}</h3>
              <p className="mt-1 text-[15px] leading-7 text-muted">{f.a}</p>
            </div>
          ))}
        </div>
      </section>

      <section aria-labelledby="next-heading" className="flex flex-wrap gap-2">
        <h2 id="next-heading" className="sr-only">
          Next steps
        </h2>
        <SignInCta className="whitespace-nowrap rounded-xl bg-teal px-4 py-2.5 text-sm font-bold text-white hover:bg-teal-dark" />
        <Link
          href="/review"
          className="whitespace-nowrap rounded-xl border border-border bg-white px-4 py-2.5 text-sm font-bold text-ink hover:bg-ground"
        >
          See the demo books
        </Link>
        <Link
          href="/privacy"
          className="whitespace-nowrap rounded-xl border border-border bg-white px-4 py-2.5 text-sm font-bold text-ink hover:bg-ground"
        >
          Data map in the privacy policy
        </Link>
      </section>
    </div>
  );
}
