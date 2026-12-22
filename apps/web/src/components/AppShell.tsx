"use client";

import { useEffect, useState, type ReactNode } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import dynamic from "next/dynamic";
import AiSidebarLabel from "./AiSidebarLabel";
import ClientBanner from "./accountant/ClientBanner";
import AppFooter from "./AppFooter";
import AppNav from "./AppNav";
import BankFeedOnOpen from "./bank/BankFeedOnOpen";
import LazyDialogs from "./billing/LazyDialogs";
import { useAccess } from "./billing/useAccess";
import DemoBanner from "./DemoBanner";
import MonthlyBackup from "./files/MonthlyBackup";
import DemoBar, { DemoMenu, NotInDemo } from "./demo/DemoBar";
import { AccountMenu, useLinkedProfiles } from "./ProfileMenu";
import TopBar, { LogoMark } from "./TopBar";
import Assistant from "./assistant/Assistant";
import { ServiceStrip, VersionStrip } from "./StatusStrips";
import { getClientContext, onClientContextChange } from "@/lib/accountant";
import { openWhenLocked } from "@/lib/access";
import { demoSession } from "@/lib/demo";
import { useSignedIn } from "@/lib/signed-in";

// The notices about a missed payment (and the API client they need) load after the page.
const AccessNotice = dynamic(() => import("./billing/AccessNotice"), { ssr: false });
const LockedPanel = dynamic(() => import("./billing/LockedPanel"), { ssr: false });

/** A client's books are open in this tab (an accountant's visit). */
function useClientOpen(): boolean {
  const [client, setClient] = useState(false);
  useEffect(() => {
    queueMicrotask(() => setClient(getClientContext() !== null));
    return onClientContextChange(() => setClient(getClientContext() !== null));
  }, []);
  return client;
}

/** /accountant, while no client's books are open in this tab: the accountant portal's own shell. */
const isAccountantPath = (path: string) => path === "/accountant" || path.startsWith("/accountant/");

/**
 * The accountant portal's minimal bar: the logo, "Accountant portal", and the accountant's name, email and sign out.
 * No business menu: an accountant here is looking at their clients, not at books of their own.
 */
function AccountantBar() {
  const linked = useLinkedProfiles();
  return (
    <header data-accountant-bar="" className="sticky top-0 z-40 border-b border-border bg-white print:hidden">
      <div className="flex min-h-14 items-center gap-2 px-2 sm:px-4">
        <Link href="/accountant" className="flex h-11 min-w-0 items-center gap-2 rounded-xl px-1.5 hover:bg-ground">
          <LogoMark />
          <span className="truncate text-lg font-extrabold tracking-tight">
            Accnomos <span className="font-semibold text-muted">· Accountant portal</span>
          </span>
        </Link>
        <div className="ml-auto flex shrink-0 items-center">
          {linked ? (
            <AccountMenu linked={linked} minimal />
          ) : linked === null ? (
            <Link
              href="/connect?next=%2Faccountant"
              className="flex min-h-11 items-center whitespace-nowrap rounded-xl bg-teal px-3 text-sm font-bold text-white hover:bg-teal-dark"
            >
              Sign in with Microsoft
            </Link>
          ) : null}
        </div>
      </div>
    </header>
  );
}

/**
 * The app's frame. Signed in: the menu bar (TopBar) on every page, the page, the footer (AppFooter) and, on phones,
 * the five-tab bar; there is no sidebar, so the links are never listed twice. Signed out (the sample books on the
 * app routes): the sidebar with the sample's sections, the phone header and the same footer. The accountant portal
 * (/accountant with no client open) has its own minimal bar. `routes`: the pages in this build
 * (lib/routes.server.ts, read by the root layout), for the menu bar.
 */
