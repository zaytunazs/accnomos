"use client";

import { useEffect, useState } from "react";
import { offerText } from "@/components/partners/InviteCard";
import { accountantOffer } from "@/lib/billing-api";
import { cleanCode, personLabel, saveInvite, type CodeOffer } from "@/lib/partners";

/** On /join?code=…: whose invite it is and what it gives. The code is kept in this browser and offered again, to accept
 *  or not, under Settings › Plan & billing once they have signed in. */
export default function JoinInvite() {
  const [offer, setOffer] = useState<CodeOffer | "bad" | "unknown" | null>(null);
  useEffect(() => {
    const raw = new URLSearchParams(window.location.search).get("code");
    if (!raw) return;
    const code = cleanCode(raw);
    let live = true;
    void (async () => {
      let found: CodeOffer | "bad" | "unknown" = "bad";
      try {
        const o = code ? await accountantOffer(code) : null;
        if (o) found = o;
      } catch {
        found = "unknown"; // our server could not be asked: keep the code, it is checked again after signing in
      }
      if (code && found !== "bad") saveInvite(code);
      if (live) setOffer(found);
    })();
    return () => {
      live = false;
    };
  }, []);
  if (!offer) return null;
  return (
    <p role="status" className="mt-6 rounded-2xl border-2 border-brass bg-brass/10 p-4 text-[15px] leading-relaxed" data-join-invite="">
      {offer === "bad" ? (
        "The code in this link no longer works. You can still start the free trial; ask your accountant for a new link."
      ) : offer === "unknown" ? (
        "We couldn't check your accountant's code just now. We'll keep it and check it after you sign in."
      ) : (
        <>
          <strong>{personLabel(offer)}</strong> invited you: <strong>{offerText(offer)}</strong>, after your free trial. Start the trial, then accept the
          offer under Settings, Plan &amp; billing.
        </>
      )}
    </p>
  );
}
