"""Accnomos Agent Runtime (stateless).

Every request carries the user's storage access token and AI config in headers; the runtime does the
work against the user's own cloud folder and Meta models, returns, and keeps nothing.
"""

from __future__ import annotations

import logging
import os
import re
import time

import httpx
from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field

from app import demo, layout
from app.accounts import GoogleTokenAlias
from app.ai.config import TEST_AI_MODEL, base_url_allowed, is_test_mode, stub_ai_base
from app.security import SecurityMiddleware, install_log_scrubbing, scrub

install_log_scrubbing()

from app.billing import sentry as _sentry  # noqa: E402

_sentry.init()  # error reports only when SENTRY_DSN is set (app/billing/sentry.py)

app = FastAPI(title="Accnomos Agent Runtime", version="0.1.0")
STARTED = time.time()


def cors_origins(raw: str) -> list[str]:
    """Exact `scheme://host[:port]` origins from CORS_ORIGINS; anything else (a wildcard, a path) is refused."""
    origins = [o.strip().rstrip("/") for o in raw.split(",") if o.strip()]
    bad = [o for o in origins if not re.fullmatch(r"https?://[A-Za-z0-9.-]+(:\d{1,5})?", o)]
    if bad:
        raise RuntimeError(f"CORS_ORIGINS must list exact origins, not {bad}")
    return origins


# Browsers (PWA) call the runtime directly; it keeps nothing, so CORS is the only gate. The security middleware
# sits inside CORS so its 4xx/5xx answers still reach the page.
from app.billing.middleware import BillingMiddleware  # noqa: E402
from app.sandbox_services import SandboxServicesMiddleware  # noqa: E402

app.add_middleware(SandboxServicesMiddleware)  # innermost: sandbox connections are for the demo
app.add_middleware(BillingMiddleware)  # next: plan limits and read-only accounts (app/billing/middleware.py)
app.add_middleware(
    GoogleTokenAlias
)  # next: a Google client's: a Google client's `Authorization: Bearer` -> X-Graph-Token
app.add_middleware(SecurityMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins(os.getenv("CORS_ORIGINS", "http://localhost:3000")),
    allow_methods=[
        "GET",
        "POST",
        "PUT",
        "PATCH",
        "DELETE",
    ],  # PATCH: /vehicles/{id}, /mileage/{id}, /mail/mailboxes/{id}
    allow_headers=[
        "Content-Type",
        "X-Graph-Token",
        "X-Mailbox-Token",  # a linked mailbox's own token, POST /mail/scan only (app/routes_mail.py)
        "X-Account-Kind",  # personal | work | google (app/accounts.py)
        "Authorization",  # a Google client may send its token here instead of X-Graph-Token (app/accounts.py)
        "X-User",
        "X-AI-Mode",
        "X-AI-Base-Url",
        "X-AI-Model",
        "X-AI-Route",  # which answers first: Meta API, local model, or local only (app/ai/config.py apply_route)
        "X-Meta-Api-Key",
        "X-Business-Name",
        "X-Autopilot",
        "X-Demo-Session",  # app/demo.py: a demo sandbox instead of a Graph token
        "X-Books-Drive-Id",  # an accountant in a client's shared books (app/sharing.py)
        "X-Books-Item-Id",
        "X-Books-Access",
    ]
    + (["X-Test-Tenant"] if is_test_mode() else []),  # app/testmode.py: one fake OneDrive per Playwright worker
    # Content-Disposition: the page names a downloaded report file (/books/self-employment/reports/*).
    # X-Plan-Limit: a plan limit met without refusing the request (an Autopilot rule not saved; app/billing).
    expose_headers=["X-Correlation-Id", "Retry-After", "Content-Disposition", "X-Plan-Limit"],
    max_age=600,
)


class AiConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mode: str = Field(max_length=10)  # "key" (user's Meta Model API key) | "local" (Glimmer on the user's machine)
    base_url: str | None = Field(default=None, max_length=300)
    model: str | None = Field(default=None, max_length=200)


class AiTestResult(BaseModel):
    ok: bool
    mode: str
    model: str | None = None
    detail: str


