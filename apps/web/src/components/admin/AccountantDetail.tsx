"use client";

import Link from "next/link";
import { useEffect, useState, type ReactNode } from "react";
import type { AccountInfo } from "@azure/msal-browser";
import AdminFrame, { ConfirmDialog, ErrorLine, Stat, card, h2, input, useLoad } from "./parts";
import { fieldLabel, primaryButton, secondaryButton } from "@/components/invoices/Modal";
import { ClientsTable, CodeCard, CommissionTable, PayoutsList } from "@/components/partners/PartnerParts";
import { adminApi } from "@/lib/billing-api";
import { PLAN_CODES, PLAN_NAMES, longDate, type PlanCode } from "@/lib/billing";
import { personLabel, pounds, type AdminAccountantDetail } from "@/lib/partners";

export default function AccountantDetail() {
  const [id, setId] = useState<string | null>(null);
  useEffect(() => {
    queueMicrotask(() => setId(new URLSearchParams(window.location.search).get("id")));
  }, []);
  return (
    <AdminFrame title="Accountant" description="One accountant: their codes, clients, and the commission we owe and have paid.">
      {(account) => (id ? <Load account={account} id={id} /> : <p className="text-sm text-muted">No accountant chosen. <Link href="/admin/accountants" className="font-bold text-teal-dark underline">Back to accountants</Link></p>)}
    </AdminFrame>
  );
}

interface Pending {
  title: string;
  body: ReactNode;
  confirmLabel?: string;
  run: () => Promise<unknown>;
}

function Load({ account, id }: { account: AccountInfo; id: string }) {
  const { data, error, reload } = useLoad(() => adminApi.accountant(account, id), [account, id]);
  const [pending, setPending] = useState<Pending | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  if (error && !data) return <ErrorLine error={error} />;
  if (!data) return <p className="text-sm text-muted">Loading…</p>;
  const ask = (p: Pending) => {
    setNotice(null);
    setPending(p);
  };
  return (
    <>
      {notice && <p role="status" className="text-sm font-bold text-teal-dark">{notice}</p>}
      <Body key={`${data.accountant.name}|${data.accountant.firm}|${data.accountant.email}|${data.accountant.commission_percent}|${data.accountant.notes}`} account={account} data={data} ask={ask} />
      {pending && (
        <ConfirmDialog
          title={pending.title}
          body={pending.body}
          confirmLabel={pending.confirmLabel}
          onCancel={() => {
            setPending(null);
            reload(); // a refused payment: show what is owed now
          }}
          onConfirm={async () => {
            await pending.run();
            setPending(null);
            setNotice("Saved.");
            reload();
          }}
        />
      )}
    </>
  );
}

const penceOf = (v: string): number | null => (/^-?\d+(\.\d{1,2})?$/.test(v.trim()) ? Math.round(Number(v) * 100) : null);
const between = (v: string, min: number, max: number) => /^\d+$/.test(v.trim()) && Number(v) >= min && Number(v) <= max;

