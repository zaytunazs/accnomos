/**
 * Accountant partners (services/runtime/app/billing/partners.py): wire types and readers for the admin's accountants,
 * the accountant's own page and a client's invite, plus the invite code a visitor brought to /join, kept in this
 * browser until they are signed in and accept it. The keys are pinned in docs/billing/api_shapes.json
 * (tests/unit/api-shapes.test.ts). The readers never throw. Pure: type-only imports.
 */
import type { CodeKind } from "./admin";
import type { BillingInterval, BillingStatus, PlanCode } from "./billing";

/** How long an accountant's discount lasts from the client's first payment (partners.py DISCOUNT_MONTHS). */
export const DISCOUNT_MONTHS = 12;

type Obj = Record<string, unknown>;
const obj = (v: unknown): Obj => (v && typeof v === "object" && !Array.isArray(v) ? (v as Obj) : {});
const arr = (v: unknown): unknown[] => (Array.isArray(v) ? v : []);
const num = (v: unknown): number => (typeof v === "number" && Number.isFinite(v) ? v : 0);
const numOrNull = (v: unknown): number | null => (typeof v === "number" && Number.isFinite(v) ? v : null);
const str = (v: unknown): string => (typeof v === "string" ? v : "");
const strOrNull = (v: unknown): string | null => (typeof v === "string" && v ? v : null);

export interface PartnerStats {
  /** Linked now; of those, paying, in the free trial, and on free months. */
  linked: number;
  paying: number;
  trialing: number;
  free: number;
  owed_pence: number;
  paid_pence: number;
}

export interface PartnerCode {
  code: string;
  kind: CodeKind;
  /** Percent off the first DISCOUNT_MONTHS, or months free. */
  value: number;
  plan_codes: PlanCode[] | null;
  max_redemptions: number | null;
  redeemed_count: number;
  expires_at: string | null;
  active: boolean;
}

export interface PartnerClient {
  account_id: string;
  email: string;
  display_name: string | null;
  /** The plan and standing are null once the link has ended. */
  plan_code: PlanCode | null;
  status: BillingStatus | null;
  billing_interval: BillingInterval | null;
  free_until: string | null;
  since: string;
  ended_at: string | null;
}

export interface CommissionLine {
  id: string;
  at: string;
  client: string | null;
  kind: "payment" | "refund" | "adjustment";
  /** What the client paid, ex VAT. */
  net_pence: number;
  percent: number;
  amount_pence: number;
  plan_code: PlanCode | null;
  note: string | null;
  paid_out: boolean;
}

export interface Payout {
  id: string;
  paid_at: string;
  amount_pence: number;
  reference: string | null;
}

export interface PartnerDetail {
  codes: PartnerCode[];
  clients: PartnerClient[];
  commissions: CommissionLine[];
  payouts: Payout[];
}

/** GET /partner: `partner` is null when the sign-in is not an accountant an admin has added. */
export interface Partner extends PartnerStats, PartnerDetail {
  name: string;
  firm: string | null;
  email: string;
  commission_percent: number;
  code: string | null;
}
export interface PartnerAnswer {
  partner: Partner | null;
  signed_in_as: string;
}

/** An accountant as the admin sees them. */
export interface AdminAccountant extends PartnerStats {
  id: string;
  name: string;
  firm: string | null;
  email: string;
  commission_percent: number;
  code: string | null;
  active: boolean;
  /** Set the first time they sign in; after that only that sign-in opens their page. */
  auth_kind: string | null;
  auth_subject: string | null;
  notes: string | null;
  created_by: string | null;
  created_at: string | null;
}
export interface AdminAccountantDetail extends PartnerDetail {
  accountant: AdminAccountant;
}

/** GET /billing/accountant-code/{code}: public; only `valid: false` for anything that is not an accountant's code. */
export interface CodeOffer {
  valid: boolean;
  code: string;
  name: string;
  firm: string | null;
  kind: CodeKind;
  value: number;
  plan_codes: PlanCode[] | null;
}

const plansOf = (v: unknown): PlanCode[] | null => (Array.isArray(v) && v.length ? (v as PlanCode[]) : null);

const readStats = (o: Obj): PartnerStats => ({
  linked: num(o.linked),
  paying: num(o.paying),
  trialing: num(o.trialing),
  free: num(o.free),
  owed_pence: num(o.owed_pence),
  paid_pence: num(o.paid_pence),
});

export function readPartnerCode(raw: unknown): PartnerCode {
  const o = obj(raw);
  return {
    code: str(o.code),
    kind: (str(o.kind) || "percent") as CodeKind,
    value: num(o.value),
    plan_codes: plansOf(o.plan_codes),
    max_redemptions: numOrNull(o.max_redemptions),
    redeemed_count: num(o.redeemed_count),
    expires_at: strOrNull(o.expires_at),
    active: o.active !== false,
  };
}

export function readPayout(raw: unknown): Payout {
  const o = obj(raw);
  return { id: str(o.id), paid_at: str(o.paid_at), amount_pence: num(o.amount_pence), reference: strOrNull(o.reference) };
}