@app.get("/health")
async def health() -> dict:
    """Liveness, open to anyone. Since 11 Nov 2026 (owner's request) it says only whether the AI and voice are set up:
    never which providers, models or speech-to-text services the server uses. The details are on the admins-only
    `GET /admin/ai-status` (app/routes_ai.py)."""
    ai = ai_chain_summary()
    stt = stt_summary()
    return {
        "ok": True,
        "service": "runtime",
        "version": app.version,
        "uptime_s": int(time.time() - STARTED),
        "voice": bool(FFMPEG),
        "ai_ok": ai["ok"],
        "voice_ok": bool(FFMPEG) and stt[0]["configured"],
        "stt": stt,
        "folder_layout": layout.health(),
        "ai": ai,
        **({"test_mode": True} if is_test_mode() else {}),
        **({"demo": demo.status()} if demo.enabled() else {}),
    }


#: What a customer may see of the server's AI: our own name, never a provider's or a model's.
PUBLIC_AI_NAME = "Accnomos AI"


def stt_summary() -> list[dict]:
    """Whether the server can transcribe speech, as one entry in the shape older clients read (`configured`); no
    provider name, engine or model. A user's own Meta key in key mode also enables voice for their requests."""
    from app.ai import stt

    configured = any(p["configured"] for p in stt.describe())
    return [{"name": "server", "label": PUBLIC_AI_NAME, "model": PUBLIC_AI_NAME, "configured": configured}]


def ai_chain_summary() -> dict:
    """Whether the server's own AI is set up, in the shape older clients read (`providers[].configured`, `.model`):
    one entry named "Accnomos AI", never the chain, a provider or a model id."""
    from app.ai import providers

    infos = providers.describe()
    ok = any(i.configured for i in infos) if infos else True  # no chain: the single default (AI_MODE), as before
    return {
        "ok": ok,
        "providers": [{"name": "server", "model": PUBLIC_AI_NAME, "configured": ok}],
        "default": "chain" if infos else "server",
    }


@app.post("/ai/test", response_model=AiTestResult)
async def ai_test(cfg: AiConfig, x_meta_api_key: str | None = Header(default=None)) -> AiTestResult:
    """F2: 'Test connection' button. Lists models with the user's key, or pings the user's local agent."""
    if is_test_mode():  # the stub AI stands in for whatever the user typed, so its URL is never called
        cfg = AiConfig(mode="local", base_url=stub_ai_base(), model=TEST_AI_MODEL)
    elif cfg.base_url and not base_url_allowed(cfg.base_url):
        raise HTTPException(400, "base_url is not on this server's allow-list (AI_ALLOWED_BASE_URLS)")
    async with httpx.AsyncClient(timeout=httpx.Timeout(20.0, connect=5.0), follow_redirects=False) as client:
        if cfg.mode == "key":
            if not x_meta_api_key:
                raise HTTPException(400, "X-Meta-Api-Key header required in key mode")
            base = cfg.base_url or os.getenv("MODEL_API_BASE", "https://api.meta.ai/v1")
            r = await client.get(f"{base}/models", headers={"Authorization": f"Bearer {x_meta_api_key}"})
            if r.status_code != 200:
                return AiTestResult(ok=False, mode="key", detail=f"The hosted model's API returned {r.status_code}")
            ids = [m["id"] for m in r.json().get("data", [])]
            want = cfg.model or "muse-spark-1.3"
            return AiTestResult(ok=want in ids, mode="key", model=want, detail=f"{len(ids)} models available")
        if cfg.mode == "local":
            own = bool(
                cfg.base_url
            )  # the caller named the agent; otherwise it is this server's, which needs no sign-in
            base = (cfg.base_url or os.getenv("OLLAMA_BASE", "http://127.0.0.1:11434")).rstrip("/")
            r = await client.get(f"{base}/api/tags")
            if r.status_code != 200:
                return AiTestResult(ok=False, mode="local", detail=f"local agent returned {r.status_code}")
            names = [m["name"] for m in r.json().get("models", [])]
            want = cfg.model or os.getenv("OLLAMA_MODEL", "muse-glimmer:30b")
            if not own:  # the server's own model list and default model are not for an unauthenticated caller
                ok = want in names
                return AiTestResult(ok=ok, mode="local", detail="The local agent answers" if ok else "Model not found")
            return AiTestResult(ok=want in names, mode="local", model=want, detail=f"models: {', '.join(names)}")
    raise HTTPException(400, "mode must be 'key' or 'local'")


