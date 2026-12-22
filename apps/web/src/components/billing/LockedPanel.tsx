import Link from "next/link";
import { primaryButton, secondaryButton } from "@/components/invoices/Modal";
import { accessAction, accessReason, type Access } from "@/lib/access";

/** In place of the page once the 30 read-only days are over: how to open the account again, and what is still possible. */
export default function LockedPanel({ access }: { access: Access }) {
  const link = "font-bold text-teal-dark underline underline-offset-2";
  return (
    <section aria-labelledby="locked-h" data-account-locked="" className="mx-auto max-w-xl rounded-2xl border border-border bg-white p-5 sm:p-6">
      <h1 id="locked-h" className="text-xl font-extrabold tracking-tight text-ink">Your account is locked</h1>
      <p className="mt-3 text-[15px] leading-7 text-ink">
        {accessReason(access.status)}, and the 30 days of read-only access are over.{" "}
        {access.status === "past_due" ? "Pay to open your books again" : access.pays ? "Choose a plan to open your books again" : "Enter a code to open your books again"}, exactly as you left them.
      </p>
      <p className="mt-2 text-[15px] leading-7 text-ink">
        Nothing has been deleted. Your documents and books are in your own OneDrive or Google Drive, and you can still{" "}
        <Link href="/settings#settings-data" className={link}>export a copy</Link>.
      </p>
      <div className="mt-5 flex flex-wrap gap-2">
        <Link href="/settings#plan-billing" className={`${primaryButton} inline-flex items-center`}>{accessAction(access)}</Link>
        <Link href="/support" className={`${secondaryButton} inline-flex items-center`}>Contact support</Link>
      </div>
      <p className="mt-4 text-sm text-muted">Just paid? It can take a minute to come through: open this page again.</p>
    </section>
  );
}