function readDetail(o: Obj): PartnerDetail {
  return {
    codes: arr(o.codes).map(readPartnerCode),
    clients: arr(o.clients).map((r) => {
      const c = obj(r);
      return {
        account_id: str(c.account_id),
        email: str(c.email),
        display_name: strOrNull(c.display_name),
        plan_code: strOrNull(c.plan_code) as PlanCode | null,
        status: strOrNull(c.status) as BillingStatus | null,
        billing_interval: strOrNull(c.billing_interval) as BillingInterval | null,
        free_until: strOrNull(c.free_until),
        since: str(c.since),
        ended_at: strOrNull(c.ended_at),
      };
    }),
    commissions: arr(o.commissions).map((r) => {
      const c = obj(r);
      return {
        id: str(c.id),
        at: str(c.at),
        client: strOrNull(c.client),
        kind: str(c.kind) as CommissionLine["kind"],
        net_pence: num(c.net_pence),
        percent: num(c.percent),
        amount_pence: num(c.amount_pence),
        plan_code: strOrNull(c.plan_code) as PlanCode | null,
        note: strOrNull(c.note),
        paid_out: c.paid_out === true,
      };
    }),
    payouts: arr(o.payouts).map(readPayout),
  };
}

export function readAccountant(raw: unknown): AdminAccountant {
  const o = obj(raw);
  return {
    ...readStats(o),
    id: str(o.id),
    name: str(o.name),
    firm: strOrNull(o.firm),
    email: str(o.email),
    commission_percent: num(o.commission_percent),
    code: strOrNull(o.code),
    active: o.active !== false,
    auth_kind: strOrNull(o.auth_kind),
    auth_subject: strOrNull(o.auth_subject),
    notes: strOrNull(o.notes),
    created_by: strOrNull(o.created_by),
    created_at: strOrNull(o.created_at),
  };
}

export const readAccountants = (raw: unknown): AdminAccountant[] => arr(raw).map(readAccountant);

export function readAccountantDetail(raw: unknown): AdminAccountantDetail {
  const o = obj(raw);
  return { accountant: readAccountant(o.accountant), ...readDetail(o) };
}

export function readPartner(raw: unknown): PartnerAnswer {
  const o = obj(raw);
  const p = o.partner && typeof o.partner === "object" ? obj(o.partner) : null;
  return {
    partner: p && {
      ...readStats(p),
      ...readDetail(p),
      name: str(p.name),
      firm: strOrNull(p.firm),
      email: str(p.email),
      commission_percent: num(p.commission_percent),
      code: strOrNull(p.code),
    },
    signed_in_as: str(o.signed_in_as),
  };
}

export function readOffer(raw: unknown): CodeOffer {
  const o = obj(raw);
  return {
    valid: o.valid === true,
    code: str(o.code),
    name: str(o.name),
    firm: strOrNull(o.firm),
    kind: (str(o.kind) || "percent") as CodeKind,
    value: num(o.value),
    plan_codes: plansOf(o.plan_codes),
  };
}

// ---- what the admin sends ------------------------------------------------------------------------------------------

export interface AccountantCreate {
  name: string;
  email: string;
  firm?: string | null;
  commission_percent: number;
  discount_percent: number;
  code?: string;
}
export interface AccountantPatch {
  name?: string;
  email?: string;
  firm?: string | null;
  commission_percent?: number;
  active?: boolean;
  notes?: string | null;
  reset_sign_in?: boolean;
}
export type PartnerCodeCreate =
  | { kind: "percent"; value: number; code?: string }
  | { kind: "free_months"; value: number; plan_code: PlanCode; max_redemptions: number; expires_at?: string | null; code?: string };

// ---- words and figures ---------------------------------------------------------------------------------------------

export const personLabel = (p: { name: string; firm: string | null }): string => (p.firm ? `${p.name}, ${p.firm}` : p.name);

/** A price with the accountant's percent off, rounded as the runtime does (the discount half up to the penny). */
export const discounted = (pence: number, percent: number): number => pence - Math.round((pence * percent) / 100);

/** £1.88, −£0.94: always with pence, for columns of money. */
export const pounds = (pence: number): string =>
  `${pence < 0 ? "−" : ""}£${(Math.abs(pence) / 100).toLocaleString("en-GB", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

/** The link an accountant gives a client. */
export const inviteLink = (origin: string, code: string): string => `${origin}/join?code=${encodeURIComponent(code)}`;

// ---- the invite a visitor arrived with -----------------------------------------------------------------------------

const INVITE = "accnomos.referral";
const CODE = /^[A-Z0-9_-]{3,40}$/;

export function cleanCode(raw: string | null | undefined): string | null {
  const code = (raw ?? "").trim().toUpperCase();
  return CODE.test(code) ? code : null;
}

export function saveInvite(code: string): void {
  try {
    window.localStorage.setItem(INVITE, code);
  } catch {
    /* they can still type the code under Settings, Plan & billing */
  }
}
export function savedInvite(): string | null {
  try {
    return cleanCode(window.localStorage.getItem(INVITE));
  } catch {
    return null;
  }
}
export function clearInvite(): void {
  try {
    window.localStorage.removeItem(INVITE);
  } catch {
    /* nothing kept */
  }
}