from app.routes_ai import admin_router as ai_admin_router  # noqa: E402  GET /admin/ai-status (ADMIN_EMAILS only)
from app.routes_ai import router as ai_router  # noqa: E402  GET /ai/health, GET /ai/calls, POST /ai/warm
from app.routes_extract import router as extract_router  # noqa: E402  POST /extract

app.include_router(ai_router)
app.include_router(ai_admin_router)

app.include_router(extract_router)

from fastapi import Request  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402

from accnomos_connectors.msgraph import GraphError  # noqa: E402
from app.routes_books import router as books_router  # noqa: E402  /books/*

app.include_router(books_router)

from app.routes_scan import router as scan_router  # noqa: E402  /books/scan/jobs (background scans)

app.include_router(scan_router)

from app.sample_books import router as sample_router  # noqa: E402  /books/sample (Load sample books)

app.include_router(sample_router)


@app.exception_handler(GraphError)
async def graph_error(request: Request, exc: GraphError) -> JSONResponse:
    """Expired/insufficient Graph token -> 401 so the app re-authenticates; anything else -> 502. In a client's
    shared books a 403 is the client's permission (view only), not the token: 403, so the app does not sign in again."""
    if exc.status == 403 and request.headers.get("X-Books-Drive-Id"):
        detail = "Your client gave you view-only access to these books, so Microsoft refused the change."
        return JSONResponse(status_code=403, content={"detail": detail})
    status = 401 if exc.status in (401, 403) else 502
    return JSONResponse(status_code=status, content={"detail": scrub(str(exc))})


from app.sharing import ReadOnlyBooks  # noqa: E402


@app.exception_handler(ReadOnlyBooks)
async def read_only_books(_request: Request, exc: ReadOnlyBooks) -> JSONResponse:
    """A write to a client's books opened read-only (an accountant's view): refused, nothing was changed."""
    return JSONResponse(
        status_code=403,
        content={"detail": "You opened these books read-only, so nothing was changed. Queries still work."},
    )


from app.company_lookup import LookupFailed  # noqa: E402
from app.routes_lookup import router as lookup_router  # noqa: E402  /lookup/* (Companies House, VAT check)

app.include_router(lookup_router)


@app.exception_handler(LookupFailed)
async def lookup_failed(_request: Request, exc: LookupFailed) -> JSONResponse:
    """Companies House / VAT check failures: `error` is a stable code the app keys on (e.g. 503
    companies_house_not_configured hides Look up), `detail` is for people."""
    headers = {"Retry-After": str(exc.retry_after)} if exc.retry_after else None
    return JSONResponse(status_code=exc.status, content={"error": exc.code, "detail": scrub(str(exc))}, headers=headers)


from app.validation import UnsafeName  # noqa: E402


@app.exception_handler(UnsafeName)
async def unsafe_name(_request: Request, exc: UnsafeName) -> JSONResponse:
    """A file name that could climb out of its folder (e.g. a hand-edited proposal in the user's books) -> 400."""
    return JSONResponse(status_code=400, content={"detail": f"Bad file name: {exc}"})


from app.routes_vat import router as vat_router  # noqa: E402  GET /books/vat

app.include_router(vat_router)
from app.routes_itsa import router as itsa_router  # noqa: E402  /books/self-employment/* (MTD Income Tax)

app.include_router(itsa_router)
from app.routes_file_yourself import router as file_yourself_router  # noqa: E402  /books/file-it-yourself/*

app.include_router(file_yourself_router)
from app.routes_vat_schemes import router as vat_schemes_router  # noqa: E402  GET/PUT /books/vat/schemes

app.include_router(vat_schemes_router)
from app.routes_dashboard import router as dashboard_router  # noqa: E402  GET /books/dashboard

app.include_router(dashboard_router)
from app.routes_bank import router as bank_router  # noqa: E402  /books/bank/*

app.include_router(bank_router)
from app.routes_bankfeeds import router as bankfeeds_router  # noqa: E402  /books/bankfeeds/* (TrueLayer)

app.include_router(bankfeeds_router)
from app.routes_ebay import public as ebay_public_router  # noqa: E402  eBay account deletion notices
from app.routes_ebay import router as ebay_router  # noqa: E402  /books/ebay/* (Connect eBay)

