/**
 * Who takes payment for Accnomos plans (the runtime's PAYMENTS_PROVIDER, app/billing/payments.py): `none` by default,
 * or a list of `stripe` and `paypal`; with both, the customer picks one at checkout. With `none`: the plans, the free
 * trial and promo codes show and work, and nothing offers to take money or names a payment company. The runtime says
 * on GET /account which can be chosen (`payments_providers`) and which handles this account (`payments_provider`);
 * pages with no account to ask (the pricing and privacy pages) use the build's NEXT_PUBLIC_PAYMENTS_PROVIDER. A new
 * provider is one more name here and in the runtime. Not the invoice payment links (the user's own Stripe or
 * PayPal, components/settings/OnlinePayments.tsx), which are separate. Pure: no imports.
 */
export type PaymentsProvider = "none" | "stripe" | "paypal";
export const PAYMENTS_PROVIDERS: PaymentsProvider[] = ["none", "stripe", "paypal"];

export const readProvider = (v: unknown): PaymentsProvider =>
  typeof v === "string" && (PAYMENTS_PROVIDERS as string[]).includes(v) ? (v as PaymentsProvider) : "none";

export type PaidProvider = Exclude<PaymentsProvider, "none">;

/** "stripe,paypal" as the runtime reads it: in order, no repeats, anything unknown left out. */
export const readProviders = (v: unknown): PaidProvider[] =>
  typeof v === "string"
    ? [...new Set(v.split(",").map((p) => readProvider(p.trim().toLowerCase())))].filter((p): p is PaidProvider => p !== "none")
    : [];

/** The build's setting, for pages without an account. Unknown or unset: none. */
export const BUILD_PAYMENTS_PROVIDERS: PaidProvider[] = readProviders(process.env.NEXT_PUBLIC_PAYMENTS_PROVIDER);

/** What this customer can choose from (an older runtime names only the one). */
export const payChoices = (a: { payments_provider: PaymentsProvider; payments_providers?: PaidProvider[] }): PaidProvider[] =>
  a.payments_providers ?? readProviders(a.payments_provider);

/** How a customer thinks of each: Stripe is where they type a card. */
export const PAY_WITH: Record<PaidProvider, string> = { stripe: "by card", paypal: "with PayPal" };

export const takesPayments = (p: PaymentsProvider): boolean => p !== "none";

/** The provider's name, for the one line that says who holds the card (nothing when payments are off). */
export const PROVIDER_NAME: Record<PaymentsProvider, string | null> = { none: null, stripe: "Stripe", paypal: "PayPal" };

/** "Stripe", "PayPal" or "Stripe or PayPal"; null with none. */
export const providerNames = (list: PaidProvider[]): string | null => list.map((p) => PROVIDER_NAME[p]).join(" or ") || null;

/** Shown where a paid upgrade would be when payments are off. Neutral: no date, no promise. */
export const PAYMENTS_OFF_NOTE = "Paid plans can't be bought here at the moment. Your free trial and promo codes work as usual.";

/**
 * Invoice "Pay online" links (not plan billing): PayPal is the default provider, then PayPal.me (no API). Stripe is
 * kept in code but hidden (on hold, no live key): the runtime lists it only with STRIPE_VISIBLE=1 or when the user's
 * books already have a Stripe account linked (services/runtime/app/online_payments.py `stripe_visible`). This build
 * flag only decides whether static wording names Stripe; which providers are offered is the runtime's list.
 */
export const STRIPE_VISIBLE: boolean = process.env.NEXT_PUBLIC_STRIPE_VISIBLE === "1";

const LINK_ORDER: Record<string, number> = { paypal: 0, paypalme: 1, stripe: 2 };

/** The runtime's providers with PayPal first (the default), whatever order they came in. */
export const payLinkOrder = <T extends { provider: string }>(rows: T[]): T[] =>
  [...rows].sort((a, b) => (LINK_ORDER[a.provider] ?? 9) - (LINK_ORDER[b.provider] ?? 9));

/** "your own PayPal account" or, with Stripe shown, "your own PayPal or Stripe account". */
export const payLinkAccounts = (stripeShown: boolean): string => (stripeShown ? "PayPal or Stripe" : "PayPal");
