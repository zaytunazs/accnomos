"use client";

import { useEffect, useState } from "react";

/** A menu switch kept on this device (Settings › I let property, › I drive private hire), mirroring what the books
 *  say, so the menu needs no call. */
export function deviceSwitch(key: string, event: string) {
  function on(): boolean {
    try {
      return window.localStorage.getItem(key) === "1";
    } catch {
      return false;
    }
  }
  function set(value: boolean): void {
    try {
      if (value) window.localStorage.setItem(key, "1");
      else window.localStorage.removeItem(key);
    } catch {
      /* storage unavailable — the choice lives for this page only */
    }
    window.dispatchEvent(new Event(event));
  }
  /** Kept current when it changes here or in another tab; `also` are more events to read again on. */
  function useOn(read: () => boolean = on, also?: string): boolean {
    const [value, setValue] = useState(false);
    useEffect(() => {
      const update = () => setValue(read());
      const events = [event, "storage", ...(also ? [also] : [])];
      queueMicrotask(update);
      for (const e of events) window.addEventListener(e, update);
      return () => {
        for (const e of events) window.removeEventListener(e, update);
      };
    }, [read, also]);
    return value;
  }
  return { on, set, useOn };
}
