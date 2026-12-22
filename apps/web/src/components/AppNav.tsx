"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import type { AccountInfo } from "@azure/msal-browser";
import { useAccount } from "@/components/jobs/useAccount";
import { currentFeatures, currentMeta, PROFILE_EVENT } from "@/lib/profiles";
import { runtime } from "@/lib/runtime";
import { usePersonalOn } from "@/lib/personal";
import { useDriverOn } from "@/lib/driver";
import { useSelfEmployed } from "@/lib/itsa";
import { useLandlordOn } from "@/lib/property";

type NavLink = { href: string; label: string; badge?: string; tab?: string };
const links: NavLink[] = [
  { href: "/", label: "Home", tab: "Home" },
  { href: "/review", label: "Review", tab: "Review" },
  { href: "/ask", label: "Ask", tab: "Ask" },
  { href: "/invoices", label: "Invoices" },
  { href: "/bank", label: "Bank" },
  { href: "/vat", label: "VAT return", tab: "VAT" },
  { href: "/month-end", label: "Month-end" },
  { href: "/self-employment", label: "Self-employment" }, // only with Settings › "I am self-employed"
  { href: "/jobs", label: "Jobs" },
  { href: "/payroll", label: "Payroll" },
  { href: "/reports", label: "Reports" },
  { href: "/spending", label: "Spending" },
  { href: "/prices", label: "Cheaper options" },
  { href: "/shopping", label: "Shopping list" },
  { href: "/contacts", label: "Contacts" },
  { href: "/vehicles", label: "Vehicles" },
  { href: "/cis", label: "CIS" },
  { href: "/files", label: "Files", tab: "Files" },
];

/** Personal books (profile kind "personal"): household pages first, and the tabs a household uses, no VAT tab. */
const householdLinks: NavLink[] = [
  { href: "/", label: "Home", tab: "Home" },
  { href: "/review", label: "Review", tab: "Review" },
  { href: "/personal", label: "Budget", tab: "Budget" },
  { href: "/goals", label: "Goals", tab: "Goals" },
  { href: "/ask", label: "Ask", tab: "Ask" },
  { href: "/bank", label: "Bank" },
  { href: "/spending", label: "Spending" },
  { href: "/prices", label: "Cheaper options" },
  { href: "/shopping", label: "Shopping list" },
  { href: "/self-employment", label: "Self-employment" }, // only with Settings › "I am self-employed"
  { href: "/files", label: "Files" },
];

/** Pages a profile's kind may lack (services/runtime/app/profile.py features): personal books have no VAT,
 *  invoices or payroll; VAT shows only for a VAT-registered business. */
const FEATURE_OF: Record<string, string> = { "/invoices": "invoices", "/vat": "vat", "/payroll": "payroll" };
/** HMRC's pages: never linked for books kept outside the UK. */
const HMRC_ONLY = new Set(["/self-employment", "/property", "/driving", "/cis", "/vat", "/payroll"]);

/** The current profile's features (null until known: nothing hidden) and whether its books are personal, kept current (profile switch, Settings). */
function useProfile(): { features: string[] | null; household: boolean; abroad: boolean } {
  const [state, setState] = useState<{ features: string[] | null; household: boolean; abroad: boolean }>({
    features: null,
    household: false,
    abroad: false,
  });
  useEffect(() => {
    const read = () => {
      const meta = currentMeta();
      const next = {
        features: currentFeatures(),
        household: meta?.exists === true && meta.kind === "personal",
        abroad: meta?.region?.uk === false, // books kept outside the UK: no HMRC pages
      };
      setState((s) => (JSON.stringify(s) === JSON.stringify(next) ? s : next));
    };
    queueMicrotask(read);
    window.addEventListener(PROFILE_EVENT, read);
    return () => window.removeEventListener(PROFILE_EVENT, read);
  }, []);
  return state;
}

const SAMPLE_WAITING = 1; // signed out, Review shows the one sample proposal

