"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import type { AccountInfo } from "@azure/msal-browser";
import { useAccount } from "@/components/jobs/useAccount";
import Renewals from "@/components/renewals/Renewals";
import SignInCta from "@/components/SignInCta";
import { LoadingSkeleton, RuntimeErrorNote, isAuthError, isServerError } from "@/components/States";
import { button, card, h2, input, label, londonToday, plain, pounds, quiet, row, statusNote, yearLabel } from "@/components/forms/ui";
import { PLATFORMS, driver, setDriverOn, type RtDriverDraft, type RtDriverFile, type RtDriverSummary, type RtStatement, type RtThreshold } from "@/lib/driver";
import { isSupported, MAX_FILE_BYTES, uniqueName } from "@/lib/bulk-intake";
import { FOLDER } from "@/lib/folders";
import { listChildren, putSmallFile } from "@/lib/graph";
import { taxYearOf } from "@/lib/property";
import { runtime, ukDate, type RtVehicle } from "@/lib/runtime";
import StatementForm from "./StatementForm";

export default function LiveDriving() {
  const account = useAccount();
  const [on, setOn] = useState<boolean | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    if (!account) return;
    let stale = false;
    driver.settings(account).then(
      (s) => {
        if (stale) return;
        setOn(s.driver_mode);
        setDriverOn(s.driver_mode);
      },
      (e: Error) => !stale && setError(e.message),
    );
    return () => {
      stale = true;
    };
  }, [account]);

  if (account === undefined) return <LoadingSkeleton lines={3} label="Loading Driving…" />;
  if (!account)
    return (
      <p className={`${card} flex flex-wrap items-center gap-x-3 gap-y-2 text-[15px] leading-7 text-muted`}>
        <SignInCta />
        <span>to keep your driving records in your own storage.</span>
      </p>
    );
  if (error) return <RuntimeErrorNote message={error} />;
  if (on === null) return <LoadingSkeleton lines={3} label="Loading Driving…" />;
  if (!on)
    return (
      <section aria-labelledby="driving-off" className={card}>
        <h2 id="driving-off" className={h2}>
          Do you drive private hire?
        </h2>
        <p className="mt-1 text-[15px] leading-7 text-muted">
          Turn this on to add Driving to your menu. Earnings statements that arrive by email will then wait here instead of in Review.
        </p>
        <button
          type="button"
          className={`${button} mt-3`}
          onClick={async () => {
            try {
              await driver.saveSettings(account, true);
              setDriverOn(true);
              setOn(true);
            } catch (e) {
              setError((e as Error).message);
            }
          }}
        >
          Turn on driver pages
        </button>
      </section>
    );
  return <Signed account={account} />;
}

