"use client";

import { useCallback, useEffect, useState } from "react";
import type { AccountInfo } from "@azure/msal-browser";
import { button, card, h2, input, label, londonToday, plain, pounds, quiet, toField, toPence } from "@/components/forms/ui";
import { tenancies, type RentFrequency, type RtProperty, type RtRentBook, type RtTenancy, type RtTenancyIn } from "@/lib/property";
import { ukDate } from "@/lib/runtime";

const EVERY: Record<RentFrequency, string> = { monthly: "month", weekly: "week", fortnightly: "2 weeks", four_weekly: "4 weeks", quarterly: "3 months" };

const blank = { id: "", property: "", tenant: "", rent: "", frequency: "monthly" as RentFrequency, from: "", owed: "", end: "", deposit: "", received: "", scheme: "" };
type Form = typeof blank;

const toForm = (t: RtTenancy): Form => ({
  id: t.id,
  property: t.property_id,
  tenant: t.tenant,
  rent: toField(t.rent_pence),
  frequency: t.frequency,
  from: t.track_from,
  owed: toField(t.owed_before_pence),
  end: t.end ?? "",
  deposit: toField(t.deposit_pence),
  received: t.deposit_received ?? "",
  scheme: t.deposit_scheme ?? "",
});

/** Who rents what, the rent due so far against the rent in the books, and whether the deposit is protected. */
export default function Tenants({
  account,
  properties,
  onPosted,
  entriesKey,
}: {
  account: AccountInfo;
  properties: RtProperty[];
  onPosted: () => void;
  /** Changes when the page's rent entries do, so what is owed is read again. */
  entriesKey: string;
}) {
  const [book, setBook] = useState<RtRentBook | null>(null);
  const [form, setForm] = useState<Form | null>(null);
  const [rent, setRent] = useState<{ id: string; date: string; amount: string } | null>(null);
  const [note, setNote] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => setBook(await tenancies.book(account)), [account]);
  useEffect(() => {
    queueMicrotask(() => load().catch((e) => setNote(plain(e))));
  }, [load, entriesKey]);

  async function act(fn: () => Promise<unknown>, done: string): Promise<boolean> {
    setBusy(true);
    try {
      await fn();
      await load();
      setNote(done);
      return true;
    } catch (e) {
      setNote(plain(e));
      return false;
    } finally {
      setBusy(false);
    }
  }

  async function save(f: Form) {
    const pence = toPence(f.rent);
    const owed = f.owed.trim() ? toPence(f.owed) : 0;
    const deposit = f.deposit.trim() ? toPence(f.deposit) : 0;
    if (!f.tenant.trim()) return setNote("Enter the tenant's name.");
    if (!pence || owed === null || deposit === null) return setNote("Amounts are in pounds, such as 950 or 72.40.");
    if (!f.from) return setNote("Enter the first rent day to count from.");
    const body: RtTenancyIn = {
      property_id: f.property || properties[0].id,
      tenant: f.tenant.trim(),
      rent_pence: pence,
      frequency: f.frequency,
      track_from: f.from,
      owed_before_pence: owed,
      end: f.end || null,
      deposit_pence: deposit,
      deposit_received: f.received || null,
      deposit_scheme: f.scheme.trim() || null,
    };
    if (await act(() => (f.id ? tenancies.update(account, f.id, body) : tenancies.add(account, body)), `Saved ${body.tenant}`)) setForm(null);
  }

  async function rentIn(t: RtTenancy) {
    if (!rent) return;
    const pence = toPence(rent.amount);
    if (!pence) return setNote("The amount is in pounds, such as 950.");
    if (await act(() => tenancies.rentIn(account, t.id, rent.date, pence), `Recorded ${pounds(pence)} rent from ${t.tenant}`)) {
      setRent(null);
      onPosted();
    }
  }

  if (!book) return note ? <p role="status" className={card}>{note}</p> : null;
  const set = (patch: Partial<Form>) => setForm((f) => (f ? { ...f, ...patch } : f));

  return (
    <section aria-labelledby="property-tenants" className={card}>
      <h2 id="property-tenants" className={h2}>
        Tenants and rent due
      </h2>
      <p className="mt-1 text-sm text-muted">
        Rent that has fallen due, less the rent in your books.
        {book.tenancies.length > 0 && (book.arrears_pence > 0 ? ` ${pounds(book.arrears_pence)} is owed to you now.` : " Nothing is owed to you now.")}
      </p>
      {note && (
        <p role="status" className="mt-3 rounded-xl bg-ground px-4 py-3 text-[15px] text-ink">
          {note}
        </p>
      )}
      <ul className="mt-3 flex flex-col gap-2 empty:hidden">
        {book.tenancies.map((t) => (
          <li key={t.id} className="rounded-xl border border-border px-4 py-3 text-[15px]">
            <div className="flex flex-wrap items-start justify-between gap-2">
              <span>
                <strong>{t.tenant}</strong> · {t.property_name}
                <span className="block text-sm text-muted">
                  {pounds(t.rent_pence)} every {EVERY[t.frequency]}
                  {t.next_due ? ` · next due ${ukDate(t.next_due)}` : t.end ? ` · ended ${ukDate(t.end)}` : ""}
                </span>
              </span>
              <span className={`font-bold ${t.balance_pence > 0 ? "text-warn-ink" : ""}`}>
                {t.balance_pence > 0 ? `${pounds(t.balance_pence)} owed` : t.balance_pence < 0 ? `${pounds(-t.balance_pence)} ahead` : "Up to date"}
              </span>
            </div>
            {t.deposit_warning && <p className="mt-1 text-sm font-bold text-warn-ink">{t.deposit_warning}</p>}
            {rent?.id === t.id ? (
              <div className="mt-3 flex flex-wrap items-end gap-3">
                <label className={label}>
                  Rent received (£)
                  <input className={`${input} w-32`} inputMode="decimal" value={rent.amount} onChange={(e) => setRent({ ...rent, amount: e.target.value })} />
                </label>
                <label className={label}>
                  Received on
                  <input className={input} type="date" value={rent.date} onChange={(e) => setRent({ ...rent, date: e.target.value })} />
                </label>
                <button type="button" className={button} disabled={busy} onClick={() => rentIn(t)}>
                  Record rent
                </button>
              </div>
            ) : (
              <div className="mt-2 flex flex-wrap gap-2">
                <button
                  type="button"
                  className={quiet}
                  aria-label={`Rent received from ${t.tenant}`}
                  onClick={() => setRent({ id: t.id, date: londonToday(), amount: toField(t.balance_pence > 0 ? Math.min(t.balance_pence, t.rent_pence) : t.rent_pence) })}
                >
                  Rent received
                </button>
                <button type="button" className={quiet} aria-label={`Change ${t.tenant}`} onClick={() => setForm(toForm(t))}>
                  Change
                </button>
              </div>
            )}
          </li>
        ))}
      </ul>
      {book.unassigned.map((u) => (
        <p key={u.event_id} className="mt-3 flex flex-wrap items-center gap-2 text-[15px]">
          <label htmlFor={`rent-${u.event_id}`}>
            {pounds(u.amount_pence)} rent on {ukDate(u.date)} is from
          </label>
          <select
            id={`rent-${u.event_id}`}
            className={input}
            defaultValue=""
            onChange={(e) => e.target.value && act(() => tenancies.assign(account, e.target.value, u.event_id), "Rent placed")}
          >
            <option value="">Choose…</option>
            {book.tenancies
              .filter((t) => t.property_id === u.property_id)
              .map((t) => (
                <option key={t.id} value={t.id}>
                  {t.tenant}
                </option>
              ))}
          </select>
        </p>
      ))}
      {!form ? (
        <button type="button" className={`${button} mt-3`} onClick={() => setForm({ ...blank, property: properties[0].id })}>
          Add a tenant
        </button>
      ) : (
        <form
          className="mt-4 border-t border-border pt-4"
          aria-label={form.id ? "Change tenant" : "New tenant"}
          onSubmit={(e) => {
            e.preventDefault();
            void save(form);
          }}
        >
          <div className="grid gap-3 sm:grid-cols-2">
            <label className={label}>
              Tenant
              <input className={input} value={form.tenant} maxLength={80} onChange={(e) => set({ tenant: e.target.value })} />
            </label>
            <label className={label}>
              Property let
              <select className={input} value={form.property} onChange={(e) => set({ property: e.target.value })}>
                {properties.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name}
                  </option>
                ))}
              </select>
            </label>
            <label className={label}>
              Rent (£)
              <input className={input} inputMode="decimal" value={form.rent} onChange={(e) => set({ rent: e.target.value })} />
            </label>
            <label className={label}>
              Paid every
              <select className={input} value={form.frequency} onChange={(e) => set({ frequency: e.target.value as RentFrequency })}>
                {Object.entries(EVERY).map(([v, l]) => (
                  <option key={v} value={v}>
                    {l}
                  </option>
                ))}
              </select>
            </label>
            <label className={label}>
              Count rent from (a rent day)
              <input className={input} type="date" value={form.from} onChange={(e) => set({ from: e.target.value })} />
            </label>
            <label className={label}>
              Already owed on that day (£)
              <input className={input} inputMode="decimal" value={form.owed} onChange={(e) => set({ owed: e.target.value })} />
            </label>
            <label className={label}>
              Deposit (£)
              <input className={input} inputMode="decimal" value={form.deposit} onChange={(e) => set({ deposit: e.target.value })} />
            </label>
            <label className={label}>
              Deposit received on
              <input className={input} type="date" value={form.received} onChange={(e) => set({ received: e.target.value })} />
            </label>
            <label className={label}>
              Deposit scheme and reference
              <input className={input} value={form.scheme} maxLength={80} onChange={(e) => set({ scheme: e.target.value })} />
            </label>
            <label className={label}>
              Tenancy ended on (if it has)
              <input className={input} type="date" value={form.end} onChange={(e) => set({ end: e.target.value })} />
            </label>
          </div>
          <div className="mt-3 flex flex-wrap gap-2">
            <button type="submit" className={button} disabled={busy}>
              Save tenant
            </button>
            <button type="button" className={quiet} onClick={() => setForm(null)}>
              Cancel
            </button>
            {form.id && (
              <button
                type="button"
                className={quiet}
                disabled={busy}
                onClick={async () => {
                  if (await act(() => tenancies.remove(account, form.id), "Tenant removed. The rent stays in your books.")) setForm(null);
                }}
              >
                Remove tenant
              </button>
            )}
          </div>
        </form>
      )}
    </section>
  );
}