// One count per page shown, shared by the sidebar and the tab bar (both are mounted).
let waiting: { path: string; count: Promise<number | null> } | null = null;

function countWaiting(account: AccountInfo, path: string): Promise<number | null> {
  if (waiting?.path !== path) {
    const count = runtime.proposals(account).then(
      (all) => all.filter((p) => p.status === "proposed" || p.status === "needs_a_look").length,
      () => null, // no badge rather than a wrong one
    );
    waiting = { path, count };
  }
  return waiting.count;
}

/** The Review badge: proposals waiting for the user (refreshed on every page change), or the sample's one. */
export function useReviewBadge(pathname: string): string | undefined {
  const account = useAccount();
  const [count, setCount] = useState<number | null>(null);
  useEffect(() => {
    if (account === undefined) return;
    let stale = false;
    const count = account ? countWaiting(account, pathname) : Promise.resolve(SAMPLE_WAITING);
    count.then((n) => !stale && setCount(n));
    return () => {
      stale = true;
    };
  }, [account, pathname]);
  return count ? String(count) : undefined;
}

/** The Review badge, Personal (Settings switch), Self-employment ("I am self-employed"), Property (landlord mode), Driving,
 * the profile's features, and Home: signed out, `/` is the public landing page, so Home is the sample at `/try`. */
function withBadges(
  review: string | undefined,
  features: string[] | null,
  personal: boolean,
  selfEmployed: boolean,
  signedOut: boolean,
  landlord = false,
  household = false,
  abroad = false,
  driver = false,
): NavLink[] {
  const all = [
    ...(household ? householdLinks : links),
    ...(personal && !household ? [{ href: "/personal", label: "Personal" }] : []),
    ...(landlord ? [{ href: "/property", label: "Property" }] : []),
    ...(driver ? [{ href: "/driving", label: "Driving" }] : []),
  ];
  return all
    .filter((l) => selfEmployed || l.href !== "/self-employment")
    .filter((l) => !abroad || !HMRC_ONLY.has(l.href))
    .filter((l) => !features || !FEATURE_OF[l.href] || features.includes(FEATURE_OF[l.href]))
    .map((l) =>
      l.href === "/review" ? { ...l, badge: review } : l.href === "/" && signedOut ? { ...l, href: "/try" } : l,
    );
}

function isActive(pathname: string, href: string) {
  if (href === "/") return pathname === "/";
  return pathname === href || pathname.startsWith(`${href}/`);
}

/**
 * The Review count. The link is named by its content ("Review 1 item to review"), never an aria-label, so the
 * visible "Review 1" is always part of the name (WCAG 2.5.3, axe label-content-name-mismatch).
 */
function Badge({ count, className }: { count: string; className: string }) {
  return (
    <>
      {" "}
      <span className={`flex shrink-0 items-center justify-center rounded-full bg-amber font-bold text-white ${className}`}>{count}</span>
      <span className="sr-only"> item{count === "1" ? "" : "s"} to review</span>
    </>
  );
}

const sidebarGroups: { label: string; hrefs: string[] }[] = [
  { label: "Books", hrefs: ["/", "/try", "/review", "/ask", "/files"] },
  { label: "Money", hrefs: ["/invoices", "/bank", "/vat", "/self-employment", "/month-end", "/payroll", "/reports"] },
  { label: "Buying", hrefs: ["/spending", "/prices", "/shopping"] },
  { label: "Work", hrefs: ["/jobs", "/contacts", "/vehicles", "/cis"] },
];

