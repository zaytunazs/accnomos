import type { Metadata } from "next";
import AudiencePage, { type Audience } from "@/components/marketing/AudiencePage";

export const metadata: Metadata = {
  title: "Bookkeeping for private hire drivers · Accnomos",
  description: "Record weekly statements from Uber, Bolt, Addison Lee and other operators with fares and commission, log business miles, and keep your licence dates.",
};

const PAGE: Audience = {
  title: "Bookkeeping for private hire drivers",
  lead: "Drive with Uber, Bolt, Addison Lee or a local operator? Keep every statement, every mile and every licence date in one place, ready for your tax return.",
  example: {
    title: "One week, recorded properly",
    rows: [
      ["Fares", "£900.00"],
      ["Tips", "£25.00"],
      ["Commission", "-£225.00"],
      ["Airport and congestion charges", "-£12.00"],
      ["Paid to your bank", "£688.00"],
    ],
    note: "Made-up figures. Your sales for the week are £925, not the £688 that reached your bank. The commission and charges are costs.",
  },
  features: [
    {
      title: "Statements read for you",
      body: "Upload a statement as a PDF or photo, or let the ones that come by email arrive on their own. The AI fills in the figures, you check them and save.",
    },
    {
      title: "It has to add up",
      body: "Code checks that the money in equals what was taken off plus what you were paid. The same week can't go in twice.",
    },
    {
      title: "Miles and mileage allowance",
      body: "Log one total for each shift. The HMRC mileage allowance is worked out by code: 55p a mile for the first 10,000 business miles in 2026 to 2027, then 25p.",
    },
    {
      title: "All your platforms side by side",
      body: "See what each one brought in this tax year, what it kept as commission, and what reached your bank.",
    },
    {
      title: "Licence, MOT and insurance dates",
      body: "Keep your private hire driver and vehicle licences, MOT and insurance dates together, with the days left on each. You can add them to your calendar.",
    },
    {
      title: "Tax limits in view",
      body: "See how close your fares are to the £90,000 VAT registration limit and to the income level where Making Tax Digital for Income Tax starts.",
    },
  ],
  limits: [
    "Accnomos does not sign in to Uber, Bolt or Addison Lee. You upload the statement, or it arrives by email.",
    "Spreadsheet files are not read: type the figures in, or upload the PDF.",
    "Drivers registered for VAT can't use the statement form, because the VAT depends on your contract with each platform.",
    "Accnomos does not send your tax return to HMRC. It gives you the figures to file with.",
    "Uber, Bolt and Addison Lee are their owners' trade marks. Accnomos is not connected with them or approved by them.",
  ],
  questions: [
    {
      q: "Addison Lee emails my invoice every week. Do I have to do anything?",
      a: "Turn on email intake once and choose your mailbox. Each invoice is then copied into your own Accnomos folder and waits on your Driving page for you to check and save.",
    },
    {
      q: "Why not just record what lands in my bank?",
      a: "HMRC counts your fares before commission as your income. Recording only the payout makes your sales look too low, which matters for tax, for the VAT limit, and when you apply for a mortgage.",
    },
    {
      q: "Can I claim fuel as well as the mileage allowance?",
      a: "Not for the same vehicle. The allowance covers fuel, insurance, repairs and the cost of the car. If you rent your car by the week, claim the rent and fuel instead. The page tells you if it sees both.",
    },
  ],
};

export default function PrivateHireDriversPage() {
  return <AudiencePage page={PAGE} />;
}
