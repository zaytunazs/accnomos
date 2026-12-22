"use client";

import { useCallback, useEffect, useState } from "react";
import type { AccountInfo } from "@azure/msal-browser";
import { useAccount } from "@/components/jobs/useAccount";
import SignInCta from "@/components/SignInCta";
import { LoadingSkeleton, RuntimeErrorNote, isAuthError, isServerError } from "@/components/States";
import { button, card, h2, input, label, londonToday, plain, pounds, quiet, row, statusNote, toField, toPence, yearLabel } from "@/components/forms/ui";
import { pension, type PotKind, type PotRelief, type RtPensionYear, type RtPot, type RtPotIn } from "@/lib/pension";
import { taxYearOf } from "@/lib/property";
import { ukDate } from "@/lib/runtime";

const KIND: Record<PotKind, string> = {
  personal: "Personal or stakeholder pension",
  sipp: "SIPP",
  workplace: "Workplace pension",
  defined_benefit: "Defined benefit (final salary or career average)",
  other: "Something else",
};
const RELIEF: Record<PotRelief, string> = {
  relief_at_source: "My provider adds 20% to what I pay",
  net_pay: "Taken from my pay before tax",
  none: "Neither, or I am not sure",
};
const blankPot: RtPotIn = { name: "", kind: "personal", relief: "relief_at_source", bank_text: null, closed: false };

type Act = (fn: () => Promise<unknown>, done: string) => Promise<boolean>;

export default function LivePension() {
  const account = useAccount();
  if (account === undefined) return <LoadingSkeleton lines={3} label="Loading My pension…" />;
  if (!account)
    return (
      <p className={`${card} flex flex-wrap items-center gap-x-3 gap-y-2 text-[15px] leading-7 text-muted`}>
        <SignInCta />
        <span>to keep your pension records in your own storage.</span>
      </p>
    );
  return <Signed account={account} />;
}