function Signed({ account }: { account: AccountInfo }) {
  const [taxYear, setTaxYear] = useState(taxYearOf(londonToday()));
  const [summary, setSummary] = useState<RtDriverSummary | null>(null);
  const [rows, setRows] = useState<RtStatement[]>([]);
  const [files, setFiles] = useState<RtDriverFile[]>([]);
  const [vehicles, setVehicles] = useState<RtVehicle[]>([]);
  const [form, setForm] = useState<{ key: string; draft: RtDriverDraft | null } | null>(null);
  const [note, setNote] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);

  const load = useCallback(async () => {
    const [s, r, f, v] = await Promise.all([driver.summary(account, taxYear), driver.statements(account, taxYear), driver.inbox(account), runtime.vehicles(account)]);
    setSummary(s);
    setRows(r);
    setFiles(f);
    setVehicles(v.filter((x) => x.active));
  }, [account, taxYear]);
  const fail = (e: unknown) => {
    const msg = (e as Error).message ?? String(e);
    if (isAuthError(msg) || isServerError(msg)) setError(msg);
    else setNote(plain(e));
  };
  useEffect(() => {
    queueMicrotask(() => load().catch(fail));
  }, [load]);

  async function act(key: string, fn: () => Promise<string | null>) {
    setBusy(key);
    setNote(null);
    try {
      const done = await fn();
      await load();
      setNote(done);
    } catch (e) {
      // A document the AI cannot read is not a broken page: say so and offer the form.
      if (key.startsWith("read-")) setNote(`${plain(e)} You can type the figures in instead.`);
      else fail(e);
    } finally {
      setBusy(null);
    }
  }

  /** Into 00 Inbox under a name that keeps it on this page (app/driver.py UPLOAD_PREFIX), then read. */
  async function upload(file: File): Promise<null> {
    if (!isSupported(file.name) || /\.(csv|zip)$/i.test(file.name)) throw new Error("Choose a PDF or a photo of the statement.");
    if (file.size === 0 || file.size > MAX_FILE_BYTES) throw new Error("That file is empty or over 4 MB.");
    const taken = await listChildren(account, FOLDER.inbox).then(
      (all) => new Set(all.map((c) => c.name.toLowerCase())),
      () => new Set<string>(),
    );
    const name = uniqueName(`Driver statement ${file.name}`, taken);
    const item = await putSmallFile(account, `${FOLDER.inbox}/${name}`, file, file.type || "application/octet-stream");
    const saved = item?.name || name;
    setFiles((old) => [...old, { name: saved, platform: "other", size: file.size }]);
    setForm({ key: saved, draft: await driver.read(account, saved) });
    return null;
  }

  if (error) return <RuntimeErrorNote message={error} />;
  if (!summary) return note ? <p role="status" className={statusNote}>{note}</p> : <LoadingSkeleton lines={4} label="Loading your driving figures…" />;
  const now = taxYearOf(londonToday());
  const before = `${Number(now.slice(0, 4)) - 1}-${now.slice(2, 4)}`;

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
          {[now, before].map((y) => (
            <option key={y} value={y}>
              {yearLabel(y)}
            </option>
          ))}
        </select>
      </label>

      <YearCard s={summary} />

      <section aria-labelledby="driving-statements" className={card}>
        <h2 id="driving-statements" className={h2}>
          Earnings statements
        </h2>
        <p className="mt-1 text-sm text-muted">
          Record the whole statement, not just what reached your bank. HMRC counts the fares as your sales and the commission as a cost.
        </p>
        {files.length > 0 && (
          <ul aria-label="Statements waiting" className="mt-3 flex flex-col gap-2">
            {files.map((f) => (
              <li key={f.name} className={row}>
                <span className="min-w-0">
                  <strong>{PLATFORMS[f.platform]}</strong>
                  <span className="block break-all text-sm text-muted">{f.name}</span>
                </span>
                <span className="flex flex-wrap gap-2">
                  <button
                    type="button"
                    className={button}
                    disabled={busy !== null}
                    onClick={() =>
                      act(`read-${f.name}`, async () => {
                        const draft = await driver.read(account, f.name);
                        setForm({ key: f.name, draft });
                        return null;
                      })
                    }
                  >
                    {busy === `read-${f.name}` ? "Reading…" : "Read it"}
                  </button>
                  <button
                    type="button"
                    className={quiet}
                    disabled={busy !== null}
                    onClick={() => act("release", () => driver.release(account, f.name).then(() => "Left for Review. Scan your Inbox there to read it."))}
                  >
                    Not my earnings
                  </button>
                </span>
              </li>
            ))}
          </ul>
        )}
        {form ? (
          <StatementForm
            key={form.key}
            account={account}
            draft={form.draft}
            onCancel={() => setForm(null)}
            onSaved={(s) => {
              setForm(null);
              void act("saved", async () => `Recorded ${pounds(s.gross_pence)} from ${s.name}`);
            }}
          />
        ) : (
          <div className="mt-3 flex flex-wrap items-end gap-3">
            <label className={label}>
              Upload a statement (PDF or photo)
              <input
                type="file"
                accept="image/*,.pdf,application/pdf"
                className="block max-w-full text-[15px] font-normal"
                disabled={busy !== null}
                onChange={(e) => {
                  const file = e.target.files?.[0];
                  e.target.value = "";
                  if (file) void act("read-upload", () => upload(file));
                }}
              />
            </label>
            <button type="button" className={quiet} disabled={busy !== null} onClick={() => setForm({ key: "typed", draft: null })}>
              Type in a statement
            </button>
            {busy === "read-upload" && (
              <p role="status" className="text-[15px]">
                Uploading and reading…
              </p>
            )}
          </div>
        )}
        {rows.length > 0 && (
          <ul aria-label="Recorded statements" className="mt-4 flex flex-col gap-2">
            {rows.map((r) => (
              <li key={r.id} className={row}>
                <span>
                  <strong>{r.name}</strong> · {ukDate(r.period_start)} to {ukDate(r.period_end)}
                  <span className="block text-sm text-muted">
                    {pounds(r.gross_pence)} in, {pounds(r.commission_pence)} commission, {pounds(r.paid_pence)} to your bank
                    {r.undone ? " · undone" : ""}
                  </span>
                </span>
                {!r.undone && (
                  <button
                    type="button"
                    className={quiet}
                    aria-label={`Undo ${r.name}, ${ukDate(r.period_start)}`}
                    disabled={busy !== null}
                    onClick={() => act("undo", () => driver.undo(account, r.id).then(() => `Undid the ${r.name} statement`))}
                  >
                    Undo
                  </button>
                )}
              </li>
            ))}
          </ul>
        )}
      </section>

      <Miles vehicles={vehicles} busy={busy !== null} onAdd={(entry) => act("miles", () => runtime.addMileage(account, entry).then(() => `Logged ${entry.miles} miles`))} />
      <Renewals account={account} area="driver" />
      <HowItArrives />
    </div>
  );
}