function Body({ account, data, ask }: { account: AccountInfo; data: AdminAccountantDetail; ask: (p: Pending) => void }) {
  const a = data.accountant;
  const [who, setWho] = useState({ name: a.name, firm: a.firm ?? "", email: a.email, commission: String(a.commission_percent), notes: a.notes ?? "" });
  const [gift, setGift] = useState({ months: "12", plan: "comprehensive" as PlanCode, uses: "10", expires: "" });
  const [discount, setDiscount] = useState("");
  const [client, setClient] = useState("");
  const [reference, setReference] = useState("");
  const [fix, setFix] = useState({ amount: "", note: "" });
  const fixPence = penceOf(fix.amount);
  const current = data.codes.find((c) => c.code === a.code);
  const gifts = data.codes.filter((c) => c.kind === "free_months");
  const old = data.codes.filter((c) => c.kind === "percent" && c.code !== a.code);
  const portal = `${typeof window === "undefined" ? "" : window.location.origin}/accountant/referrals`;

  return (
    <>
      <section className={card} aria-labelledby="who-h">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <h2 id="who-h" className={h2}>{personLabel(a)}</h2>
            <p className="text-sm text-muted">{a.email}{a.created_at ? `, added ${longDate(a.created_at)}` : ""}. {a.active ? "Active" : "Inactive: codes don't work and no commission is added"}.</p>
            <p className="mt-1 text-sm text-ink">Their own page is <span className="break-all font-bold">{portal}</span>. {a.auth_subject ? "They have signed in to it." : `They have not opened it yet: they sign in as ${a.email}.`}</p>
          </div>
          <button
            type="button"
            className={secondaryButton}
            onClick={() =>
              ask({
                title: a.active ? "Make inactive" : "Make active again",
                body: a.active ? <>Their codes stop working, their page closes and payments from now on earn nothing. What we already owe them stays, and clients keep their price.</> : <>Their codes and page work again, and payments from now on earn commission.</>,
                run: () => adminApi.patchAccountant(account, a.id, { active: !a.active }),
              })
            }
          >
            {a.active ? "Make inactive" : "Make active again"}
          </button>
        </div>
      </section>

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat label="Paying clients" value={a.paying} hint={`of ${a.linked} linked`} />
        <Stat label="In trial or free" value={a.trialing + a.free} hint={`${a.trialing} in trial, ${a.free} on free months`} />
        <Stat label="We owe" value={pounds(a.owed_pence)} hint={`${a.commission_percent}% of payments, before VAT`} />
        <Stat label="Paid so far" value={pounds(a.paid_pence)} />
      </div>

      <section className={card} aria-labelledby="codes-h">
        <h2 id="codes-h" className={h2}>Discount code</h2>
        <div className="mt-2">{current ? <CodeCard code={current} /> : <p className="text-sm text-muted">No discount code.</p>}</div>
        <form
          className="mt-3 flex flex-wrap items-end gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            ask({
              title: "Replace the discount code",
              body: <>Make a new code for {discount}% off the first 12 months. {a.code} stops working for new clients; clients who already have the discount keep what is left of it, and linked clients who haven&apos;t subscribed yet get {discount}%.</>,
              run: () => adminApi.accountantCode(account, a.id, { kind: "percent", value: Number(discount) }),
            });
          }}
        >
          <label><span className={fieldLabel}>New discount, %</span><input inputMode="numeric" className={`${input} block w-28`} value={discount} onChange={(e) => setDiscount(e.target.value)} /></label>
          <button type="submit" className={secondaryButton} disabled={!between(discount, 1, 90)}>Replace code</button>
        </form>
        {old.length > 0 && <p className="mt-2 text-xs text-muted">Earlier codes: {old.map((c) => `${c.code} (${c.value}%)`).join(", ")}</p>}
      </section>

      <section className={card} aria-labelledby="gifts-h">
        <h2 id="gifts-h" className={h2}>Free-month codes</h2>
        <p className="mt-1 text-sm text-muted">A different code that gives a client free use of one plan. Free months earn no commission; the client&apos;s payments afterwards do.</p>
        <div className="mt-2 space-y-2">{gifts.map((c) => <CodeCard key={c.code} code={c} />)}</div>
        <form
          className="mt-3 flex flex-wrap items-end gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            ask({
              title: "Create free-month code",
              body: <>Give {a.name} a code for <strong>{gift.months} months free on {PLAN_NAMES[gift.plan]}</strong>, for up to {gift.uses} client{gift.uses === "1" ? "" : "s"}{gift.expires ? `, until ${longDate(gift.expires)}` : ""}. Any trial a client has left runs first.</>,
              confirmLabel: "Create",
              run: () => adminApi.accountantCode(account, a.id, { kind: "free_months", value: Number(gift.months), plan_code: gift.plan, max_redemptions: Number(gift.uses), expires_at: gift.expires ? `${gift.expires}T23:59:59Z` : null }),
            });
          }}
        >
          <label><span className={fieldLabel}>Months free</span>
            <select className={`${input} block`} value={gift.months} onChange={(e) => setGift({ ...gift, months: e.target.value })}>
              {[6, 7, 8, 9, 10, 11, 12].map((n) => <option key={n} value={n}>{n}</option>)}
            </select></label>
          <label><span className={fieldLabel}>Plan</span>
            <select className={`${input} block`} value={gift.plan} onChange={(e) => setGift({ ...gift, plan: e.target.value as PlanCode })}>
              {PLAN_CODES.map((p) => <option key={p} value={p}>{PLAN_NAMES[p]}</option>)}
            </select></label>
          <label><span className={fieldLabel}>How many clients</span><input inputMode="numeric" className={`${input} block w-28`} value={gift.uses} onChange={(e) => setGift({ ...gift, uses: e.target.value })} /></label>
          <label><span className={fieldLabel}>Use by (optional)</span><input type="date" className={`${input} block`} value={gift.expires} onChange={(e) => setGift({ ...gift, expires: e.target.value })} /></label>
          <button type="submit" className={secondaryButton} disabled={!between(gift.uses, 1, 10000)}>Create code</button>
        </form>
      </section>

      <section className={card} aria-labelledby="clients-h">
        <h2 id="clients-h" className={h2}>Clients</h2>
        <ClientsTable
          clients={data.clients}
          endLabel="End link"
          name={(c) => <Link href={`/admin/user?id=${encodeURIComponent(c.account_id)}`} className="text-teal-dark underline">{c.display_name || c.email}</Link>}
          onEnd={(c) => ask({ title: "End link", body: <>{c.email} stops being {a.name}&apos;s client here. Their payments from now on earn no commission; their price does not change.</>, run: () => adminApi.unlinkClient(account, a.id, c.account_id) })}
        />
        <form
          className="mt-3 flex flex-wrap items-end gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            ask({
              title: "Link a client",
              body: <>Link {client.trim()} to {a.name}. {a.name} will see their name, email, plan and what they pay for it, so check that the client has agreed. Payments from now on earn commission; the client&apos;s price does not change.</>,
              run: async () => {
                await adminApi.linkClient(account, a.id, client.trim());
                setClient("");
              },
            });
          }}
        >
          <label className="min-w-0 flex-1"><span className={fieldLabel}>Link a client by hand: their account&apos;s email</span><input className={`${input} block w-full`} value={client} onChange={(e) => setClient(e.target.value)} /></label>
          <button type="submit" className={secondaryButton} disabled={client.trim().length < 3}>Link client</button>
        </form>
      </section>

      <section className={card} aria-labelledby="pay-h">
        <h2 id="pay-h" className={h2}>Commission</h2>
        <CommissionTable lines={data.commissions} />
        <h3 className="mt-4 text-[15px] font-extrabold text-ink">Record a payment to {a.name}</h3>
        <p className="mt-1 text-sm text-muted">Pay them yourself (by bank transfer, say), then record it here. Accnomos does not send the money.</p>
        <form
          className="mt-2 flex flex-wrap items-end gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            ask({
              title: "Record payment",
              body: <>Record that <strong>{pounds(a.owed_pence)}</strong> was paid to {a.name}{reference.trim() ? ` (${reference.trim()})` : ""}. It settles every line not settled yet.</>,
              confirmLabel: "Record",
              run: async () => {
                await adminApi.payout(account, a.id, { expected_pence: a.owed_pence, reference: reference.trim() || null });
                setReference("");
              },
            });
          }}
        >
          <label className="min-w-0 flex-1"><span className={fieldLabel}>Payment reference (optional)</span><input className={`${input} block w-full`} maxLength={200} value={reference} onChange={(e) => setReference(e.target.value)} /></label>
          <button type="submit" className={primaryButton} disabled={a.owed_pence <= 0}>Record {pounds(Math.max(0, a.owed_pence))} paid</button>
        </form>
        <h3 className="mt-4 text-[15px] font-extrabold text-ink">Payments recorded</h3>
        <PayoutsList payouts={data.payouts} />
        <h3 className="mt-4 text-[15px] font-extrabold text-ink">Correct the balance</h3>
        <form
          className="mt-2 flex flex-wrap items-end gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            if (fixPence === null) return;
            ask({
              title: "Correct the balance",
              body: <>Add a line of <strong>{pounds(fixPence)}</strong>: {fix.note.trim()}. {a.name} can see it.</>,
              run: async () => {
                await adminApi.adjust(account, a.id, { amount_pence: fixPence, note: fix.note.trim() });
                setFix({ amount: "", note: "" });
              },
            });
          }}
        >
          <label><span className={fieldLabel}>£, minus to take away</span><input inputMode="text" className={`${input} block w-36`} value={fix.amount} onChange={(e) => setFix({ ...fix, amount: e.target.value })} /></label>
          <label className="min-w-0 flex-1"><span className={fieldLabel}>Reason</span><input className={`${input} block w-full`} maxLength={300} value={fix.note} onChange={(e) => setFix({ ...fix, note: e.target.value })} /></label>
          <button type="submit" className={secondaryButton} disabled={!fixPence || fix.note.trim().length < 3}>Add correction</button>
        </form>
      </section>

      <section className={card} aria-labelledby="edit-h">
        <h2 id="edit-h" className={h2}>Details</h2>
        <form
          className="mt-2 grid gap-3 sm:grid-cols-2"
          onSubmit={(e) => {
            e.preventDefault();
            const moved = who.email.trim().toLowerCase() !== a.email;
            ask({
              title: "Save details",
              body: <>{Number(who.commission) !== a.commission_percent ? `Commission becomes ${who.commission}% for payments from now on; earlier lines stay as they are. ` : ""}{moved ? `From now on only ${who.email.trim()} can open their page.` : ""}{!moved && Number(who.commission) === a.commission_percent ? "Save these details." : ""}</>,
              run: () => adminApi.patchAccountant(account, a.id, { name: who.name.trim(), firm: who.firm.trim() || null, commission_percent: Number(who.commission), notes: who.notes.trim() || null, ...(moved ? { email: who.email.trim() } : {}) }),
            });
          }}
        >
          <label><span className={fieldLabel}>Name</span><input className={`${input} w-full`} value={who.name} onChange={(e) => setWho({ ...who, name: e.target.value })} /></label>
          <label><span className={fieldLabel}>Firm</span><input className={`${input} w-full`} value={who.firm} onChange={(e) => setWho({ ...who, firm: e.target.value })} /></label>
          <label><span className={fieldLabel}>Email they sign in with</span><input type="email" className={`${input} w-full`} value={who.email} onChange={(e) => setWho({ ...who, email: e.target.value })} /></label>
          <label><span className={fieldLabel}>Commission, %</span><input inputMode="numeric" className={`${input} w-full`} value={who.commission} onChange={(e) => setWho({ ...who, commission: e.target.value })} /></label>
          <label className="sm:col-span-2"><span className={fieldLabel}>Notes (only admins see these)</span><textarea className="w-full rounded-xl border border-border bg-white px-3 py-2 text-sm text-ink" rows={3} maxLength={5000} value={who.notes} onChange={(e) => setWho({ ...who, notes: e.target.value })} /></label>
          <div className="flex flex-wrap gap-2 sm:col-span-2">
            <button type="submit" className={secondaryButton} disabled={!who.name.trim() || !/.+@.+\..+/.test(who.email.trim()) || !between(who.commission, 0, 100)}>Save details</button>
            {a.auth_subject && (
              <button
                type="button"
                className={secondaryButton}
                onClick={() => ask({ title: "Reset sign-in", body: <>Let the next person who signs in as {a.email} open this accountant&apos;s page. Use it when they have a new Microsoft or Google account with the same address.</>, run: () => adminApi.patchAccountant(account, a.id, { reset_sign_in: true }) })}
              >
                Reset sign-in
              </button>
            )}
          </div>
        </form>
      </section>
    </>
  );
}
