"use client";

/** Private hire drivers: the runtime's /driver/* (services/runtime/app/driver.py). Pence in, pence out. */
import type { AccountInfo } from "@azure/msal-browser";
import { booksCall, post, put } from "./books-api";
import { deviceSwitch } from "./device-switch";

/** The Driving page is in the menu while this is on; mirrors _System/Driver/settings.json on this device. */
const driverSwitch = deviceSwitch("accnomos.driver.show", "accnomos:driver-changed");
export const driverOn = driverSwitch.on;
export const setDriverOn = driverSwitch.set;
export const useDriverOn = (): boolean => driverSwitch.useOn();

export type DriverPlatform = "uber" | "bolt" | "addison_lee" | "freenow" | "other";
export const PLATFORMS: Record<DriverPlatform, string> = {
  uber: "Uber",
  bolt: "Bolt",
  addison_lee: "Addison Lee",
  freenow: "FREENOW",
  other: "Another operator",
};

export const MONEY_IN = [
  ["fares", "Fares, before commission"],
  ["tips", "Tips"],
  ["bonuses", "Bonuses, holiday pay and other extras"],
] as const;
export const TAKEN_OFF = [
  ["commission", "Commission or service fee"],
  ["tolls", "Tolls, airport and congestion charges"],
  ["vehicle_rent", "Vehicle rent"],
  ["other_costs", "Other charges"],
  ["pension", "Your pension contributions"],
] as const;
export const PAID = [
  ["cash", "Cash fares you kept"],
  ["paid", "Paid to your bank"],
] as const;
export type AmountKey = (typeof MONEY_IN)[number][0] | (typeof TAKEN_OFF)[number][0] | (typeof PAID)[number][0];

export interface RtDriverFile {
  name: string;
  platform: DriverPlatform;
  size: number;
}
export interface RtDriverDraft {
  file: string;
  platform: DriverPlatform;
  platform_name: string | null;
  period_start: string | null;
  period_end: string | null;
  paid_on: string | null;
  reference: string | null;
  amounts: Record<AmountKey, number>;
  difference_pence: number;
  problems: string[];
  confidence: number;
}
export type RtStatementIn = Record<AmountKey, number> & {
  platform: DriverPlatform;
  platform_name: string | null;
  period_start: string;
  period_end: string;
  paid_on: string | null;
  reference: string | null;
  file: string | null;
};
export interface RtStatement {
  id: string;
  platform: DriverPlatform;
  name: string;
  period_start: string;
  period_end: string;
  date: string;
  reference: string | null;
  gross_pence: number;
  commission_pence: number;
  other_costs_pence: number;
  pension_pence: number;
  cash_pence: number;
  paid_pence: number;
  filed_path: string | null;
  undone: boolean;
}
export interface RtThreshold {
  limit_pence: number;
  so_far_pence: number;
  over: boolean;
  note: string;
}
export interface RtDriverSummary {
  tax_year: string;
  gross_pence: number;
  commission_pence: number;
  other_costs_pence: number;
  mileage_allowance_pence: number;
  mileage_claimed_pence: number;
  business_miles: number;
  after_costs_pence: number;
  gross_per_mile_pence: number | null;
  platforms: {
    platform: DriverPlatform;
    name: string;
    statements: number;
    gross_pence: number;
    commission_pence: number;
    commission_percent: number | null;
    paid_pence: number;
    cash_pence: number;
  }[];
  vat: RtThreshold;
  mtd: RtThreshold | null;
  warnings: string[];
}

export const driver = {
  settings: (a: AccountInfo) => booksCall<{ driver_mode: boolean }>(a, "/driver/settings"),
  saveSettings: (a: AccountInfo, on: boolean) => booksCall<{ driver_mode: boolean }>(a, "/driver/settings", put({ driver_mode: on })),
  inbox: (a: AccountInfo) => booksCall<RtDriverFile[]>(a, "/driver/inbox"),
  release: (a: AccountInfo, name: string) => booksCall<void>(a, "/driver/inbox/release", post({ name })),
  read: (a: AccountInfo, name: string) => booksCall<RtDriverDraft>(a, "/driver/read", post({ name })),
  statements: (a: AccountInfo, taxYear: string) => booksCall<RtStatement[]>(a, `/driver/statements?tax_year=${taxYear}`),
  record: (a: AccountInfo, s: RtStatementIn) => booksCall<RtStatement>(a, "/driver/statements", post(s)),
  undo: (a: AccountInfo, id: string) => booksCall<RtStatement>(a, `/driver/statements/${id}/undo`, { method: "POST" }),
  summary: (a: AccountInfo, taxYear: string) => booksCall<RtDriverSummary>(a, `/driver/summary?tax_year=${taxYear}`),
};
