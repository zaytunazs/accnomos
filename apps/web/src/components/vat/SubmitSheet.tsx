"use client";

import FilingOff from "@/components/filing/FilingOff";
import { csvFilename, downloadCsv } from "@/lib/csv";
import { vatBoxes } from "@/lib/sample-vat";

/** Signed out, under the sample return: the calculation sheet to download, and filing greyed out as it is in the app. */
export default function SubmitSheet() {
  return (
    <div className="flex flex-col gap-5">
      <button
        type="button"
        onClick={() =>
          downloadCsv(
            csvFilename("vat-return"),
            [["box", "what", "amount"], ...vatBoxes.map((b) => [b.box, b.what, b.amount])],
            { sample: true },
          )
        }
        className="h-11 self-start whitespace-nowrap rounded-xl border border-border bg-white px-6 text-[15px] font-bold hover:bg-ground"
      >
        Export calc sheet
      </button>
      <FilingOff kind="vat" bare />
    </div>
  );
}
