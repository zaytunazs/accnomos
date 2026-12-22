"use client";

import { useCallback, useEffect, useState } from "react";
import type { AccountInfo } from "@azure/msal-browser";
import { button, card, h2, input, label, plain, quiet, row } from "@/components/forms/ui";
import { ukDate } from "@/lib/runtime";
import { renewals, type RenewalArea, type RtRenewal } from "@/lib/renewals";

const TEXT: Record<RenewalArea, { title: string; lead: string }> = {
  driver: { title: "Licences and dates", lead: "Your private hire licences, MOT, insurance and vehicle tax. Type the date each one runs out." },
  property: {
    title: "Certificates and dates",
    lead: "Gas safety is usually every 12 months and an electrical report at least every 5 years for a private let in England. Rules differ across the UK, so type the date on your own document.",
  },
};

function left(r: RtRenewal): string {
  if (r.days_left < 0) return `${-r.days_left} day${r.days_left === -1 ? "" : "s"} overdue`;
  if (r.days_left === 0) return "Runs out today";
  return `${r.days_left} day${r.days_left === 1 ? "" : "s"} left`;
}

/** Documents that run out, for the Driving and Property pages. The calendar sync picks the dates up too. */
export default function Renewals({ account, area, properties = [] }: { account: AccountInfo; area: RenewalArea; properties?: { id: string; name: string }[] }) {
  const [kinds, setKinds] = useState<{ kind: string; label: string }[]>([]);
  const [rows, setRows] = useState<RtRenewal[] | null>(null);
  const [form, setForm] = useState({ kind: "", other: "", due: "", property: "" });
  const [renew, setRenew] = useState<{ id: string; due: string } | null>(null);
  const [note, setNote] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const id = `renewals-${area}`;

  const load = useCallback(async () => {
    const [k, r] = await Promise.all([renewals.kinds(account), renewals.list(account, area)]);
    setKinds(k.filter((x) => x.area === area));
    setRows(r);
  }, [account, area]);
  useEffect(() => {
    queueMicrotask(() => load().catch((e) => setNote(plain(e))));
  }, [load]);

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

  async function add() {
    const kind = form.kind || kinds[0]?.kind;
    if (!kind) return;
    if (!form.due) return setNote("Enter the date it runs out.");
    if (kind === "other" && !form.other.trim()) return setNote("Say what it is.");
    const body = { area, kind, label: kind === "other" ? form.other.trim() : null, due: form.due, property_id: form.property || null };
    if (await act(() => renewals.add(account, body), "Date added")) setForm({ ...form, other: "", due: "" });
  }

  const nameOf = (pid: string | null | undefined) => properties.find((p) => p.id === pid)?.name;

  return (
    <section aria-labelledby={id} className={card}>
      <h2 id={id} className={h2}>
        {TEXT[area].title}
      </h2>
      <p className="mt-1 text-sm text-muted">{TEXT[area].lead}</p>
      {note && (
        <p role="status" className="mt-3 rounded-xl bg-ground px-4 py-3 text-[15px] text-ink">
          {note}
        </p>
      )}
      {rows && rows.length > 0 && (
        <ul className="mt-3 flex flex-col gap-2">
          {rows.map((r) => (
            <li key={r.id} className={row}>
              <span>
                <strong>{r.label}</strong>
                {nameOf(r.property_id) ? ` · ${nameOf(r.property_id)}` : ""}
                <span className="block text-sm text-muted">
                  {ukDate(r.due)} · <span className={r.state === "ok" ? "" : "font-bold text-warn-ink"}>{left(r)}</span>
                </span>
              </span>
              {renew?.id === r.id ? (
                <span className="flex flex-wrap items-end gap-2">
                  <label className={label}>
                    New date
                    <input className={input} type="date" value={renew.due} onChange={(e) => setRenew({ ...renew, due: e.target.value })} />
                  </label>
                  <button
                    type="button"
                    className={button}
                    disabled={busy || !renew.due}
                    onClick={async () => {
                      const body = { area, kind: r.kind, label: r.label, due: renew.due, property_id: r.property_id, note: r.note };
                      if (await act(() => renewals.update(account, r.id, body), `${r.label} renewed`)) setRenew(null);
                    }}
                  >
                    Save
                  </button>
                </span>
              ) : (
                <span className="flex flex-wrap gap-2">
                  <button type="button" className={quiet} aria-label={`Renewed: ${r.label}`} onClick={() => setRenew({ id: r.id, due: "" })}>
                    Renewed
                  </button>
                  <button type="button" className={quiet} aria-label={`Remove ${r.label}`} disabled={busy} onClick={() => act(() => renewals.remove(account, r.id), "Date removed")}>
                    Remove
                  </button>
                </span>
              )}
            </li>
          ))}
        </ul>
      )}
      <div className="mt-4 grid gap-3 sm:grid-cols-2">
        <label className={label}>
          Document
          <select className={input} value={form.kind || kinds[0]?.kind || ""} onChange={(e) => setForm({ ...form, kind: e.target.value })}>
            {kinds.map((k) => (
              <option key={k.kind} value={k.kind}>
                {k.label}
              </option>
            ))}
          </select>
        </label>
        {form.kind === "other" && (
          <label className={label}>
            What it is
            <input className={input} value={form.other} maxLength={80} onChange={(e) => setForm({ ...form, other: e.target.value })} />
          </label>
        )}
        {properties.length > 0 && (
          <label className={label}>
            Which property
            <select className={input} value={form.property} onChange={(e) => setForm({ ...form, property: e.target.value })}>
              <option value="">All my properties</option>
              {properties.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>
          </label>
        )}
        <label className={label}>
          Runs out on
          <input className={input} type="date" value={form.due} onChange={(e) => setForm({ ...form, due: e.target.value })} />
        </label>
      </div>
      <button type="button" className={`${button} mt-3`} disabled={busy} onClick={add}>
        Add date
      </button>
    </section>
  );
}
