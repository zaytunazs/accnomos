import { PLANNED } from "@/lib/hmrc-status";

const COPY = {
  vat: {
    heading: "Submit to HMRC",
    button: "Submit VAT return to HMRC",
    why: "HMRC has to approve Accnomos before it can send VAT returns.",
    instead:
      "Your return is still worked out here from your approved entries: download the file under File it yourself and upload it to your bridging software.",
  },
  itsa: {
    heading: "Send updates to HMRC",
    button: "Send quarterly update to HMRC",
    why: "HMRC has paused approving new software for Making Tax Digital for Income Tax.",
    instead:
      "Your quarterly figures are still worked out here from your approved entries: download the file under File it yourself and upload it to HMRC-recognised software.",
  },
  property: {
    heading: "Send updates to HMRC",
    button: "Send property update to HMRC",
    why: "HMRC has paused approving new software for Making Tax Digital for Income Tax.",
    instead: "Your property figures are still worked out above: use Save file ready to submit with your own MTD software or agent.",
  },
} as const;

/** Filing to HMRC from Accnomos while it is switched off (lib/hmrc-status.ts): the button, greyed out, with why and
 *  what to use instead. `bare` leaves out the card, for a place that already is one. */
export default function FilingOff({ kind, bare = false }: { kind: keyof typeof COPY; bare?: boolean }) {
  const c = COPY[kind];
  const id = `filing-off-${kind}`;
  const Heading = bare ? "h3" : "h2";
  return (
    <section aria-labelledby={id} className={bare ? "" : "rounded-2xl border border-border bg-white p-5 sm:p-6"}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Heading id={id} className={`font-extrabold ${bare ? "text-[17px]" : "text-lg"}`}>
          {c.heading}
        </Heading>
        <span className="rounded-full border border-border bg-ground px-3 py-1 text-[13px] font-bold text-muted">Not available</span>
      </div>
      <p id={`${id}-why`} className="mt-2 text-[15px] leading-7">
        {PLANNED} {c.why} {c.instead}
      </p>
      <button
        type="button"
        disabled
        aria-describedby={`${id}-why`}
        className="mt-3 h-11 cursor-not-allowed whitespace-nowrap rounded-xl border border-border bg-ground px-5 text-[15px] font-bold text-muted"
      >
        {c.button}
      </button>
    </section>
  );
}