function Figure({ name, value, note }: { name: string; value: string; note?: string }) {
  return (
    <div className="rounded-xl bg-ground px-4 py-3">
      <dt className="text-sm font-bold text-muted">{name}</dt>
      <dd className="text-[22px] font-extrabold tabular-nums">{value}</dd>
      {note && <dd className="text-sm text-muted">{note}</dd>}
    </div>
  );
}

function Limit({ name, t }: { name: string; t: RtThreshold }) {
  return (
    <div className="mt-3">
      <p className="flex flex-wrap justify-between gap-2 text-[15px] font-bold">
        <span>{name}</span>
        <span className={t.over ? "text-warn-ink" : ""}>
          {pounds(t.so_far_pence)} of {pounds(t.limit_pence)}
        </span>
      </p>
      <progress className="mt-1 h-2 w-full accent-teal" aria-label={name} max={t.limit_pence} value={Math.max(0, Math.min(t.so_far_pence, t.limit_pence))} />
      <p className="text-sm text-muted">{t.note}</p>
    </div>
  );
}

function YearCard({ s }: { s: RtDriverSummary }) {
  return (
    <section aria-labelledby="driving-year" className={card}>
      <h2 id="driving-year" className={h2}>
        Your year, {yearLabel(s.tax_year)}
      </h2>
      <dl className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <Figure name="Fares, tips and extras" value={pounds(s.gross_pence)} />
        <Figure name="Commission" value={pounds(s.commission_pence)} />
        <Figure name="Business miles" value={s.business_miles.toLocaleString("en-GB")} note={`${pounds(s.mileage_allowance_pence)} mileage allowance`} />
        <Figure name="Left after these costs" value={pounds(s.after_costs_pence)} note="Before insurance, licences and other receipts" />
      </dl>
      {s.platforms.length > 0 && (
        <div className="mt-4 overflow-x-auto">
          <table className="w-full text-left text-[15px] tabular-nums">
            <caption className="sr-only">Each platform this tax year</caption>
            <thead>
              <tr className="text-sm text-muted">
                <th scope="col" className="py-1 pr-3">Platform</th>
                <th scope="col" className="py-1 pr-3">Money in</th>
                <th scope="col" className="py-1 pr-3">Commission</th>
                <th scope="col" className="py-1">To your bank</th>
              </tr>
            </thead>
            <tbody>
              {s.platforms.map((p) => (
                <tr key={p.name} className="border-t border-border">
                  <th scope="row" className="py-2 pr-3 font-bold">{p.name}</th>
                  <td className="py-2 pr-3">{pounds(p.gross_pence)}</td>
                  <td className="py-2 pr-3">
                    {pounds(p.commission_pence)}
                    {p.commission_percent !== null && p.commission_pence > 0 ? ` (${p.commission_percent}%)` : ""}
                  </td>
                  <td className="py-2">{pounds(p.paid_pence)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <Limit name="VAT registration limit" t={s.vat} />
      {s.mtd && <Limit name="Making Tax Digital for Income Tax" t={s.mtd} />}
      {s.warnings.length > 0 && (
        <ul className="mt-3 list-disc pl-5 text-sm text-ink">
          {s.warnings.map((w) => (
            <li key={w}>{w}</li>
          ))}
        </ul>
      )}
    </section>
  );
}

function Miles({
  vehicles,
  busy,
  onAdd,
}: {
  vehicles: RtVehicle[];
  busy: boolean;
  onAdd: (e: { vehicle_id: string; date: string; from: string; to: string; miles: number; purpose: string; job_id: null }) => void;
}) {
  const [f, setF] = useState({ vehicle: "", date: londonToday(), miles: "" });
  const [error, setError] = useState<string | null>(null);
  const vehicle = f.vehicle || vehicles[0]?.id;
  return (
    <section aria-labelledby="driving-miles" className={card}>
      <h2 id="driving-miles" className={h2}>
        Today&apos;s miles
      </h2>
      <p className="mt-1 text-sm text-muted">
        One total for the shift: with passengers, to pick-ups and between jobs. Driving from home to where you start work usually does not count.{" "}
        <Link href="/vehicles" className="font-bold text-teal-dark underline">
          Vehicles and mileage
        </Link>{" "}
        has the full log and the quarterly claim.
      </p>
      {!vehicle ? (
        <p className="mt-3 text-[15px]">
          Add your car on{" "}
          <Link href="/vehicles" className="font-bold text-teal-dark underline">
            Vehicles and mileage
          </Link>{" "}
          first.
        </p>
      ) : (
        <form
          className="mt-3 flex flex-wrap items-end gap-3"
          onSubmit={(e) => {
            e.preventDefault();
            const miles = Number(f.miles);
            if (!/^\d{1,4}(\.\d)?$/.test(f.miles.trim()) || !(miles > 0)) return setError("Enter the miles, such as 84 or 84.5.");
            setError(null);
            onAdd({ vehicle_id: vehicle, date: f.date, from: "Shift start", to: "Shift end", miles, purpose: "Private hire driving", job_id: null });
            setF({ ...f, miles: "" });
          }}
        >
          {vehicles.length > 1 && (
            <label className={label}>
              Vehicle
              <select className={input} value={vehicle} onChange={(e) => setF({ ...f, vehicle: e.target.value })}>
                {vehicles.map((v) => (
                  <option key={v.id} value={v.id}>
                    {v.name}
                  </option>
                ))}
              </select>
            </label>
          )}
          <label className={label}>
            Date driven
            <input className={input} type="date" value={f.date} onChange={(e) => setF({ ...f, date: e.target.value })} />
          </label>
          <label className={label}>
            Miles
            <input className={`${input} w-28`} inputMode="decimal" value={f.miles} onChange={(e) => setF({ ...f, miles: e.target.value })} />
          </label>
          <button type="submit" className={button} disabled={busy}>
            Log miles
          </button>
        </form>
      )}
      {error && (
        <p role="alert" className="mt-2 text-[15px] font-bold text-warn-ink">
          {error}
        </p>
      )}
    </section>
  );
}

function HowItArrives() {
  return (
    <section aria-labelledby="driving-how" className={card}>
      <h2 id="driving-how" className={h2}>
        Getting your statements in
      </h2>
      <ul className="mt-2 list-disc space-y-1 pl-5 text-[15px] leading-7">
        <li>
          <strong>Addison Lee:</strong> its weekly invoices come by email. Turn on email intake in{" "}
          <Link href="/settings" className="font-bold text-teal-dark underline">
            Settings
          </Link>{" "}
          and each one waits at the top of this page.
        </li>
        <li>
          <strong>Uber:</strong> download the weekly statement as a PDF from your earnings at drivers.uber.com, then upload it here.
        </li>
        <li>
          <strong>Bolt:</strong> download the monthly report from the driver portal, then upload it here.
        </li>
      </ul>
      <p className="mt-2 text-sm text-muted">
        PDFs, photos and emails can be read; type in the figures from a spreadsheet. Accnomos does not sign in to Uber, Bolt or Addison Lee for you.
      </p>
    </section>
  );
}
