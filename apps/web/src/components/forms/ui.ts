import { gbp } from "@/lib/runtime";

/** Shared looks and small helpers of the Property, Driving and My pension forms. */
export const input = "h-11 min-w-0 rounded-xl border border-border bg-white px-3 text-[15px]";
export const button = "h-11 rounded-xl bg-teal px-5 text-[15px] font-bold text-white disabled:opacity-60";
export const quiet = "h-11 rounded-xl border border-border bg-white px-4 text-[15px] font-bold disabled:opacity-60";
export const card = "rounded-2xl border border-border bg-white p-4 sm:p-5";
export const h2 = "text-[19px] font-extrabold text-ink";
export const label = "flex min-w-0 flex-col gap-1 text-sm font-bold text-ink";
export const row = "flex flex-wrap items-center justify-between gap-2 rounded-xl border border-border px-4 py-3 text-[15px]";
export const statusNote = "rounded-xl bg-ground px-4 py-3 text-[15px] text-ink";

export const pounds = (pence: number) => (pence < 0 ? `-${gbp(-pence / 100)}` : gbp(pence / 100));
export const londonToday = () => new Date().toLocaleDateString("en-CA", { timeZone: "Europe/London" });
/** "12.50" -> 1250; null when it is not a plain amount of pounds and pence. */
export const toPence = (text: string): number | null => (/^\d{1,9}(\.\d{1,2})?$/.test(text.trim()) ? Math.round(Number(text) * 100) : null);
/** 1250 -> "12.50", for a field; 0 -> "". */
export const toField = (pence: number): string => (pence ? (pence / 100).toFixed(2) : "");
/** The runtime's message without its "(status 409)". */
export const plain = (e: unknown): string => ((e as Error).message ?? String(e)).replace(/ \(status \d+\)$/, "").replace(/^Value error, /, "");
/** "2026-27" -> "2026 to 2027". */
export const yearLabel = (y: string) => y.replace("-", " to 20");
