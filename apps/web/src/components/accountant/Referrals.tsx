"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import type { AccountInfo } from "@azure/msal-browser";
import Modal, { primaryButton, secondaryButton } from "@/components/invoices/Modal";
import { errorText, useAccount } from "@/components/jobs/useAccount";
import { ClientsTable, CodeCard, CommissionTable, PayoutsList } from "@/components/partners/PartnerParts";
import { RuntimeErrorNote } from "@/components/States";
import { rememberPartner } from "@/lib/accountant";
import { partnerApi } from "@/lib/billing-api";
import { CONTACT_EMAIL } from "@/lib/public-site";
import { pounds, type PartnerAnswer, type PartnerClient } from "@/lib/partners";

const card = "rounded-2xl border border-border bg-white p-4";
const h2 = "text-[17px] font-extrabold text-ink";

/** /accountant/referrals: an accountant partner's codes, clients and commission (services/runtime GET /partner). */
export default function Referrals() {
  const account = useAccount();
  if (account === undefined) return <p className="mt-6 text-sm text-muted">Loading…</p>;
  if (account === null) {
    return (
      <p className={`mt-6 text-sm text-ink ${card}`}>
        <Link href="/connect?next=%2Faccountant%2Freferrals" className="font-bold text-teal-dark underline underline-offset-2">Sign in</Link>{" "}
        with the Microsoft or Google account that Accnomos has for you to see your code and clients.
      </p>
    );
  }
  return <Mine key={account.homeAccountId} account={account} />;
}

function Mine({ account }: { account: AccountInfo }) {
  const [answer, setAnswer] = useState<PartnerAnswer | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [ending, setEnding] = useState<PartnerClient | null>(null);
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState("");

  const load = useCallback(async () => {
    try {
      const a = await partnerApi.me(account);
      setAnswer(a);
      setError(null);
      rememberPartner(account.homeAccountId, !!a.partner);
    } catch (e) {
      setError(errorText(e));
    }
  }, [account]);
  useEffect(() => {
    queueMicrotask(() => void load());
  }, [load]);

  async function end(c: PartnerClient) {
    setBusy(true);
    try {
      await partnerApi.endClient(account, c.account_id);
      setStatus(`${c.display_name || c.email} is no longer your client here.`);
      setEnding(null);
      await load();
    } catch (e) {
      setStatus("");
      setError(errorText(e));
      setEnding(null);
    } finally {
      setBusy(false);
    }
  }

  if (error) return <div className="mt-6"><RuntimeErrorNote message={error} onRetry={() => { setError(null); void load(); }} /></div>;
  if (!answer) return <p className="mt-6 text-sm text-muted">Loading…</p>;
  const p = answer.partner;
  if (!p) {
    return (
      <div className={`mt-6 text-[15px] leading-7 text-ink ${card}`} data-not-a-partner="">
        <p>
          You are signed in as <strong>{answer.signed_in_as}</strong>, which is not set up as an accountant partner. If you use another account with us, sign in with that one.
        </p>
        <p className="mt-2">
          Are you an accountant who would like to offer Accnomos to clients? <a href={`mailto:${CONTACT_EMAIL}`} className="font-bold text-teal-dark underline underline-offset-2">Email us</a> from the address above.
        </p>
      </div>
    );
  }
  const current = p.codes.find((c) => c.code === p.code && c.active);
  const gifts = p.codes.filter((c) => c.kind === "free_months" && c.active);
  return (
    <div className="mt-6 space-y-4">
      {status && <p role="status" className="text-sm font-bold text-teal-dark">{status}</p>}
      <dl className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Figure label="Paying clients" value={String(p.paying)} hint={`of ${p.linked} linked to you`} />
        <Figure label="In trial or free" value={String(p.trialing + p.free)} hint={`${p.trialing} in trial, ${p.free} on free months`} />
        <Figure label="Owed to you" value={pounds(p.owed_pence)} hint={`${p.commission_percent}% of payments, before VAT`} />
        <Figure label="Paid to you" value={pounds(p.paid_pence)} />
      </dl>

      <section className={card} aria-labelledby="my-code">
        <h2 id="my-code" className={h2}>For your clients</h2>
        <p className="mt-1 text-sm text-muted">Send a client the link, or give them the code to enter under Settings, Plan &amp; billing. They choose whether to accept you as their accountant.</p>
        <div className="mt-2 space-y-2">
          {current && <CodeCard code={current} />}
          {gifts.map((c) => <CodeCard key={c.code} code={c} />)}
          {!current && gifts.length === 0 && <p className="text-sm text-muted">You have no code at the moment. Contact us for one.</p>}
        </div>
      </section>

      <section className={card} aria-labelledby="my-clients">
        <h2 id="my-clients" className={h2}>Your clients</h2>
        <p className="mt-1 text-sm text-muted">
          People who accepted your code. This does not open their books: a client shares those with you separately, and they show in the{" "}
          <Link href="/accountant" className="font-bold text-teal-dark underline underline-offset-2">accountant portal</Link>.
        </p>
        <ClientsTable clients={p.clients} endLabel="No longer my client" onEnd={setEnding} />
      </section>

      <section className={card} aria-labelledby="my-commission">
        <h2 id="my-commission" className={h2}>Commission</h2>
        <p className="mt-1 text-sm text-muted">You earn {p.commission_percent}% of each plan payment a client makes, before VAT, while they are linked to you. Free trials and free months earn nothing, and a refund takes its share back.</p>
        <CommissionTable lines={p.commissions} />
        <h3 className="mt-4 text-[15px] font-extrabold text-ink">Payments to you</h3>
        <PayoutsList payouts={p.payouts} />
      </section>

      {ending && (
        <Modal id="end-client-title" title="No longer your client?" onClose={() => setEnding(null)}>
          <p className="mt-3 text-[15px] leading-7 text-ink">
            {ending.display_name || ending.email} will no longer be linked to you, and their payments from now on earn you no commission. Their price and their books don&apos;t change.
          </p>
          <div className="mt-4 flex gap-2">
            <button type="button" className={primaryButton} disabled={busy} onClick={() => void end(ending)}>{busy ? "Working…" : "Remove client"}</button>
            <button type="button" className={secondaryButton} disabled={busy} onClick={() => setEnding(null)}>Keep</button>
          </div>
        </Modal>
      )}
    </div>
  );
}

function Figure({ label, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <div className={card} data-stat={label}>
      <dt className="text-xs font-bold uppercase tracking-wide text-muted">{label}</dt>
      <dd className="mt-1 text-2xl font-extrabold text-ink">{value}{hint && <span className="block text-xs font-normal text-muted">{hint}</span>}</dd>
    </div>
  );
}
