import Link from "next/link";
import DemoLink from "@/components/marketing/DemoLink";
import JoinInvite from "@/components/marketing/JoinInvite";

export const metadata = {
  title: "Start your free trial · Accnomos",
  description: "Try Accnomos free for 3 months, no card needed: bookkeeping for UK small businesses.",
};

/** /join: the short page our social posts and accountants' links (?code=…) lead to. What Accnomos is, the free trial, and the demo to look around first. */
export default function JoinPage() {
  const link = "font-bold text-teal-dark underline underline-offset-2 hover:text-teal";
  return (
    <div className="mx-auto max-w-2xl py-4 text-ink">
      <h1 className="text-3xl font-extrabold tracking-tight">Accnomos: bookkeeping you only have to check</h1>
      <p className="mt-3 text-[15px] leading-relaxed text-muted">
        For UK small businesses, sole traders, landlords and personal finances. The AI reads your receipts, invoices and
        bank lines and proposes each entry for you to approve, and code works out the figures. Your books are files in your
        own OneDrive.
      </p>
      <JoinInvite />
      <div className="mt-6 flex flex-wrap items-center gap-3">
        <Link
          href="/connect?next=%2Fsettings%23plan-billing"
          className="rounded-xl bg-brass px-5 py-3 text-base font-extrabold text-ink hover:bg-brass-light"
        >
          Start your free trial
        </Link>
        <DemoLink className="rounded-xl border-2 border-teal-dark px-5 py-[10px] text-base font-extrabold text-teal-dark hover:bg-teal-tint" />
      </div>
      <p className="mt-4 text-[15px] leading-relaxed">
        The trial is free for 3 months and needs no card.{" "}
        <Link href="/pricing" className={link}>
          See the plans
        </Link>
        .
      </p>
      <p className="mt-6 text-[15px] leading-relaxed">
        Want to look around first? The demo opens a fictional company&apos;s books with no sign-in, the{" "}
        <DemoLink kind="personal" className={link}>
          personal demo
        </DemoLink>{" "}
        shows a fictional household&apos;s money, and{" "}
        <Link href="/how-it-works" className={link}>
          How it works
        </Link>{" "}
        explains each feature. If you left your email on our waiting list, you don&apos;t need to wait: start whenever you
        like.
      </p>
    </div>
  );
}
