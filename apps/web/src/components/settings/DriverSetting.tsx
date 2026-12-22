"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useAccount } from "@/components/jobs/useAccount";
import { driver, setDriverOn, useDriverOn } from "@/lib/driver";

/**
 * Settings › Business › I drive private hire: adds the Driving page to the menu. Off by default. Saved in the books
 * (_System/Driver/settings.json), because it also keeps emailed earnings statements out of Review.
 */
export default function DriverSetting({ card, heading }: { card: string; heading: string }) {
  const account = useAccount();
  const on = useDriverOn();
  const [note, setNote] = useState<string | null>(null);
  useEffect(() => {
    if (!account) return;
    let stale = false;
    driver.settings(account).then(
      (s) => !stale && setDriverOn(s.driver_mode),
      () => undefined, // keep this device's choice
    );
    return () => {
      stale = true;
    };
  }, [account]);

  async function toggle() {
    const next = !on;
    setDriverOn(next);
    setNote(null);
    if (!account) return;
    try {
      await driver.saveSettings(account, next);
    } catch (e) {
      setNote(`Saved on this device only: ${(e as Error).message}`);
    }
  }

  return (
    <section aria-labelledby="settings-driver" className={card}>
      <h2 id="settings-driver" className={heading}>
        Private hire driving
      </h2>
      <p className="mt-1 text-sm text-muted">
        For drivers with Uber, Bolt, Addison Lee or another operator: weekly statements with fares and commission, business miles, and licence dates.
        Earnings statements that arrive by email wait on the Driving page instead of Review.
      </p>
      <label className="mt-3 flex min-h-11 items-center gap-3 text-[15px] font-bold text-ink">
        <input type="checkbox" checked={on} onChange={toggle} className="h-5 w-5 accent-teal" />
        I drive private hire
      </label>
      {note && <p className="mt-1 text-sm text-muted">{note}</p>}
      {on && (
        <Link href="/driving" className="mt-2 inline-block text-sm font-bold text-teal-dark">
          Open Driving
        </Link>
      )}
    </section>
  );
}
