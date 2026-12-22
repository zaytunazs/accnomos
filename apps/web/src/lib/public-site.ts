/**
 * The public website: which routes get the marketing shell (top menu, footer, the "Ask about Accnomos" chat) while
 * this device is not signed in, and the small shared pieces of it. Signed in, the same routes use the app shell.
 */

/**
 * Routes shown in the marketing shell to signed-out visitors. `/` is the landing page (signed in: Home); `/demo`
 * is the demo guide (inside a demo sandbox, which counts as signed in, it keeps the app shell and the demo bar);
 * `/ai-models` says which AI model does which job.
 */
export const PUBLIC_PATHS = new Set(["/", "/how-it-works", "/private-hire-drivers", "/landlords", "/ai-models", "/pricing", "/privacy", "/terms", "/demo", "/join"]);

/** The help centre (/help and every /help/<article>) is public too. */
export const isPublicPath = (path: string) => PUBLIC_PATHS.has(path) || path === "/help" || path.startsWith("/help/");

/** Where the chat and the footer send anything the site cannot answer (runtime: PUBLIC_CONTACT_EMAIL). */
export const CONTACT_EMAIL = process.env.NEXT_PUBLIC_CONTACT_EMAIL || "admin@zaytunauk.co.uk";

/** "Try the demo": the demo guide (src/app/demo); DemoLink.tsx starts the sandbox on the way there. */
export const DEMO_GUIDE = "/demo";

/** Fired by the menu's "Ask about Accnomos" button; the chat widget opens on it. */
export const OPEN_CHAT_EVENT = "accnomos:open-chat";

export function openChat(question?: string): void {
  window.dispatchEvent(new CustomEvent(OPEN_CHAT_EVENT, { detail: { question } }));
}

/**
 * Runs before first paint (layout.tsx): marks <html data-signed-in> when this device holds a Microsoft sign-in, the
 * same test as lib/signed-in.ts, so a signed-in owner opening `/` never sees the landing page flash before Home.
 */
export const SIGNED_IN_PROBE = `try{var L=localStorage,l=null,e=0,s=0;for(var i=0;i<L.length;i++){var k=L.key(i)||"";if(k.indexOf("msal.accnomos-")===0){s=1;break}if(/^msal\\.(\\d+\\.)?account\\.keys$/.test(k)){try{var v=JSON.parse(L.getItem(k)||"[]");l=l||(Array.isArray(v)&&v.length>0)}catch(x){l=true}}else if(/^msal\\.\\d+\\|/.test(k))e=1}if(!s)s=l===null?e:l;if(s)document.documentElement.setAttribute("data-signed-in","")}catch(x){}`;
