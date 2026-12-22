"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import type { AccountInfo } from "@azure/msal-browser";
import AdminFrame, { ConfirmDialog, ErrorLine, card, h2, input, td, th, useLoad } from "./parts";
import Modal, { fieldLabel, primaryButton, secondaryButton } from "@/components/invoices/Modal";
import { adminApi } from "@/lib/billing-api";
import { cleanCode, pounds } from "@/lib/partners";

/** Admin, Accountants: who refers clients to us, how many of theirs are active, and the commission we owe them. */
export default function Accountants() {
  return (
    <AdminFrame title="Accountants" description="Accountants who bring their clients: each has a discount code to pass on, and earns a share of what those clients pay.">
      {(account) => <Body account={account} />}
    </AdminFrame>
  );
}

const blank = { name: "", firm: "", email: "", commission: "25", discount: "25", code: "" };
type Form = typeof blank;

const whole = (v: string, min: number, max: number) => /^\d+$/.test(v.trim()) && Number(v) >= min && Number(v) <= max;

function Body({ account }: { account: AccountInfo }) {
  const router = useRouter();
  const { data, error } = useLoad(() => adminApi.accountants(account), [account]);
  const [form, setForm] = useState<Form | null>(null);
  const [pending, setPending] = useState<Form | null>(null);
  const set = (p: Partial<Form>) => setForm((f) => (f ? { ...f, ...p } : f));
  const valid = !!form && !!form.name.trim() && /.+@.+\..+/.test(form.email.trim()) && whole(form.commission, 0, 100) && whole(form.discount, 1, 90) && (!form.code.trim() || !!cleanCode(form.code));

  async function create(f: Form) {
    const made = await adminApi.createAccountant(account, {
      name: f.name.trim(),
      firm: f.firm.trim() || null,
      email: f.email.trim(),
      commission_percent: Number(f.commission),
      discount_percent: Number(f.discount),
      ...(f.code.trim() ? { code: f.code.trim().toUpperCase() } : {}),
    });
    router.push(`/admin/accountant?id=${encodeURIComponent(made.id)}`);
  }

  return (
    <>
      <section className={card} aria-labelledby="accountants-h">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 id="accountants-h" className={h2}>Accountants</h2>
          <button type="button" className={primaryButton} onClick={() => setForm({ ...blank })}>Add accountant</button>
        </div>
        <ErrorLine error={error} />
        {data?.length === 0 && <p className="mt-2 text-sm text-muted">None yet. Add one to give them a code for their clients.</p>}
        {!!data?.length && (
          <div className="mt-3 overflow-x-auto">
            <table className="w-full min-w-[46rem]" data-accountants-table="">
              <thead><tr className="border-b border-border"><th className={th}>Accountant</th><th className={th}>Code</th><th className={`${th} text-right`}>Clients</th><th className={`${th} text-right`}>Paying</th><th className={`${th} text-right`}>In trial</th><th className={`${th} text-right`}>Free months</th><th className={`${th} text-right`}>We owe</th><th className={`${th} text-right`}>Paid so far</th></tr></thead>
              <tbody>
                {data.map((a) => (
                  <tr key={a.id} className="border-b border-border last:border-0">
                    <td className={td}>
                      <Link href={`/admin/accountant?id=${encodeURIComponent(a.id)}`} className="font-bold text-teal-dark underline">{a.name}</Link>
                      {!a.active && <span className="ml-2 text-xs font-bold text-muted">Inactive</span>}
                      <span className="block text-muted">{a.firm ? `${a.firm}, ` : ""}{a.email}</span>
                    </td>
                    <td className={`${td} font-bold`}>{a.code ?? "—"}</td>
                    <td className={`${td} text-right tabular-nums`}>{a.linked}</td>
                    <td className={`${td} text-right tabular-nums`}>{a.paying}</td>
                    <td className={`${td} text-right tabular-nums`}>{a.trialing}</td>
                    <td className={`${td} text-right tabular-nums`}>{a.free}</td>
                    <td className={`${td} text-right font-bold tabular-nums`}>{pounds(a.owed_pence)}</td>
                    <td className={`${td} text-right tabular-nums`}>{pounds(a.paid_pence)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {form && !pending && (
        <Modal id="accountant-form-title" title="Add an accountant" onClose={() => setForm(null)}>
          <form className="mt-3 grid gap-3" onSubmit={(e) => { e.preventDefault(); if (valid) setPending(form); }}>
            <label><span className={fieldLabel}>Name</span><input className={`${input} w-full`} value={form.name} onChange={(e) => set({ name: e.target.value })} /></label>
            <label><span className={fieldLabel}>Firm (optional)</span><input className={`${input} w-full`} value={form.firm} onChange={(e) => set({ firm: e.target.value })} /></label>
            <label><span className={fieldLabel}>Email they sign in to Accnomos with (Microsoft or Google)</span><input type="email" className={`${input} w-full`} value={form.email} onChange={(e) => set({ email: e.target.value })} /></label>
            <label><span className={fieldLabel}>Discount for their clients, % off the first 12 months (1 to 90)</span><input inputMode="numeric" className={`${input} w-full`} value={form.discount} onChange={(e) => set({ discount: e.target.value })} /></label>
            <label><span className={fieldLabel}>Their commission, % of what clients pay before VAT</span><input inputMode="numeric" className={`${input} w-full`} value={form.commission} onChange={(e) => set({ commission: e.target.value })} /></label>
            <label><span className={fieldLabel}>Code (blank: we make one from their name)</span><input className={`${input} w-full uppercase`} value={form.code} onChange={(e) => set({ code: e.target.value })} /></label>
            <div className="flex gap-2"><button type="submit" className={primaryButton} disabled={!valid}>Review</button><button type="button" className={secondaryButton} onClick={() => setForm(null)}>Cancel</button></div>
          </form>
        </Modal>
      )}
      {pending && (
        <ConfirmDialog
          title="Add accountant"
          body={<>Add <strong>{pending.name.trim()}</strong> ({pending.email.trim()}). Their clients get {pending.discount}% off their first 12 months, and we owe them {pending.commission}% of what each client pays, before VAT, while the client stays with them.</>}
          confirmLabel="Add"
          onCancel={() => setPending(null)}
          onConfirm={() => create(pending)}
        />
      )}
    </>
  );
}
