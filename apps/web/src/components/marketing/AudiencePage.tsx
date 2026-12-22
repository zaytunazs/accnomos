import Link from "next/link";
import { DEMO_GUIDE } from "@/lib/public-site";

export interface Audience {
  title: string;
  lead: string;
  /** A made-up example, its figures adding up. */
  example: { title: string; rows: [string, string][]; note: string };
  features: { title: string; body: string }[];
  /** What it does not do, in plain words. */
  limits: string[];
  questions: { q: string; a: string }[];
}

/** One public page for one kind of customer (/private-hire-drivers, /landlords), in the marketing shell's column. */
export default function AudiencePage({ page }: { page: Audience }) {
  return (
    <div className="flex flex-col gap-10 py-4">
      <header>
        <h1 className="text-4xl font-extrabold tracking-tight">{page.title}</h1>
        <p className="mt-3 text-lg leading-relaxed text-muted">{page.lead}</p>
        <div className="mt-5 flex flex-wrap gap-3">
          <Link href="/connect" className="rounded-xl bg-teal px-5 py-3 text-[15px] font-bold text-white hover:bg-teal-dark">
            Start your free trial
          </Link>
          <Link href={DEMO_GUIDE} className="rounded-xl border border-border bg-white px-5 py-3 text-[15px] font-bold hover:border-teal">
            Try the demo
          </Link>
        </div>
        <p className="mt-2 text-sm text-muted">3 months free, no card needed.</p>
      </header>

      <section aria-labelledby="example-title" className="rounded-2xl border border-border bg-white p-5">
        <h2 id="example-title" className="text-xl font-extrabold">
          {page.example.title}
        </h2>
        <dl className="mt-3 text-[15px] tabular-nums">
          {page.example.rows.map(([name, value], i) => (
            <div key={name} className={`flex justify-between gap-4 border-b border-border py-2 last:border-0 ${i === page.example.rows.length - 1 ? "font-extrabold" : ""}`}>
              <dt>{name}</dt>
              <dd className="shrink-0">{value}</dd>
            </div>
          ))}
        </dl>
        <p className="mt-2 text-sm text-muted">{page.example.note}</p>
      </section>

      <section aria-labelledby="does-title">
        <h2 id="does-title" className="text-2xl font-extrabold">
          What it does for you
        </h2>
        <ul className="mt-4 grid gap-4 sm:grid-cols-2">
          {page.features.map((f) => (
            <li key={f.title} className="rounded-2xl border border-border bg-white p-5">
              <h3 className="text-lg font-extrabold">{f.title}</h3>
              <p className="mt-1 text-[15px] leading-relaxed text-muted">{f.body}</p>
            </li>
          ))}
        </ul>
      </section>

      <section aria-labelledby="limits-title">
        <h2 id="limits-title" className="text-2xl font-extrabold">
          Good to know first
        </h2>
        <ul className="mt-3 list-disc space-y-2 pl-5 text-[15px] leading-relaxed">
          {page.limits.map((l) => (
            <li key={l}>{l}</li>
          ))}
        </ul>
      </section>

      <section aria-labelledby="questions-title">
        <h2 id="questions-title" className="text-2xl font-extrabold">
          Questions
        </h2>
        <dl className="mt-3 space-y-4">
          {page.questions.map(({ q, a }) => (
            <div key={q}>
              <dt className="font-extrabold">{q}</dt>
              <dd className="mt-1 text-[15px] leading-relaxed text-muted">{a}</dd>
            </div>
          ))}
        </dl>
        <p className="mt-5 text-[15px]">
          <Link href="/pricing" className="font-bold text-teal-dark underline underline-offset-2">
            See the plans and prices
          </Link>
        </p>
      </section>
    </div>
  );
}