app.include_router(ebay_router)
app.include_router(ebay_public_router)
from app.routes_ask import router as ask_router  # noqa: E402  POST /books/ask, /books/ask/voice

app.include_router(ask_router)
from app.routes_mail import router as mail_router  # noqa: E402  POST /mail/scan

app.include_router(mail_router)
from app.routes_jobs import router as jobs_router  # noqa: E402  /jobs, /staff, /timesheets

app.include_router(jobs_router)

from app.ai.voice import ffmpeg_path  # noqa: E402

FFMPEG = ffmpeg_path()  # checked once at startup; /books/ask/voice answers 503 without it
if not FFMPEG:
    logging.getLogger("accnomos.runtime").warning("ffmpeg not found: voice questions (/books/ask/voice) are disabled")
from app.routes_contacts import router as contacts_router  # noqa: E402  /contacts/*

app.include_router(contacts_router)
from app.routes_vehicles import router as vehicles_router  # noqa: E402  /vehicles, /mileage

app.include_router(vehicles_router)
from app.routes_invoices import router as invoices_router  # noqa: E402  /invoices/*

app.include_router(invoices_router)
from app.routes_credit_notes import router as credit_notes_router  # noqa: E402  /credit-notes/*, /payments/*

app.include_router(credit_notes_router)
from app.routes_online_payments import router as online_payments_router  # noqa: E402  /payments/online/*

app.include_router(online_payments_router)  # also /invoices/{number}/payment-link*
from app.routes_paypal_sync import router as paypal_sync_router  # noqa: E402  /payments/paypal/*

app.include_router(paypal_sync_router)
from app.routes_paypal_disputes import router as paypal_disputes_router  # noqa: E402  /payments/online/paypal/disputes*

app.include_router(paypal_disputes_router)
from app.routes_billpay import router as billpay_router  # noqa: E402  /billpay/* (bills paid through PayPal)

app.include_router(billpay_router)
from app.routes_cis import router as cis_router  # noqa: E402  /cis/* (CIS and the VAT reverse charge)

app.include_router(cis_router)

from app.routes_items import router as items_router  # noqa: E402  /items/*

app.include_router(items_router)
from app.routes_quotes import router as quotes_router  # noqa: E402  /quotes/*

app.include_router(quotes_router)
from app.routes_overview import router as overview_router  # noqa: E402  /sales/overview, /statements/*

app.include_router(overview_router)
from app.routes_purchase_orders import router as purchase_orders_router  # noqa: E402  /purchase-orders/*

app.include_router(purchase_orders_router)
from app.routes_repeating import router as repeating_router  # noqa: E402  /repeating/*

app.include_router(repeating_router)
from app.routes_actions import router as actions_router  # noqa: E402  /actions/approve, /actions/reject

app.include_router(actions_router)
from app.routes_spending import router as spending_router  # noqa: E402  /books/spending, /books/prices, /shopping

app.include_router(spending_router)
from app.routes_payroll import router as payroll_router  # noqa: E402  /payroll/runs

app.include_router(payroll_router)
from app.routes_payrun import router as payrun_router  # noqa: E402  /payroll/paye/* (PAYE, RTI files, pension)

app.include_router(payrun_router)

from app.routes_plan import router as plan_router  # noqa: E402  /plan/day, /plan/day/apply

app.include_router(plan_router)
from app.routes_calendar import router as calendar_router  # noqa: E402  /calendar/* (events, deadlines sync)

app.include_router(calendar_router)
from app.routes_reports import router as reports_router  # noqa: E402  /reports/pl, aged, vat, trend, export, budgets…

app.include_router(reports_router)
from app.routes_import import router as import_router  # noqa: E402  /import/* (history and opening balances)

app.include_router(import_router)

from app.routes_accounting import router as accounting_router  # noqa: E402  /accounting/* (chart, journals, assets…)

app.include_router(accounting_router)
from app.routes_exports import router as exports_router  # noqa: E402  /exports/* (Reports & exports, import files)

app.include_router(exports_router)
if is_test_mode():  # ACCNOMOS_TEST_MODE=1 only (e2e tests): fakes + stub AI under /__test (app/testmode.py)
    from app import testmode

    testmode.enable()
    testmode.warm()
    app.add_middleware(testmode.TenantMiddleware)  # added last, so outermost: X-Test-Tenant picks the fakes
    app.include_router(testmode.router)

