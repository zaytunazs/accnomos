"use client";

import { primaryButton, secondaryButton } from "@/components/invoices/Modal";
import { PLAN_NAMES } from "@/lib/billing";
import { DISCOUNT_MONTHS, personLabel, type CodeOffer } from "@/lib/partners";

/** What an accountant's code gives, in one phrase. */
export function offerText(o: Pick<CodeOffer, "kind" | "value" | "plan_codes">): string {
  if (o.kind !== "free_months") return `${o.value}% off your first ${DISCOUNT_MONTHS} months, on any plan`;
  const plans = o.plan_codes ? ` on the ${o.plan_codes.map((p) => PLAN_NAMES[p]).join(" or ")} plan` : "";
  return `${o.value} month${o.value === 1 ? "" : "s"} free${plans}`;
}

/** Before an accountant's code is used: who they are, what the client gets, and what the accountant will see and earn. */
export default function InviteCard({ offer, busy, onAccept, onDecline }: { offer: CodeOffer; busy: boolean; onAccept: () => void; onDecline: () => void }) {
  const first = offer.name;
  return (
    <section aria-labelledby="invite-h" className="rounded-2xl border-2 border-brass bg-brass/10 p-4 text-[15px] leading-7 text-ink" data-accountant-invite={offer.code}>
      <h2 id="invite-h" className="text-[17px] font-extrabold">{personLabel(offer)} is offering you {offerText(offer)}</h2>
      {offer.kind !== "free_months" && <p className="mt-1">The {DISCOUNT_MONTHS} months run from your first payment. After that you pay the full price.</p>}
      <p className="mt-1">
        If you accept, {first} becomes your accountant here. They will see your name, email, plan and what you pay for it, and we pay them a
        share of that. They will <strong>not</strong> see your books: you share those separately, if you want to. You can remove them here at any time.
      </p>
      <div className="mt-3 flex flex-wrap gap-2">
        <button type="button" className={primaryButton} disabled={busy} onClick={onAccept}>{busy ? "Working…" : "Accept the offer"}</button>
        <button type="button" className={secondaryButton} disabled={busy} onClick={onDecline}>No thanks</button>
      </div>
    </section>
  );
}