export default function AppShell({ children, routes }: { children: ReactNode; routes: string[] }) {
  const path = usePathname() ?? "/";
  const signedIn = useSignedIn(path);
  const client = useClientOpen();
  const accountant = isAccountantPath(path) && !client;
  // Before the client check, the probe in layout.tsx has already marked <html data-signed-in>: globals.css hides
  // the signed-out chrome ([data-signed-out-chrome]) for a signed-in device, so nothing flashes.
  const signedOutChrome = signedIn !== true && !accountant;
  // Signed in, 1280 px and wider: TopBar's dark-teal sidebar is fixed at the left; the whole frame moves over by its width.
  const sidebar = signedIn === true && !accountant;

  // The person's own books: after a missed payment they are read-only, then locked (lib/access.ts). A demo, the admin
  // pages and a client's books have nothing to do with their own plan.
  const { access } = useAccess();
  const own = signedIn === true && !accountant && !client && !path.startsWith("/admin") && !demoSession();
  const locked = own && access?.locked === true;

  // The footer sits after <main>, not in it, so it is the page's contentinfo landmark.
  const main = (
    // Under 900 px the tab bar (AppNav) and the assistant's floating button (Assistant.tsx) sit over the page: the
    // bottom padding clears both (the button's top is 9 rem up, plus the safe area), so the last row of actions
    // and the footer can always be scrolled clear of them; globals.css gives focus the same clearance.
    <div className="flex min-w-0 flex-1 flex-col px-4 pb-[calc(9.5rem+env(safe-area-inset-bottom))] pt-6 sm:px-8 min-[900px]:py-8 min-[900px]:pb-8">
      <main className="min-w-0 flex-1">
        <div className="mx-auto w-full max-w-3xl xl:max-w-6xl">{locked && !openWhenLocked(path) ? <LockedPanel access={access} /> : children}</div>
      </main>
      {/* "Talk to Accnomos": voice or chat from any signed-in or demo page (components/assistant). Fixed on screen, but
          before the footer in the tab order, so a keyboard user meets it before the page ends. */}
      {signedIn === true && !accountant && !locked && <Assistant />}
      <AppFooter />
    </div>
  );

  return (
    <div className={`group/shell flex min-h-full flex-1 flex-col ${sidebar ? "min-[1280px]:pl-[232px] print:pl-0" : ""}`}>
      <DemoBar />
      <DemoBanner />
      {signedIn === true && <LazyDialogs />}
      {own && <AccessNotice />}
      <ClientBanner />
      <MonthlyBackup />
      <BankFeedOnOpen />
      {/* Reader trouble and new-version notices: one shared strip each, pages keep what they can below. */}
      <ServiceStrip />
      {/* A scan started on Review keeps going on every other page (a background job on the server); the top bar's
          scan badge shows its progress. */}
      <VersionStrip />
      {accountant ? <AccountantBar /> : signedIn ? <TopBar routes={routes} /> : null}
      {signedOutChrome && (
        // Signed out, on phones: the logo plus Settings (the sidebar is hidden under 900 px).
        <header
          data-signed-out-chrome=""
          className="sticky top-0 z-40 flex items-center justify-between gap-3 border-b border-border bg-white px-4 py-2.5 min-[900px]:hidden"
        >
          <Link href="/" aria-label="Accnomos home" className="flex min-h-11 min-w-0 items-center gap-2.5 rounded-lg">
            <LogoMark />
            <span className="truncate text-lg font-extrabold tracking-tight">Accnomos</span>
          </Link>
          <Link
            href="/settings"
            className="shrink-0 whitespace-nowrap rounded-xl px-3 py-2 text-sm font-bold text-teal-dark hover:bg-ground"
          >
            Settings
          </Link>
        </header>
      )}
      {/* One wrapper whatever the sign-in state: swapping it would remount the page (and lose, say, the HMRC code
          the VAT page has just read from the address) when the sign-in check answers after the first render. */}
      <div className="flex flex-1 flex-col min-[900px]:flex-row">
        {signedOutChrome && (
          <aside
            data-signed-out-chrome=""
            className="hidden w-full shrink-0 flex-col gap-6 border-b border-border bg-white p-5 min-[900px]:flex min-[900px]:w-[232px] min-[900px]:border-b-0 min-[900px]:border-r"
          >
            <Link href="/" aria-label="Accnomos home" className="flex min-h-11 items-center gap-2.5 rounded-lg">
              <LogoMark />
              <span className="text-lg font-extrabold tracking-tight">Accnomos</span>
            </Link>
            <AppNav variant="sidebar" />
            <div className="mt-auto flex flex-col gap-3">
              <DemoMenu />
              <NotInDemo>
                <p className="rounded-2xl bg-ground p-4 text-sm leading-6 text-muted">
                  Your books live in OneDrive — Apps / Accnomos
                </p>
              </NotInDemo>
              <AiSidebarLabel />
            </div>
          </aside>
        )}
        {main}
      </div>
      {/* Phone tab bar (Home, Review, Ask, VAT, Files; personal books: Home, Review, Budget, Goals, Ask) lives in AppNav; not in the accountant portal. */}
      {!accountant && <AppNav variant="tabs" />}
    </div>
  );
}
