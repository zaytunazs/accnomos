"use client";

import type { AccountInfo } from "@azure/msal-browser";
import { RUNTIME_URL } from "./ai-config";
import { runtimeHeaders } from "./runtime";

/** One runtime call for the signed-in account; a refusal is thrown with the runtime's own sentence. */
export async function booksCall<T>(account: AccountInfo, path: string, init: RequestInit = {}): Promise<T> {
  const json = typeof init.body === "string";
  const headers = { ...(await runtimeHeaders(account)), ...(json ? { "Content-Type": "application/json" } : {}) };
  const res = await fetch(`${RUNTIME_URL}${path}`, { ...init, headers });
  if (!res.ok) {
    const text = await res.text();
    let detail = "";
    try {
      const body = JSON.parse(text) as { detail?: unknown };
      detail = typeof body.detail === "string" ? body.detail : Array.isArray(body.detail) ? body.detail.map((d: { msg?: string }) => d.msg ?? "").join("; ") : "";
    } catch {
      /* not JSON */
    }
    throw new Error(detail ? `${detail} (status ${res.status})` : `Could not ${init.method ?? "GET"} ${path} (${res.status})`);
  }
  return (res.status === 204 ? undefined : await res.json()) as T;
}

export const put = (body: unknown): RequestInit => ({ method: "PUT", body: JSON.stringify(body) });
export const post = (body: unknown): RequestInit => ({ method: "POST", body: JSON.stringify(body) });
export const DELETE: RequestInit = { method: "DELETE" };
