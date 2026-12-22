"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import Modal, { primaryButton, secondaryButton } from "@/components/invoices/Modal";
import { useAccount } from "@/components/jobs/useAccount";
import { useAccess } from "./useAccess";
import { billingApi } from "@/lib/billing-api";
import { TOPUP_DOCS, TOPUP_PENCE, money } from "@/lib/billing";
import { PLAN_LIMIT_EVENT, currentPlanLimit, dismissPlanLimit, planLimitMessage, refusalTitle, topUpHelps, type BillingRefusal } from "@/lib/plan-limit";
import { accessAction } from "@/lib/access";
import { track } from "@/lib/analytics";
import { PAY_WITH, payChoices, type PaidProvider } from "@/lib/payments";

/**
 * The one dialog for HTTP 402 (lib/plan-limit.ts handlePlanLimit, called from lib/runtime.ts for every failed call):
 * `plan_limit` offers a top-up (documents only) or an upgrade; `read_only` (a missed payment, or the trial or
 * plan ended) offers to pay. A locked account has its own page instead (LockedPanel.tsx).
 */
export default function PlanLimitDialog() {
  const account = useAccount();
  // A top-up is offered only when the runtime takes payments (lib/payments.ts); asked once, when the dialog first opens.
  const [choices, setChoices] = useState<PaidProvider[]>([]);
  const pays = choices.length > 0;
  useEffect(() => {
    if (!account) return;
    billingApi
      .account(account)
      .then((a) => setChoices(a.configured ? payChoices(a) : []))
      .catch(() => setChoices([]));
  }, [account]);
  const [info, setInfoState] = useState<BillingRefusal | null>(() => currentPlanLimit());
  const setInfo = (v: BillingRefusal | null) => {
    if (v === null) dismissPlanLimit();
    setInfoState(v);
  };
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const on = (e: Event) => {
      setError(null);
      const detail = (e as CustomEvent<BillingRefusal>).detail;
      setInfo(detail);
      if (detail.code === "plan_limit") track("plan_limit_shown", { feature: detail.counter ?? "unknown" });
      else track("read_only_shown", { result: detail.status ?? "unknown" });
    };
    window.addEventListener(PLAN_LIMIT_EVENT, on);
    return () => window.removeEventListener(PLAN_LIMIT_EVENT, on);
  }, []);

  const { reminding } = useAccess();
  // A locked account has its page, and the reminder on open already says the same as read_only.
  if (!info || (info.code === "read_only" && (info.locked || reminding))) return null;

  async function topUp(provider?: PaidProvider) {
    if (!account) return;
    setBusy(true);
    setError(null);
    try {
      track("topup_click", { source: "limit_dialog" });
      const { url } = await billingApi.topup(account, provider);
      window.location.assign(url);
    } catch (e) {
      setError((e as Error).message);
      setBusy(false);
    }
  }

  return (
    <Modal id="plan-limit-title" title={refusalTitle(info)} onClose={() => setInfo(null)}>
      <div data-plan-limit={info.code}>
        <p className="mt-3 text-[15px] leading-7 text-ink">{planLimitMessage(info)}</p>
        {info.code === "read_only" && (
          <p className="mt-2 text-sm text-muted">
            {pays ? `${info.status === "past_due" ? "Pay" : "Choose a plan"} to carry on adding and changing things.` : "Redeem a promo code under Plan & billing to carry on adding and changing things."}
          </p>
        )}
        {info.code === "plan_limit" && (
          <p className="mt-2 text-sm text-muted">
            Usage resets on the 1st of each month. You can also use your own AI, which has no monthly cap on documents or questions.
          </p>
        )}
        {error && (
          <p role="alert" className="mt-3 text-sm font-bold text-red-700">
            {error}
          </p>
        )}
        <div className="mt-5 flex flex-wrap gap-2">
          {topUpHelps(info) &&
            choices.map((p) => (
              <button key={p} type="button" className={primaryButton} disabled={busy || !account} onClick={() => void topUp(choices.length > 1 ? p : undefined)}>
                Buy {TOPUP_DOCS} documents for {money(TOPUP_PENCE)}{choices.length > 1 || p === "paypal" ? ` ${PAY_WITH[p]}` : ""}
              </button>
            ))}
          <Link href="/settings#plan-billing" onClick={() => setInfo(null)} className={`${pays && topUpHelps(info) ? secondaryButton : primaryButton} inline-flex items-center`}>
            {info.code === "read_only" ? accessAction({ status: info.status ?? "", pays }) : pays ? "Upgrade or change plan" : "See your plan"}
          </Link>
          <button type="button" className={secondaryButton} onClick={() => setInfo(null)}>
            Not now
          </button>
        </div>
      </div>
    </Modal>
  );
}