function SidebarNav({ pathname, links }: { pathname: string; links: NavLink[] }) {
  const settingsActive = isActive(pathname, "/settings");
  const byHref = new Map(links.map((link) => [link.href, link]));
  const extra = ["/personal", "/property", "/driving"].filter((href) => byHref.has(href));
  const groups = sidebarGroups.map((g) => (g.label === "Money" && extra.length ? { ...g, hrefs: [...g.hrefs, ...extra] } : g));

  return (
    <nav aria-label="Main" className="hidden flex-col min-[900px]:flex">
      {groups.map((group, i) => (
        <section key={group.label} aria-labelledby={`nav-group-${group.label.toLowerCase()}`}>
          <p
            id={`nav-group-${group.label.toLowerCase()}`}
            className={`px-4 pb-1 text-[11px] font-bold uppercase tracking-[0.08em] text-muted ${i === 0 ? "pt-0" : "pt-4"}`}
          >
            {group.label}
          </p>
          <ul className="flex flex-col gap-1">
            {group.hrefs.map((href) => {
              const link = byHref.get(href);
              if (!link) return null;
              const active = isActive(pathname, link.href);
              return (
                <li key={link.href}>
                  <Link
                    href={link.href}
                    aria-current={active ? "page" : undefined}
                    className={`flex h-11 items-center justify-between gap-2 whitespace-nowrap rounded-xl px-4 text-[15px] font-semibold ${
                      active
                        ? "bg-teal-tint text-teal-dark"
                        : "text-ink hover:bg-ground"
                    }`}
                  >
                    <span className="min-w-0 truncate">{link.label}</span>
                    {link.badge ? (
                      <Badge count={link.badge} className="h-6 min-w-6 px-2 text-[13px]" />
                    ) : null}
                  </Link>
                </li>
              );
            })}
          </ul>
        </section>
      ))}
      <div className="mt-4 border-t border-border pt-3">
        <Link
          href="/settings"
          aria-current={settingsActive ? "page" : undefined}
          className={`flex h-11 items-center whitespace-nowrap rounded-xl px-4 text-[15px] font-semibold ${
            settingsActive ? "bg-teal-tint text-teal-dark" : "text-ink hover:bg-ground"
          }`}
        >
          <span>Settings</span>
        </Link>
      </div>
    </nav>
  );
}

function TabBar({ pathname, links }: { pathname: string; links: NavLink[] }) {
  return (
    <nav
      aria-label="Sections"
      className="fixed inset-x-0 bottom-0 z-40 border-t border-border bg-white pb-[env(safe-area-inset-bottom)] min-[900px]:hidden"
    >
      <div className={links.filter((l) => l.tab).length === 5 ? "grid grid-cols-5" : "grid grid-cols-4"}>
        {links.filter((l) => l.tab).map((link) => {
          const active = isActive(pathname, link.href);
          return (
            <Link
              key={link.href}
              href={link.href}
              aria-current={active ? "page" : undefined}
              className={`flex min-w-0 flex-col items-center gap-0.5 px-1 py-2 text-[11px] font-bold whitespace-nowrap ${
                active ? "text-teal-dark" : "text-muted"
              }`}
            >
              <span
                aria-hidden="true"
                className={`flex h-1.5 w-8 rounded-full ${active ? "bg-teal" : "bg-transparent"}`}
              />
              <span className="flex min-w-0 items-center gap-1">
                <span className="truncate">{link.tab}</span>
                {link.badge ? <Badge count={link.badge} className="h-4 min-w-4 px-1 text-[10px]" /> : null}
              </span>
            </Link>
          );
        })}
      </div>
    </nav>
  );
}

export default function AppNav({ variant = "sidebar" }: { variant?: "sidebar" | "tabs" }) {
  const pathname = usePathname();
  const signedOut = useAccount() === null;
  const profile = useProfile();
  const navLinks = withBadges(
    useReviewBadge(pathname),
    profile.features,
    usePersonalOn(),
    useSelfEmployed(),
    signedOut,
    useLandlordOn(),
    profile.household && !signedOut,
    profile.abroad && !signedOut,
    useDriverOn(),
  );

  if (variant === "tabs") return <TabBar pathname={pathname} links={navLinks} />;
  return <SidebarNav pathname={pathname} links={navLinks} />;
}
