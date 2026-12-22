import type { Metadata } from "next";
import AudiencePage, { type Audience } from "@/components/marketing/AudiencePage";

export const metadata: Metadata = {
  title: "Bookkeeping for landlords · Accnomos",
  description: "Rent due and received for each tenant, costs for each property, certificate dates, joint owners' shares, and your UK property income figures for HMRC.",
};

const PAGE: Audience = {
  title: "Bookkeeping for landlords",
  lead: "Whether you let one flat or several houses, see who has paid, what each property costs you, and the figures HMRC asks for.",
  example: {
    title: "One flat over a tax year",
    rows: [
      ["Rent received", "£11,400.00"],
      ["Repairs, insurance and agent's fees", "-£1,650.00"],
      ["Property profit", "£9,750.00"],
      ["Mortgage interest paid", "£3,000.00"],
      ["Tax reduction for that interest, at 20%", "£600.00"],
    ],
    note: "Made-up figures. Mortgage interest on a home you let is not a cost: it takes 20% of the interest off your tax bill instead, within limits.",
  },
  features: [
    {
      title: "Rent due and rent received",
      body: "Add each tenant with the rent and how often it is paid. One tap records the rent, and you see at once who is behind and by how much.",
    },
    {
      title: "Certificates and dates",
      body: "Keep gas safety, electrical, EPC, insurance and licence dates for each property, with the days left on each. You can add them to your calendar.",
    },
    {
      title: "Deposits",
      body: "Note the deposit, when you took it and the scheme that protects it. You are reminded while a deposit is not marked as protected.",
    },
    {
      title: "Costs in HMRC's categories",
      body: "Repairs, insurance, agent's fees, travel and the rest go into the property boxes of your Self Assessment return, for each property.",
    },
    {
      title: "Joint owners",
      body: "Set each owner's share and see your part of the income and costs. Married couples and civil partners are split 50:50 unless a Form 17 is in force.",
    },
    {
      title: "Quarterly figures",
      body: "If Making Tax Digital for Income Tax applies to you, save each quarter's property figures as a file to use with your tax software or agent.",
    },
  ],
  limits: [
    "Accnomos does not send updates or tax returns to HMRC. It gives you the figures to file with.",
    "You type in the certificate and deposit details. Accnomos does not check them with a scheme or a register.",
    "It does not collect rent, chase tenants or write tenancy agreements.",
    "Capital allowances, property losses brought forward and property abroad are not worked out.",
  ],
  questions: [
    {
      q: "What if two tenants share a house?",
      a: "Add each of them to the same property with their own rent. If a payment could be from either, the page asks you which.",
    },
    {
      q: "Can I use it with my other work?",
      a: "Yes. A sole trader can switch on the landlord pages and keep both in the same books. HMRC looks at both together when it decides if Making Tax Digital for Income Tax applies to you.",
    },
    {
      q: "Where are my records kept?",
      a: "In your own cloud storage, as files you can open yourself. You can export everything and leave at any time.",
    },
  ],
};

export default function LandlordsPage() {
  return <AudiencePage page={PAGE} />;
}
