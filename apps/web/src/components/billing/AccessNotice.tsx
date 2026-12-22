"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect } from "react";
import Modal, { primaryButton, secondaryButton } from "@/components/invoices/Modal";
import { useAccount } from "@/components/jobs/useAccount";
import { accessAction, accessReason, closeReminder, noteAccount, untilLock } from "@/lib/access";
import { track } from "@/lib/analytics";
import { billingApi } from "@/lib/billing-api";
import { PLAN_LIMIT_EVENT, dismissPlanLimit, type BillingRefusal } from "@/lib/plan-limit";
import { useAccess } from "./useAccess";

const PLAN_PAGE = "/settings#plan-billing";

/**
 * After a missed payment (or a trial or plan that ended): a reminder each time the app is opened, and a line at the top
 * of every page with the day the account locks. Reads the account once when the app opens, then on each page while the
 * books are closed, so a payment shows without a reload. When it cannot be read, nothing is shown: the runtime still
 * refuses what it must, and PlanLimitDialog says why.
 */
export default function AccessNotice() {
  const account = useAccount();
  const path = usePathname();
  const { access, reminding } = useAccess();
  const closed = access !== null;

  useEffect(() => {
    if (!account) return;
    let gone = false;
    const read = () =>
      billingApi
        .account(account)
        .then((a) => {
          if (gone || !a.configured) return;
          const q = new URLSearchParams(window.location.search);
          noteAccount(a, q.get("checkout") === "success" || q.get("change") === "success");
        })
        .catch(() => undefined);
    void read();
    // The account can lock while the app is open.
    const onRefusal = (e: Event) => {
      const info = (e as CustomEvent<BillingRefusal>).detail;
      if (info.code === "read_only" && info.locked) void read();
    };
    window.addEventListener(PLAN_LIMIT_EVENT, onRefusal);
    return () => {
      gone = true;
      window.removeEventListener(PLAN_LIMIT_EVENT, onRefusal);
    };
  }, [account, closed, path]);

  const status = access?.status;
  useEffect(() => {
    if (!reminding) return;
    dismissPlanLimit(); // the same news from a request made while the page loaded
    track("read_only_shown", { result: status ?? "unknown" });
  }, [reminding, status]);

  if (!access || access.locked) return null;
  const close = access.status === "past_due" ? "pay" : access.pays ? "choose a plan" : "enter a code";
  return (
    <>
      <div role="note" aria-label="Your plan" data-access-banner="" className="border-b border-warn-border bg-warn-bg px-4 py-2 text-sm font-semibold text-warn-ink print:hidden">
        {accessReason(access.status)}: your books are read-only {untilLock(access)}, then locked.{" "}
        <Link href={PLAN_PAGE} className="underline underline-offset-2">{accessAction(access)}</Link>
      </div>
      {reminding && (
        <Modal id="access-reminder-title" title={accessReason(access.status)} onClose={closeReminder}>
          <div data-access-reminder="">
            <p className="mt-3 text-[15px] leading-7 text-ink">
              Your books are read-only {untilLock(access)}. You can look at everything and export it, but not add or change anything.
            </p>
            <p className="mt-2 text-[15px] leading-7 text-ink">
              After that your account is locked until you {close}. Nothing is deleted, and your files stay in your own OneDrive or Google Drive.
            </p>
            <div className="mt-5 flex flex-wrap gap-2">
              <Link href={PLAN_PAGE} onClick={closeReminder} className={`${primaryButton} inline-flex items-center`}>{accessAction(access)}</Link>
              <button type="button" className={secondaryButton} onClick={closeReminder}>Not now</button>
            </div>
          </div>
        </Modal>
      )}
    </>
  );
}
