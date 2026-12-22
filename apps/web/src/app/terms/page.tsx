import Link from "next/link";
import { CONTACT_EMAIL } from "@/lib/public-site";

export const metadata = {
  title: "Terms of use — Accnomos",
  description: "The plain terms for using Accnomos: the free trial, plans, your books and your responsibilities.",
};

const UPDATED = "21 December 2026";

/*
 * Plain-English terms, written from what the product does (docs/billing/PLANS_AND_CONTRACT.md, the privacy policy).
 * Not reviewed by a lawyer: the operator should have them checked before relying on them with paying customers.
 */
const h2 = "text-xl font-bold";
const section = "mt-8 space-y-3 text-[15px] leading-relaxed";
const list = "list-disc space-y-2 pl-5";
const link = "font-semibold text-teal-dark underline";

export default function TermsPage() {
  return (
    <div className="mx-auto max-w-2xl px-4 py-10 text-ink">
      <h1 className="text-3xl font-extrabold tracking-tight">Terms of use</h1>
      <p className="mt-2 text-sm text-muted">Accnomos · Zaytuna Business Services Ltd · last updated {UPDATED}</p>

      <section className={section}>
        <h2 className={h2}>What Accnomos is</h2>
        <p>
          Accnomos is bookkeeping software provided by Zaytuna Business Services Ltd (United Kingdom). By using it you
          agree to these terms.
        </p>
      </section>

      <section className={section}>
        <h2 className={h2}>Free trial, plans and payment</h2>
        <ul className={list}>
          <li>Every account starts with a 3-month free trial. No card is needed.</li>
          <li>
            After the trial you can choose a paid plan. Prices and what each plan includes are on the{" "}
            <Link className={link} href="/pricing">
              pricing page
            </Link>
            , shown ex VAT with the price including UK VAT beside it.
          </li>
          <li>Paid plans renew each month or each year, whichever you chose, until you cancel.</li>
          <li>
            You can cancel at any time in Settings, Plan &amp; billing. Your plan then stops renewing and runs to the end
            of the time you have paid for.
          </li>
          <li>
            If a payment is not made, or a trial or a plan ends, your books become read-only for 30 days: you can view and
            export everything, and we remind you each time you open the app. After 30 days your account is locked until you
            pay. A locked account can still export its books, and we never delete them.
          </li>
          <li>
            A discount from an accountant&apos;s code lasts 12 months from your first payment. After that your plan renews at
            the full price.
          </li>
          <li>These terms do not take away any rights you have by law, including cancellation rights as a consumer.</li>
        </ul>
      </section>

      <section className={section}>
        <h2 className={h2}>You approve, you stay responsible</h2>
        <ul className={list}>
          <li>
            The AI proposes entries and you approve them. If you switch on Autopilot, receipts from suppliers you have set
            a rule for can post without a tap when every check passes; you can undo them and switch Autopilot off at any
            time. Check your books either way: a model can misread a document.
          </li>
          <li>
            Accnomos is not tax, legal or accounting advice. You remain responsible for your records and for what you
            send to HMRC. If you are unsure, ask an accountant.
          </li>
          <li>
            Accnomos does not send VAT or Income Tax returns to HMRC. It prepares the figures as files (File it yourself
            on the VAT and Self-employment pages) for you to upload to bridging or MTD software, or to type into
            HMRC&apos;s online Self Assessment where that is allowed. Filing on time is up to you.
          </li>
          <li>Payroll figures are workings for you to use. Accnomos does not send payroll information to HMRC.</li>
        </ul>
      </section>

      <section className={section}>
        <h2 className={h2}>Your books and your data</h2>
        <p>
          Your books are files in your own cloud storage (Microsoft OneDrive, or Google Drive if you sign in with Google).
          We keep no copy of them; you can export or delete them at any time. We do keep an account record: your email,
          plan, trial dates and usage counts. How we handle all of this is in the{" "}
          <Link className={link} href="/privacy">
            privacy policy
          </Link>
          .
        </p>
      </section>

      <section className={section}>
        <h2 className={h2}>The demo and the sample books</h2>
        <p>
          The demo and the sample books use fictional people and companies. Each demo is kept in memory on our server, reset
          after 2 hours, and seen only by you. Please do not upload real documents to it.
        </p>
      </section>

      <section className={section}>
        <h2 className={h2}>Fair use and availability</h2>
        <p>
          Do not try to break, overload or misuse the service or other people&apos;s data. We work to keep Accnomos
          available but cannot promise it will never be interrupted, and features may change. Your books stay in your own
          storage if the service is down.
        </p>
      </section>

      <section className={section}>
        <h2 className={h2}>Contact</h2>
        <p>
          Questions about these terms:{" "}
          <a className={link} href={`mailto:${CONTACT_EMAIL}`}>
            {CONTACT_EMAIL}
          </a>
          .
        </p>
      </section>
    </div>
  );
}