if demo.enabled():  # DEMO_MODE=1: per-visitor sandboxes on the sample books (app/demo.py); needs DEMO_SECRET
    demo.enable()  # after testmode.enable(): it keeps test mode's rate-limit exemptions and its pinned day
    app.include_router(demo.router)


@app.exception_handler(demo.DemoLimit)
async def demo_limit(_request: Request, exc: demo.DemoLimit) -> JSONResponse:
    """A demo sandbox went over its size or file-count limit."""
    return JSONResponse(status_code=413, content={"detail": str(exc)})


from app.routes_accountant import router as accountant_router  # noqa: E402  /accountant/*, /queries/*

app.include_router(accountant_router)


from app.public_chat import router as public_chat_router  # noqa: E402  POST /public/chat (website, no sign-in)

app.include_router(public_chat_router)
from app.routes_todos import router as todos_router  # noqa: E402  /todos

app.include_router(todos_router)
from app.routes_notes import router as notes_router  # noqa: E402  /notes (spoken or typed notes)

app.include_router(notes_router)
from app.routes_audit import router as audit_router  # noqa: E402  GET /audit

app.include_router(audit_router)
from app.routes_personal import router as personal_router  # noqa: E402  /personal/* (budgets, bills, goals)

app.include_router(personal_router)
from app.routes_goals import router as goals_router  # noqa: E402  /books/goals (goals tracked against the books)

app.include_router(goals_router)
from app.routes_grid_filter import router as grid_filter_router  # noqa: E402  POST /ai/grid-filter (Power grid)

app.include_router(grid_filter_router)
from app.routes_property import router as property_router  # noqa: E402  /property/* (landlords, MTD property)

app.include_router(property_router)
from app.routes_tenancies import router as tenancies_router  # noqa: E402  /property/tenancies (tenants, rent)

app.include_router(tenancies_router)
from app.routes_driver import router as driver_router  # noqa: E402  /driver/* (private hire drivers)

app.include_router(driver_router)
from app.routes_pensions import router as pensions_router  # noqa: E402  /pensions/* (the user's own pensions)

app.include_router(pensions_router)
from app.routes_renewals import router as renewals_router  # noqa: E402  /renewals (licence and certificate dates)

app.include_router(renewals_router)
from app.routes_files import backups_router  # noqa: E402  /backups, /backups/verify, /backups/restore
from app.routes_files import router as files_router  # noqa: E402  /files/overview, index, move, archive

app.include_router(files_router)
app.include_router(backups_router)

from app.routes_profile import router as profile_router  # noqa: E402  GET/PUT /profile (app/profile.py)

app.include_router(profile_router)

from app.routes_setup_wizard import router as setup_wizard_router  # noqa: E402  GET/PUT/POST /setup-wizard

app.include_router(setup_wizard_router)

from app.routes_close import router as close_router  # noqa: E402  /close (the month-end close agent)

app.include_router(close_router)


from app.billing import service as billing_service  # noqa: E402
from app.billing.admin import router as billing_admin_router  # noqa: E402  /admin/* (ADMIN_EMAILS only)
from app.billing.analytics import router as billing_analytics_router  # noqa: E402  POST /events, /bug-reports
from app.billing.routes import router as billing_router  # noqa: E402  /plans, /account, /billing/*

app.include_router(billing_router)
app.include_router(billing_admin_router)
app.include_router(billing_analytics_router)

from app.support.routes import admin_router as support_admin_router  # noqa: E402  /admin/support/* (ADMIN_EMAILS)
from app.support.routes import router as support_router  # noqa: E402  /support/* (help articles, assistant, tickets)

app.include_router(support_router)
app.include_router(support_admin_router)


@app.exception_handler(billing_service.PlanLimit)
async def plan_limit(_request: Request, exc: billing_service.PlanLimit) -> JSONResponse:
    """An action past the plan's limit (app/billing/service.py): 402 with what to do about it."""
    return JSONResponse(status_code=402, content=exc.body())


@app.exception_handler(billing_service.ReadOnly)
async def read_only_account(_request: Request, exc: billing_service.ReadOnly) -> JSONResponse:
    return JSONResponse(status_code=402, content=exc.body())