function Signed({ account }: { account: AccountInfo }) {
  const now = taxYearOf(londonToday());
  const [taxYear, setTaxYear] = useState(now);
  const [y, setY] = useState<RtPensionYear | null>(null);
  const [note, setNote] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => setY(await pension.year(account, taxYear)), [account, taxYear]);
  const fail = (e: unknown) => {
    const msg = (e as Error).message ?? String(e);
    if (isAuthError(msg) || isServerError(msg)) setError(msg);
    else setNote(plain(e));
  };
  useEffect(() => {
    queueMicrotask(() => load().catch(fail));
  }, [load]);

  const act: Act = async (fn, done) => {
    setBusy(true);
    try {
      await fn();
      await load();
      setNote(done);
      return true;
    } catch (e) {
      fail(e);
      return false;
    } finally {
      setBusy(false);
    }
  };

  if (error) return <RuntimeErrorNote message={error} />;
  if (!y) return note ? <p role="status" className={statusNote}>{note}</p> : <LoadingSkeleton lines={4} label="Loading your pensions…" />;
  const first = Number(now.slice(0, 4));
  const years = [0, 1, 2, 3].map((n) => `${first - n}-${String((first - n + 1) % 100).padStart(2, "0")}`);
  const open = y.pots.filter((p) => !p.closed);

  return (
    <div className="flex flex-col gap-5">
      {note && (
        <p role="status" className={statusNote}>
          {note}
        </p>
      )}
      <label className={`${label} max-w-xs`}>
        Tax year
        <select className={input} value={taxYear} onChange={(e) => setTaxYear(e.target.value)}>
          {years.map((v) => (
            <option key={v} value={v}>
              {yearLabel(v)}
            </option>
          ))}
        </select>
      </label>

      <Pots account={account} pots={y.pots} total={y.total_value_pence} act={act} busy={busy} />
      {y.suggestions.length > 0 && (
        <section aria-labelledby="pension-bank" className={card}>
          <h2 id="pension-bank" className={h2}>
            Found in your bank
          </h2>
          <ul className="mt-3 flex flex-col gap-2">
            {y.suggestions.map((s) => (
              <li key={s.bank_line_id} className={row}>
                <span>
                  <strong>{pounds(s.pence)}</strong> on {ukDate(s.date)}
                  <span className="block text-sm text-muted">
                    {s.description} · looks like {s.pot_name}
                  </span>
                </span>
                <button
                  type="button"
                  className={quiet}
                  disabled={busy}
                  aria-label={`Add ${pounds(s.pence)} on ${ukDate(s.date)}`}
                  onClick={() => act(() => pension.addContribution(account, { pot_id: s.pot_id, date: s.date, pence: s.pence, by: "me", bank_line_id: s.bank_line_id }), `Added ${pounds(s.pence)}`)}
                >
                  Add
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}
      {open.length > 0 && <Contributions account={account} y={y} open={open} act={act} busy={busy} />}
      {y.pots.length > 0 && <Year key={`${y.tax_year}${JSON.stringify(y.settings)}`} account={account} y={y} act={act} busy={busy} />}

      <section aria-labelledby="pension-links" className={card}>
        <h2 id="pension-links" className={h2}>
          Check with the official services
        </h2>
        <ul className="mt-2 list-disc space-y-1 pl-5 text-[15px] leading-7">
          <li>
            <a className="font-bold text-teal-dark underline" href="https://www.gov.uk/check-state-pension" target="_blank" rel="noreferrer">
              Your State Pension forecast
            </a>
          </li>
          <li>
            <a className="font-bold text-teal-dark underline" href="https://www.gov.uk/find-pension-contact-details" target="_blank" rel="noreferrer">
              Find a lost pension
            </a>
          </li>
          <li>
            <a className="font-bold text-teal-dark underline" href="https://www.moneyhelper.org.uk/en/pensions-and-retirement" target="_blank" rel="noreferrer">
              Free pension guidance from MoneyHelper
            </a>
          </li>
        </ul>
        <p className="mt-2 text-sm text-muted">Accnomos keeps your records and does the sums. It does not give pension advice or move any money.</p>
      </section>
    </div>
  );
}

function Pots({ account, pots, total, act, busy }: { account: AccountInfo; pots: RtPot[]; total: number; act: Act; busy: boolean }) {
  const [form, setForm] = useState<{ id: string | null; pot: RtPotIn } | null>(null);
  const [value, setValue] = useState<{ id: string; date: string; amount: string; bad?: boolean } | null>(null);
  const shown = form ?? (pots.length === 0 ? { id: null, pot: blankPot } : null);
  const set = (patch: Partial<RtPotIn>) => shown && setForm({ id: shown.id, pot: { ...shown.pot, ...patch } });

  return (
    <section aria-labelledby="pension-pots" className={card}>
      <h2 id="pension-pots" className={h2}>
        Your pensions
      </h2>
      <p className="mt-1 text-sm text-muted">{total > 0 ? `Worth ${pounds(total)} together, at the last values you entered.` : "Add each pension you have, wherever it is."}</p>
      <ul className="mt-3 flex flex-col gap-2 empty:hidden">
        {pots.map((p) => (
          <li key={p.id} className={row}>
            <span>
              <strong>{p.name}</strong> · {KIND[p.kind]}
              {p.closed ? " · closed" : ""}
              <span className="block text-sm text-muted">
                {p.value_pence !== null && p.value_date ? `${pounds(p.value_pence)} on ${ukDate(p.value_date)}` : "No value entered"}
              </span>
            </span>
            {value?.id === p.id ? (
              <form
                className="flex flex-wrap items-end gap-2"
                onSubmit={async (e) => {
                  e.preventDefault();
                  const pence = toPence(value.amount);
                  if (pence === null || !value.date) return setValue({ ...value, bad: true });
                  if (await act(() => pension.setValue(account, p.id, value.date, pence), `${p.name} is worth ${pounds(pence)}`)) setValue(null);
                }}
              >
                <label className={label}>
                  Worth (£)
                  <input
                    className={`${input} w-36`}
                    inputMode="decimal"
                    aria-invalid={value.bad || undefined}
                    value={value.amount}
                    onChange={(e) => setValue({ ...value, amount: e.target.value, bad: false })}
                  />
                </label>
                <label className={label}>
                  On
                  <input className={input} type="date" value={value.date} onChange={(e) => setValue({ ...value, date: e.target.value })} />
                </label>
                <button type="submit" className={button} disabled={busy}>
                  Save
                </button>
              </form>
            ) : (
              <span className="flex flex-wrap gap-2">
                {!p.closed && (
                  <button type="button" className={quiet} aria-label={`Update value of ${p.name}`} onClick={() => setValue({ id: p.id, date: londonToday(), amount: "" })}>
                    Update value
                  </button>
                )}
                <button
                  type="button"
                  className={quiet}
                  aria-label={`Change ${p.name}`}
                  onClick={() => setForm({ id: p.id, pot: { name: p.name, kind: p.kind, relief: p.relief, bank_text: p.bank_text, closed: p.closed } })}
                >
                  Change
                </button>
              </span>
            )}
          </li>
        ))}
      </ul>
      {!shown ? (
        <button type="button" className={`${button} mt-3`} onClick={() => setForm({ id: null, pot: blankPot })}>
          Add a pension
        </button>
      ) : (
        <form
          aria-label={shown.id ? "Change pension" : "New pension"}
          className="mt-4 border-t border-border pt-4"
          onSubmit={async (e) => {
            e.preventDefault();
            const pot = { ...shown.pot, name: shown.pot.name.trim(), bank_text: shown.pot.bank_text?.trim() || null };
            if (await act(() => (shown.id ? pension.updatePot(account, shown.id, pot) : pension.addPot(account, pot)), `Saved ${pot.name}`)) setForm(null);
          }}
        >
          <div className="grid gap-3 sm:grid-cols-2">
            <label className={label}>
              Pension name
              <input className={input} required maxLength={80} value={shown.pot.name} onChange={(e) => set({ name: e.target.value })} />
            </label>
            <label className={label}>
              Type
              <select className={input} value={shown.pot.kind} onChange={(e) => set({ kind: e.target.value as PotKind })}>
                {Object.entries(KIND).map(([v, l]) => (
                  <option key={v} value={v}>
                    {l}
                  </option>
                ))}
              </select>
            </label>
            <label className={label}>
              Tax relief
              <select className={input} value={shown.pot.relief} onChange={(e) => set({ relief: e.target.value as PotRelief })}>
                {Object.entries(RELIEF).map(([v, l]) => (
                  <option key={v} value={v}>
                    {l}
                  </option>
                ))}
              </select>
            </label>
            <label className={label}>
              Name on your bank statement
              <input className={input} maxLength={60} value={shown.pot.bank_text ?? ""} onChange={(e) => set({ bank_text: e.target.value })} />
            </label>
          </div>
          {shown.id && (
            <label className="mt-3 flex min-h-11 items-center gap-3 text-[15px]">
              <input type="checkbox" className="h-5 w-5 accent-teal" checked={shown.pot.closed} onChange={(e) => set({ closed: e.target.checked })} />
              Closed or moved to another pension
            </label>
          )}
          <div className="mt-3 flex flex-wrap gap-2">
            <button type="submit" className={button} disabled={busy}>
              Save pension
            </button>
            {pots.length > 0 && (
              <button type="button" className={quiet} onClick={() => setForm(null)}>
                Cancel
              </button>
            )}
            {shown.id && (
              <button
                type="button"
                className={quiet}
                disabled={busy}
                onClick={async () => {
                  if (await act(() => pension.removePot(account, shown.id!), "Pension removed")) setForm(null);
                }}
              >
                Remove pension
              </button>
            )}
          </div>
        </form>
      )}
    </section>
  );
}

function Contributions({ account, y, open, act, busy }: { account: AccountInfo; y: RtPensionYear; open: RtPot[]; act: Act; busy: boolean }) {
  const [f, setF] = useState({ pot: "", date: londonToday(), amount: "", by: "me" as "me" | "employer" });
  const [bad, setBad] = useState(false);
  const pot = open.find((p) => p.id === f.pot) ?? open[0];
  return (
    <section aria-labelledby="pension-in" className={card}>
      <h2 id="pension-in" className={h2}>
        Payments in
      </h2>
      <form
        aria-label="New payment"
        className="mt-3"
        onSubmit={async (e) => {
          e.preventDefault();
          const pence = toPence(f.amount);
          setBad(!pence);
          if (!pence) return;
          if (await act(() => pension.addContribution(account, { pot_id: pot.id, date: f.date, pence, by: f.by }), `Added ${pounds(pence)} into ${pot.name}`)) setF({ ...f, amount: "" });
        }}
      >
        <div className="grid gap-3 sm:grid-cols-2">
          <label className={label}>
            Into
            <select className={input} value={pot.id} onChange={(e) => setF({ ...f, pot: e.target.value })}>
              {open.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>
          </label>
          <label className={label}>
            Paid by
            <select className={input} value={f.by} onChange={(e) => setF({ ...f, by: e.target.value as "me" | "employer" })}>
              <option value="me">Me</option>
              <option value="employer">My employer or company</option>
            </select>
          </label>
          <label className={label}>
            Amount paid (£)
            <input className={input} inputMode="decimal" value={f.amount} aria-invalid={bad || undefined} onChange={(e) => setF({ ...f, amount: e.target.value })} />
          </label>
          <label className={label}>
            Paid on
            <input className={input} type="date" required value={f.date} onChange={(e) => setF({ ...f, date: e.target.value })} />
          </label>
        </div>
        {f.by === "me" && pot.relief === "relief_at_source" && <p className="mt-2 text-sm text-muted">Enter what left your account. The 20% your provider adds is worked out for you.</p>}
        {bad && (
          <p role="alert" className="mt-2 text-[15px] font-bold text-warn-ink">
            The amount is in pounds, such as 200 or 72.40.
          </p>
        )}
        <button type="submit" className={`${button} mt-3`} disabled={busy}>
          Add payment
        </button>
      </form>
      {y.contributions.length > 0 && (
        <ul aria-label="Payments this tax year" className="mt-4 flex flex-col gap-2">
          {y.contributions.map((c) => (
            <li key={c.id} className={row}>
              <span>
                <strong>{pounds(c.pence)}</strong> on {ukDate(c.date)}
                <span className="block text-sm text-muted">
                  {c.pot_name}
                  {c.by === "employer" ? " · from my employer" : ""}
                  {c.relief_added_pence > 0 ? ` · ${pounds(c.relief_added_pence)} tax relief added` : ""}
                </span>
              </span>
              <button
                type="button"
                className={quiet}
                disabled={busy}
                aria-label={`Remove ${pounds(c.pence)} on ${ukDate(c.date)}`}
                onClick={() => act(() => pension.removeContribution(account, c.id), "Payment removed")}
              >
                Remove
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

function Year({ account, y, act, busy }: { account: AccountInfo; y: RtPensionYear; act: Act; busy: boolean }) {
  const s = y.settings;
  const [f, setF] = useState({
    flexible: s.flexibly_accessed,
    carry: toField(s.carry_forward[y.tax_year] ?? 0),
    earned: y.tax_year in s.earnings ? (s.earnings[y.tax_year] / 100).toFixed(2) : "",
  });
  const [bad, setBad] = useState(false);
  const line = (name: string, value: number, strong = false) => (
    <div className="flex justify-between gap-3 border-b border-border py-2 text-[15px] last:border-0">
      <dt className={strong ? "font-bold" : ""}>{name}</dt>
      <dd className={`tabular-nums ${strong ? "font-bold" : ""}`}>{pounds(value)}</dd>
    </div>
  );
  return (
    <section aria-labelledby="pension-year" className={card}>
      <h2 id="pension-year" className={h2}>
        Tax year {yearLabel(y.tax_year)}
      </h2>
      <dl className="mt-3">
        {line("You paid", y.paid_pence)}
        {line("Basic rate tax relief added by your providers", y.relief_added_pence)}
        {line("Your employer paid", y.employer_pence)}
        {line("Counted towards your allowance", y.counted_pence, true)}
        {line("Your annual allowance", y.allowance_pence)}
        {line(y.left_pence >= 0 ? "Allowance left" : "Over the allowance by", Math.abs(y.left_pence), true)}
      </dl>
      {y.self_assessment_gross_pence > 0 && (
        <p className="mt-3 text-[15px]">
          For Self Assessment, your payments with the relief added come to <strong>{pounds(y.self_assessment_gross_pence)}</strong>. If you pay tax above the basic
          rate, that is the figure to claim the rest of your relief on.
        </p>
      )}
      {y.warnings.length > 0 && (
        <ul className="mt-3 list-disc pl-5 text-[15px] text-ink">
          {y.warnings.map((w) => (
            <li key={w}>{w}</li>
          ))}
        </ul>
      )}
      <details className="mt-3">
        <summary className="cursor-pointer text-[15px] font-bold text-teal-dark">Make the allowance fit you</summary>
        <form
          className="mt-3"
          onSubmit={(e) => {
            e.preventDefault();
            const carry = f.carry.trim() ? toPence(f.carry) : 0;
            const earned = f.earned.trim() ? toPence(f.earned) : null;
            const wrong = carry === null || (f.earned.trim() !== "" && earned === null);
            setBad(wrong);
            if (wrong) return;
            const earnings = { ...s.earnings };
            if (earned === null) delete earnings[y.tax_year];
            else earnings[y.tax_year] = earned;
            void act(
              () => pension.saveSettings(account, { flexibly_accessed: f.flexible, carry_forward: { ...s.carry_forward, [y.tax_year]: carry }, earnings }),
              "Allowance updated",
            );
          }}
        >
          <div className="grid items-end gap-3 sm:grid-cols-2">
            <label className={label}>
              Unused allowance from the last 3 years (£)
              <input className={input} inputMode="decimal" value={f.carry} onChange={(e) => setF({ ...f, carry: e.target.value })} />
            </label>
            <label className={label}>
              Earnings from work this year (£)
              <input className={input} inputMode="decimal" value={f.earned} onChange={(e) => setF({ ...f, earned: e.target.value })} />
            </label>
          </div>
          <label className="mt-3 flex min-h-11 items-center gap-3 text-[15px]">
            <input type="checkbox" className="h-5 w-5 shrink-0 accent-teal" checked={f.flexible} onChange={(e) => setF({ ...f, flexible: e.target.checked })} />
            I have taken money flexibly from a pension (beyond the tax-free part), so my allowance is £10,000
          </label>
          {bad && (
            <p role="alert" className="mt-2 text-[15px] font-bold text-warn-ink">
              Amounts are in pounds, such as 20000.
            </p>
          )}
          <p className="mt-2 text-sm text-muted">
            With income over £200,000 your allowance can be lower; that is not worked out here.{" "}
            <a className="font-bold text-teal-dark underline" href="https://www.gov.uk/tax-on-your-private-pension/annual-allowance" target="_blank" rel="noreferrer">
              HMRC&apos;s annual allowance rules
            </a>
          </p>
          <button type="submit" className={`${button} mt-3`} disabled={busy}>
            Save
          </button>
        </form>
      </details>
    </section>
  );
}
