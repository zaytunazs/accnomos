/**
 * What the public pages say is available. PayPal, bank feeds and eBay work for customers only once the server holds
 * the providers' live credentials (until then the demo alone has them, on the providers' test services:
 * services/runtime/app/sandbox_services.py). Set at build time from repository variables, so the site never sells a
 * connection a customer can't make; docs/PRODUCTION.md says when to turn each one on. Off unless "1".
 */
export const LIVE_PAYPAL = process.env.NEXT_PUBLIC_LIVE_PAYPAL === "1";
export const LIVE_BANK_FEEDS = process.env.NEXT_PUBLIC_LIVE_BANK_FEEDS === "1";
export const LIVE_EBAY = process.env.NEXT_PUBLIC_LIVE_EBAY === "1";
