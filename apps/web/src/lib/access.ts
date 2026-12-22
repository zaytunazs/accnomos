/**
 * Whether the signed-in person can use their books, from GET /account (`read_only`, `locked`, `locks_at`): after a missed
 * payment, or when a trial or plan ends, everything is read-only for 30 days and then locked until they pay
 * (services/runtime/app/billing/service.py). The runtime enforces it; this is what the pages say about it. A small
 * store, kept out of the weight of billing.ts because every page loads it: components/billing/AccessNotice.tsx fills
 * it, AppShell.tsx reads it.
 */
import type { RtAccount } from "./billing";

export interface Access {
  /** past_due, trial_ended or cancelled */
  status: string;
  locked: boolean;
  /** When read-only turns into locked. */
  locksAt: string | null;
  /** The runtime takes payments; without it only a code opens the account again. */
  pays: boolean;
}

export function accessOf(a: Pick<RtAccount, "status" | "read_only" | "locked" | "locks_at" | "payments_provider">): Access | null {
  if (!a.read_only && !a.locked) return null;
  return { status: a.status, locked: a.locked === true, locksAt: a.locks_at ?? null, pays: a.payments_provider !== "none" };
}

/** What stays open when locked: paying, taking a copy, the account, help and the legal pages, and other people's books. */
const OPEN = /^\/(settings|support|help|privacy|terms|pricing|connect|join|admin|accountant)(\/|$)/;
export const openWhenLocked = (path: string): boolean => OPEN.test(path);

/** Why the books are closed, as the start of a sentence. */
export function accessReason(status: string | null): string {
  if (status === "past_due") return "Your last payment did not go through";
  if (status === "cancelled") return "Your plan has ended";
  return "Your free trial has ended";
}

export const accessAction = (a: Pick<Access, "status" | "pays">): string => (!a.pays ? "Enter a code" : a.status === "past_due" ? "Pay now" : "Choose a plan");

const longDay = (iso: string): string => new Date(iso).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "Europe/London" });

/** "until 21 January 2027", or without a date when there is none. */
export const untilLock = (a: Pick<Access, "locksAt">): string => (a.locksAt ? `until ${longDay(a.locksAt)}` : "for 30 days");

// ---- the store ---------------------------------------------------------------------------------------------------

export interface AccessState {
  access: Access | null;
  /** The reminder is on screen. */
  reminding: boolean;
}

let state: AccessState = { access: null, reminding: false };
let reminded = false; // once each time the app is opened (loaded)
const listeners = new Set<() => void>();

function set(next: AccessState): void {
  state = next;
  listeners.forEach((l) => l());
}

export const accessState = (): AccessState => state;

export function onAccess(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

/** Every fresh copy of the account goes through here. `quiet`: do not remind now (they are back from paying). */
export function noteAccount(a: Parameters<typeof accessOf>[0], quiet = false): void {
  const access = accessOf(a);
  const remind = !!access && !access.locked && !reminded && !quiet;
  if (remind) reminded = true;
  set({ access, reminding: !!access && !access.locked && (remind || state.reminding) });
}

export const closeReminder = (): void => set({ ...state, reminding: false });
