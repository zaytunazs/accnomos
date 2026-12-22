"use client";

import { useState } from "react";
import type { AccountInfo } from "@azure/msal-browser";
import { button, input, label, plain, pounds, quiet, toField, toPence } from "@/components/forms/ui";
import { MONEY_IN, PAID, PLATFORMS, TAKEN_OFF, driver, type AmountKey, type DriverPlatform, type RtDriverDraft, type RtStatement } from "@/lib/driver";

const KEYS = [...MONEY_IN, ...TAKEN_OFF, ...PAID].map(([k]) => k);

function start(draft: RtDriverDraft | null) {
  return {
    platform: draft?.platform ?? ("uber" as DriverPlatform),
    name: draft?.platform_name ?? "",
    from: draft?.period_start ?? "",
    to: draft?.period_end ?? "",
    paidOn: draft?.paid_on ?? "",
    reference: draft?.reference ?? "",
    amounts: Object.fromEntries(KEYS.map((k) => [k, draft ? toField(draft.amounts[k]) : ""])) as Record<AmountKey, string>,
  };
}

/** One earnings statement: typed from the document, or filled in from what the AI read. Must add up to save. */
export default function StatementForm({
  account,
  draft,
  onSaved,
  onCancel,
}: {
  account: AccountInfo;
  draft: RtDriverDraft | null;
  onSaved: (s: RtStatement) => void;
  onCancel: () => void;
}) {
  const [f, setF] = useState(() => start(draft));
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const pence = (k: AmountKey) => (f.amounts[k].trim() ? toPence(f.amounts[k]) : 0);
  const sum = (rows: readonly (readonly [AmountKey, string])[]) => rows.reduce((n, [k]) => n + (pence(k) ?? 0), 0);
  const came = sum(MONEY_IN);
  const off = sum(TAKEN_OFF);
  const gap = came - off - sum(PAID);

  async function save() {
    if (KEYS.some((k) => pence(k) === null)) return setError("Amounts are in pounds, such as 845 or 72.40.");
    if (!f.from || !f.to) return setError("Enter the first and last day the statement covers.");
    if (gap !== 0) return setError(`It does not add up yet: ${pounds(Math.abs(gap))} ${gap > 0 ? "of the money in is not accounted for" : "too much is accounted for"}.`);
    setBusy(true);
    setError(null);
    try {
      const amounts = Object.fromEntries(KEYS.map((k) => [k, pence(k) ?? 0])) as Record<AmountKey, number>;
      onSaved(
        await driver.record(account, {
          ...amounts,
          platform: f.platform,
          platform_name: f.platform === "other" ? f.name.trim() || null : null,
          period_start: f.from,
          period_end: f.to,
          paid_on: f.paidOn || null,
          reference: f.reference.trim() || null,
          file: draft?.file ?? null,
        }),
      );
    } catch (e) {
      setError(plain(e));
      setBusy(false);
    }
  }

  const field = ([k, text]: readonly [AmountKey, string]) => (
    <label key={k} className={label}>
      {text} (£)
      <input className={input} inputMode="decimal" value={f.amounts[k]} onChange={(e) => setF({ ...f, amounts: { ...f.amounts, [k]: e.target.value } })} />
    </label>
  );
  const group = (title: string, rows: readonly (readonly [AmountKey, string])[]) => (
    <fieldset className="mt-4">
      <legend className="text-[15px] font-extrabold">{title}</legend>
      <div className="mt-2 grid items-end gap-3 sm:grid-cols-2">{rows.map(field)}</div>
    </fieldset>
  );

  return (
    <form
      aria-label="Earnings statement"
      className="mt-4 border-t border-border pt-4"
      onSubmit={(e) => {
        e.preventDefault();
        void save();
      }}
    >
      {draft && (
        <div className="mb-3 rounded-xl bg-ground px-4 py-3 text-[15px]">
          <p>
            Read from <strong className="break-all">{draft.file}</strong>. Check every figure against the document before you save.
          </p>
          {draft.problems.length > 0 && (
            <ul className="mt-1 list-disc pl-5 font-bold text-warn-ink">
              {draft.problems.map((p) => (
                <li key={p}>{p}</li>
              ))}
            </ul>
          )}
        </div>
      )}
      <div className="grid gap-3 sm:grid-cols-2">
        <label className={label}>
          From
          <select className={input} value={f.platform} onChange={(e) => setF({ ...f, platform: e.target.value as DriverPlatform })}>
            {Object.entries(PLATFORMS).map(([v, l]) => (
              <option key={v} value={v}>
                {l}
              </option>
            ))}
          </select>
        </label>
        {f.platform === "other" && (
          <label className={label}>
            Operator&apos;s name
            <input className={input} value={f.name} maxLength={80} onChange={(e) => setF({ ...f, name: e.target.value })} />
          </label>
        )}
        <label className={label}>
          First day
          <input className={input} type="date" value={f.from} onChange={(e) => setF({ ...f, from: e.target.value })} />
        </label>
        <label className={label}>
          Last day
          <input className={input} type="date" value={f.to} onChange={(e) => setF({ ...f, to: e.target.value })} />
        </label>
        <label className={label}>
          Paid on
          <input className={input} type="date" value={f.paidOn} onChange={(e) => setF({ ...f, paidOn: e.target.value })} />
        </label>
        <label className={label}>
          Statement number
          <input className={input} value={f.reference} maxLength={60} onChange={(e) => setF({ ...f, reference: e.target.value })} />
        </label>
      </div>
      {group("Money in", MONEY_IN)}
      {group("Taken off", TAKEN_OFF)}
      {group("Where the rest went", PAID)}
      <p className="mt-4 text-[15px]" aria-live="polite">
        Money in <strong>{pounds(came)}</strong>, taken off <strong>{pounds(off)}</strong>.{" "}
        {came > 0 && (gap === 0 ? "It adds up." : <strong className="text-warn-ink">{pounds(Math.abs(gap))} {gap > 0 ? "still to account for" : "too much accounted for"}.</strong>)}
      </p>
      {error && (
        <p role="alert" className="mt-2 text-[15px] font-bold text-warn-ink">
          {error}
        </p>
      )}
      <div className="mt-3 flex flex-wrap gap-2">
        <button type="submit" className={button} disabled={busy}>
          Save to my books
        </button>
        <button type="button" className={quiet} onClick={onCancel}>
          Cancel
        </button>
      </div>
    </form>
  );
}
