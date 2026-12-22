"use client";

/** Dates that run out: licences, MOTs, safety certificates (services/runtime/app/renewals.py). */
import type { AccountInfo } from "@azure/msal-browser";
import { booksCall, DELETE, post, put } from "./books-api";

export type RenewalArea = "driver" | "property";
export interface RtRenewalIn {
  area: RenewalArea;
  kind: string;
  label?: string | null;
  property_id?: string | null;
  due: string;
  note?: string | null;
}
export interface RtRenewal extends RtRenewalIn {
  id: string;
  label: string;
  days_left: number;
  state: "overdue" | "soon" | "ok";
}

export const renewals = {
  kinds: (a: AccountInfo) => booksCall<{ area: RenewalArea; kind: string; label: string }[]>(a, "/renewals/kinds"),
  list: (a: AccountInfo, area: RenewalArea) => booksCall<RtRenewal[]>(a, `/renewals?area=${area}`),
  add: (a: AccountInfo, r: RtRenewalIn) => booksCall<RtRenewal>(a, "/renewals", post(r)),
  update: (a: AccountInfo, id: string, r: RtRenewalIn) => booksCall<RtRenewal>(a, `/renewals/${id}`, put(r)),
  remove: (a: AccountInfo, id: string) => booksCall<void>(a, `/renewals/${id}`, DELETE),
};
