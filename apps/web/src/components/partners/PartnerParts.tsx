"use client";

import { useState, type ReactNode } from "react";
import { secondaryButton } from "@/components/invoices/Modal";
import { describeCode } from "@/lib/admin";
import { PLAN_NAMES, STATUS_LABEL, longDate } from "@/lib/billing";
import { DISCOUNT_MONTHS, inviteLink, pounds, type CommissionLine, type PartnerClient, type PartnerCode, type Payout } from "@/lib/partners";

/** The tables an accountant and the admin both read: codes with their links, clients, commission and payments. */

const th = "px-3 py-2 text-left text-xs font-bold uppercase tracking-wide text-muted";
const td = "px-3 py-2 align-top text-sm";
const amount = `${td} text-right tabular-nums`;
const none = "mt-2 text-sm text-muted";

export function CopyButton({ text, of }: { text: string; of: string }) {
  const [state, setState] = useState<"idle" | "copied" | "failed">("idle");
  return (
    <button
      type="button"
      className={secondaryButton}
      onClick={() => {
        const done = (s: "copied" | "failed") => {
          setState(s);
          window.setTimeout(() => setState("idle"), 2500);
        };
        navigator.clipboard.writeText(text).then(() => done("copied"), () => done("failed"));
      }}
    >
      <span aria-live="polite">{state === "copied" ? "Copied" : state === "failed" ? "Select and copy it" : "Copy link"}</span>
      <span className="sr-only"> for {of}</span>
    </button>
  );
}

/** One code: what it gives, the link to send, and how often it has been used. */
export function CodeCard({ code, children }: { code: PartnerCode; children?: ReactNode }) {
  const link = inviteLink(typeof window === "undefined" ? "" : window.location.origin, code.code);
  const used = code.max_redemptions !== null && code.redeemed_count >= code.max_redemptions;
  return (
    <div className="rounded-xl border border-border bg-ground p-3" data-partner-code={code.code}>
      <p className="text-[15px] text-ink">
        <strong>{code.code}</strong>: {code.kind === "percent" ? `${code.value}% off their first ${DISCOUNT_MONTHS} months, on any plan` : `${describeCode(code)}${code.plan_codes ? ` on ${code.plan_codes.map((p) => PLAN_NAMES[p]).join(" or ")}` : ""}`}
      </p>
      {code.active ? (
        <div className="mt-2 flex flex-wrap items-center gap-2">
          <span className="min-w-0 break-all text-sm text-ink" data-invite-link="">{link}</span>
          <CopyButton text={link} of={code.code} />
        </div>
      ) : (
        <p className="mt-1 text-sm text-muted">No longer works. Clients who used it keep their price.</p>
      )}
      {code.kind === "free_months" && (
        <p className="mt-1 text-sm text-muted">
          Used {code.redeemed_count}{code.max_redemptions !== null ? ` of ${code.max_redemptions}` : ""} times{used ? " (used up)" : ""}
          {code.expires_at ? `, until ${longDate(code.expires_at)}` : ""}.
        </p>
      )}
      {children}
    </div>
  );
}

function standing(c: PartnerClient): string {
  if (c.ended_at) return `Link ended ${longDate(c.ended_at)}`;
  if (c.status === "active") return "Paying";
  if (c.status === "comped" && c.free_until) return `Free until ${longDate(c.free_until)}`;
  return c.status ? STATUS_LABEL[c.status] : "—";
}

export function ClientsTable({ clients, onEnd, endLabel, name }: { clients: PartnerClient[]; onEnd: (c: PartnerClient) => void; endLabel: string; name?: (c: PartnerClient) => ReactNode }) {
  if (clients.length === 0) return <p className={none}>No clients yet.</p>;
  return (
    <div className="relative mt-2 overflow-x-auto">
      <table className="w-full min-w-[36rem]" data-partner-clients="">
        <thead><tr className="border-b border-border"><th className={th}>Client</th><th className={th}>Plan</th><th className={th}>Standing</th><th className={th}>Since</th><th className={th}><span className="sr-only">Actions</span></th></tr></thead>
        <tbody>
          {clients.map((c) => (
            <tr key={c.account_id} className="border-b border-border last:border-0">
              <td className={td}>
                <span className="block font-bold text-ink">{name ? name(c) : c.display_name || c.email}</span>
                {c.display_name && <span className="block text-muted">{c.email}</span>}
              </td>
              <td className={td}>{c.plan_code ? PLAN_NAMES[c.plan_code] : "—"}{c.plan_code && c.billing_interval && c.status === "active" ? (c.billing_interval === "year" ? ", yearly" : ", monthly") : ""}</td>
              <td className={td}>{standing(c)}</td>
              <td className={td}>{longDate(c.since)}</td>
              <td className={td}>
                {!c.ended_at && (
                  <button type="button" className="font-bold text-teal-dark underline" aria-label={`${endLabel}: ${c.email}`} onClick={() => onEnd(c)}>{endLabel}</button>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

const KIND = { payment: "Payment", refund: "Refund", adjustment: "Correction" } as const;

export function CommissionTable({ lines }: { lines: CommissionLine[] }) {
  if (lines.length === 0) return <p className={none}>Nothing yet. A line appears each time a linked client pays for their plan.</p>;
  return (
    <div className="relative mt-2 overflow-x-auto">
      <table className="w-full min-w-[40rem]" data-partner-commission="">
        <thead><tr className="border-b border-border"><th className={th}>Date</th><th className={th}>Client</th><th className={th}>For</th><th className={`${th} text-right`}>Client paid, ex VAT</th><th className={`${th} text-right`}>Commission</th><th className={th}>Settled</th></tr></thead>
        <tbody>
          {lines.map((c) => (
            <tr key={c.id} className="border-b border-border last:border-0">
              <td className={td}>{longDate(c.at)}</td>
              <td className={td}>{c.client ?? "—"}</td>
              <td className={td}>{KIND[c.kind]}{c.plan_code ? `, ${PLAN_NAMES[c.plan_code]}` : ""}{c.note ? `: ${c.note}` : ""}</td>
              <td className={amount}>{c.kind === "adjustment" ? "—" : pounds(c.net_pence)}</td>
              <td className={`${amount} font-bold`}>{pounds(c.amount_pence)}{c.kind !== "adjustment" && <span className="block text-xs font-normal text-muted">{c.percent}%</span>}</td>
              <td className={td}>{c.paid_out ? "Yes" : "Not yet"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function PayoutsList({ payouts }: { payouts: Payout[] }) {
  if (payouts.length === 0) return <p className={none}>None recorded yet.</p>;
  return (
    <ul className="mt-2 divide-y divide-border" data-partner-payouts="">
      {payouts.map((p) => (
        <li key={p.id} className="flex flex-wrap justify-between gap-2 py-2 text-sm">
          <span>{longDate(p.paid_at)}{p.reference ? `, ${p.reference}` : ""}</span>
          <strong className="tabular-nums">{pounds(p.amount_pence)}</strong>
        </li>
      ))}
    </ul>
  );
}
