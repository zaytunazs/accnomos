"use client";

/** The user's own pensions: the runtime's /pensions/* (services/runtime/app/pensions.py). Records only. */
import type { AccountInfo } from "@azure/msal-browser";
import { booksCall, DELETE, post, put } from "./books-api";

export type PotKind = "personal" | "sipp" | "workplace" | "defined_benefit" | "other";
export type PotRelief = "relief_at_source" | "net_pay" | "none";
export interface RtPotIn {
  name: string;
  kind: PotKind;
  relief: PotRelief;
  bank_text: string | null;
  closed: boolean;
}
export interface RtPot extends RtPotIn {
  id: string;
  values: { date: string; pence: number }[];
  value_pence: number | null;
  value_date: string | null;
  paid_pence: number;
  relief_added_pence: number;
  employer_pence: number;
}
export interface RtContributionIn {
  pot_id: string;
  date: string;
  pence: number;
  by: "me" | "employer";
  bank_line_id?: string | null;
}
export interface RtPensionSettings {
  flexibly_accessed: boolean;
  carry_forward: Record<string, number>;
  earnings: Record<string, number>;
}
export interface RtPensionYear {
  tax_year: string;
  pots: RtPot[];
  contributions: (RtContributionIn & { id: string; pot_name: string; relief_added_pence: number })[];
  suggestions: { bank_line_id: string; pot_id: string; pot_name: string; date: string; pence: number; description: string }[];
  settings: RtPensionSettings;
  total_value_pence: number;
  paid_pence: number;
  relief_added_pence: number;
  employer_pence: number;
  counted_pence: number;
  allowance_pence: number;
  left_pence: number;
  self_assessment_gross_pence: number;
  warnings: string[];
}

export const pension = {
  year: (a: AccountInfo, taxYear: string) => booksCall<RtPensionYear>(a, `/pensions?tax_year=${taxYear}`),
  saveSettings: (a: AccountInfo, s: RtPensionSettings) => booksCall<RtPensionSettings>(a, "/pensions/settings", put(s)),
  addPot: (a: AccountInfo, p: RtPotIn) => booksCall<{ id: string }>(a, "/pensions/pots", post(p)),
  updatePot: (a: AccountInfo, id: string, p: RtPotIn) => booksCall<{ id: string }>(a, `/pensions/pots/${id}`, put(p)),
  removePot: (a: AccountInfo, id: string) => booksCall<void>(a, `/pensions/pots/${id}`, DELETE),
  setValue: (a: AccountInfo, id: string, date: string, pence: number) => booksCall<void>(a, `/pensions/pots/${id}/value`, post({ date, pence })),
  addContribution: (a: AccountInfo, c: RtContributionIn) => booksCall<{ id: string }>(a, "/pensions/contributions", post(c)),
  removeContribution: (a: AccountInfo, id: string) => booksCall<void>(a, `/pensions/contributions/${id}`, DELETE),
};
