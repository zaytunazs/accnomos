"use client";

import { useEffect, useState } from "react";
import { RELAY_URL } from "./ai-config";
import { isDemo } from "./demo";

/**
 * What can be filed to HMRC from Accnomos right now (relay GET /hmrc/status, services/hmrc-relay/relay/routes.py).
 * Filing is offered only where it reaches HMRC's live service; until then the pages show it greyed out
 * (components/filing/FilingOff.tsx) and point at the "File it yourself" files. VAT and Income Tax are separate
 * answers, so one can be switched on without the other: VAT turns on by itself once the relay runs with HMRC's
 * production credentials (HMRC_ENV=production); Income Tax has no live route on the relay yet.
 *
 * HMRC's sandbox is for testing the integration, not for customers: its flow is only in a build made with
 * NEXT_PUBLIC_HMRC_SANDBOX=1 (sandboxFiling below; docs/PRODUCTION.md).
 */

/** The one sentence shown wherever filing to HMRC from Accnomos is off (the relay and the runtime use it too). */
export const PLANNED = "Filing to HMRC from Accnomos is planned.";

export interface HmrcStatus {
  environment: "sandbox" | "production";
  /** VAT returns go to HMRC's live service from this app. */
  vatLive: boolean;
  /** The VAT Submit flow is there at all (live, or to the sandbox in a sandbox build). */
  vatSubmit: boolean;
  /** Always false: the relay has no live Income Tax route. */
  itsaLive: false;
  /** The Income Tax flow is there (sandbox builds only). */
  itsaSubmit: boolean;
  /** False when the relay couldn't be asked. */
  known: boolean;
}

interface RelayStatus {
  environment?: string;
  configured?: boolean;
  vat?: { live_filing?: boolean; submit_available?: boolean };
  itsa?: { submit_available?: boolean };
}

const OFF: HmrcStatus = { environment: "sandbox", vatLive: false, vatSubmit: false, itsaLive: false, itsaSubmit: false, known: false };
const SANDBOX: HmrcStatus = { ...OFF, vatSubmit: true, itsaSubmit: true };

/** Test-mode builds only: a spec turns the sandbox flow on for its page (e2e/fixtures.ts hmrcSandbox). */
export const SANDBOX_TEST_KEY = "accnomos.test.hmrc-sandbox";

/** Whether this build has the HMRC sandbox flow, for testing the integration. Off for customers and in the demo. */
export function sandboxFiling(): boolean {
  // Written out so the bundler folds it: production builds never read localStorage here.
  if (process.env.NEXT_PUBLIC_TEST_MODE === "1") {
    try {
      if (window.localStorage.getItem(SANDBOX_TEST_KEY) === "1") return true;
    } catch {
      /* storage blocked: the build flag */
    }
  }
  return process.env.NEXT_PUBLIC_HMRC_SANDBOX === "1";
}

export function readStatus(j: RelayStatus | null, demo: boolean, sandbox: boolean): HmrcStatus {
  if (!j || (j.environment !== "sandbox" && j.environment !== "production")) return sandbox ? SANDBOX : OFF;
  if (demo) return { ...(sandbox ? SANDBOX : OFF), known: true }; // a demo never files for real
  const production = j.environment === "production";
  const vatLive = production && j.vat?.live_filing === true;
  return {
    environment: j.environment,
    vatLive,
    vatSubmit: vatLive || (sandbox && !production && j.vat?.submit_available !== false),
    itsaLive: false,
    itsaSubmit: sandbox && !production && j.itsa?.submit_available !== false,
    known: true,
  };
}

let cached: Promise<HmrcStatus> | null = null;

/** Asked once per page load; a relay that can't be reached means filing is off. */
export function fetchHmrcStatus(): Promise<HmrcStatus> {
  cached ??= fetch(`${RELAY_URL}/hmrc/status`)
    .then((r) => (r.ok ? (r.json() as Promise<RelayStatus>) : null))
    .catch(() => null)
    .then((j) => readStatus(j, isDemo(), sandboxFiling()));
  return cached;
}

export function useHmrcStatus(): HmrcStatus | null {
  const [status, setStatus] = useState<HmrcStatus | null>(null);
  useEffect(() => {
    let stale = false;
    fetchHmrcStatus().then((s) => !stale && setStatus(s));
    return () => {
      stale = true;
    };
  }, []);
  return status;
}
