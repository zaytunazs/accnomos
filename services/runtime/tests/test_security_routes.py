"""Second security pass (docs/SECURITY.md): invariants over every registered route, so a new router cannot skip them.

* every JSON body forbids unknown fields, and every free-text string in it has a length cap;
* dates in bodies are YYYY-MM-DD only, money is whole pence as an integer.
"""

from __future__ import annotations

import typing
from collections.abc import Iterator
from typing import Any

import pytest
from annotated_types import MaxLen
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from pydantic import BaseModel, ValidationError

from accnomos_connectors import FakeStorageProvider
from app import security
from app.books import Books
from app.invoicing import InvoiceDraft
from app.main import app
from app.routes_books import get_books
from app.validation import Day, Pence

H = {"X-Graph-Token": "graph-token-" + "t" * 20, "X-User": "sam@example.co.uk"}


@pytest.fixture
def books() -> Books:
    return Books(FakeStorageProvider())


@pytest.fixture
def client(books: Books) -> Iterator[TestClient]:
    """The real app over in-memory storage: nothing here reaches Graph."""

    async def fake_books() -> Any:
        yield books

    app.dependency_overrides[get_books] = fake_books
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def routes() -> Iterator[APIRoute]:
    def walk(items: list[Any]) -> Iterator[APIRoute]:
        for r in items:
            if hasattr(r, "original_router"):  # FastAPI keeps included routers as a wrapper
                yield from walk(r.original_router.routes)
            elif isinstance(r, APIRoute):
                yield r

    return walk(app.routes)


def body_models(tp: Any, seen: set[type] | None = None) -> Iterator[type[BaseModel]]:
    seen = set() if seen is None else seen
    if typing.get_origin(tp) is not None:
        for a in typing.get_args(tp):
            yield from body_models(a, seen)
        return
    if isinstance(tp, type) and issubclass(tp, BaseModel) and tp not in seen:
        seen.add(tp)
        yield tp
        for f in tp.model_fields.values():
            yield from body_models(f.annotation, seen)


def all_body_models() -> dict[type[BaseModel], set[str]]:
    out: dict[type[BaseModel], set[str]] = {}
    for r in routes():
        for p in r.dependant.body_params:
            for m in body_models(p.field_info.annotation):
                out.setdefault(m, set()).add(f"{'/'.join(sorted(r.methods))} {r.path}")
    return out


def test_the_walk_sees_the_new_routers():
    paths = {r.path for r in routes()}
    assert {
        "/invoices",
        "/actions/approve",
        "/plan/day/apply",
        "/mail/draft-reply",
        "/todos",
        "/payroll/runs/prepare",
        "/vehicles",
        "/mileage",
        "/jobs",
        "/contacts/{contact_id}",
        "/books/dashboard",
        "/audit",
    } <= paths


def test_every_request_body_forbids_unknown_fields():
    loose = {
        f"{m.__module__}.{m.__qualname__}": sorted(where)
        for m, where in all_body_models().items()
        if m.model_config.get("extra") != "forbid"
    }
    assert loose == {}


def _unbounded_str(tp: Any) -> bool:
    """A `str` somewhere in `tp` without a MaxLen on its own Annotated wrapper (dict keys and Literals excepted)."""
    if tp is str:
        return True
    origin = typing.get_origin(tp)
    if origin is typing.Literal:
        return False
    if origin is typing.Annotated:
        inner, *meta = typing.get_args(tp)
        capped = any(
            isinstance(x, MaxLen) or any(isinstance(y, MaxLen) for y in getattr(x, "metadata", [])) for x in meta
        )
        return False if capped else _unbounded_str(inner)
    if origin is dict:
        return _unbounded_str(typing.get_args(tp)[1])
    return any(_unbounded_str(a) for a in typing.get_args(tp))


def test_every_free_text_field_in_a_body_has_a_length_cap():
    missing = sorted(
        f"{m.__module__}.{m.__qualname__}.{name}"
        for m in all_body_models()
        for name, f in m.model_fields.items()
        if _unbounded_str(f.annotation) and not any(isinstance(x, MaxLen) for x in f.metadata)
    )
    assert missing == []


class _Money(BaseModel):
    day: Day
    pence: Pence


@pytest.mark.parametrize(
    "raw",
    [
        '{"day": 1793059200, "pence": 1}',  # a Unix timestamp
        '{"day": "2026-10-27T00:00:00", "pence": 1}',  # a datetime
        '{"day": "27/10/2026", "pence": 1}',
        '{"day": "2026-02-30", "pence": 1}',  # not a real day
        '{"day": "2026-10-27", "pence": 12.0}',  # float pence
        '{"day": "2026-10-27", "pence": "12"}',
        '{"day": "2026-10-27", "pence": true}',
    ],
)
def test_dates_and_money_are_parsed_strictly(raw: str):
    with pytest.raises(ValidationError):
        _Money.model_validate_json(raw)


def test_strict_dates_and_pence_still_take_the_normal_forms():
    from datetime import date

    assert _Money.model_validate_json('{"day": "2026-10-27", "pence": -5}').day == date(2026, 10, 27)
    assert _Money.model_validate({"day": date(2026, 10, 27), "pence": 0}).pence == 0


@pytest.mark.parametrize(
    "change",
    [
        {"issue_date": 1793059200},
        {"lines": [{"description": "x", "quantity": 1, "unit_price_pence": 1000.5}]},
        {"lines": [{"description": "x", "quantity": 1, "unit_price_pence": "1000"}]},
        {"lines": [{"description": "x" * 301, "quantity": 1, "unit_price_pence": 1000}]},
        {"notes": "x" * 1001},
        {"customer": {"name": "JM Trading", "address": "x" * 1001}},
    ],
)
def test_invoice_drafts_refuse_loose_dates_money_and_long_text(change: dict[str, Any]):
    ok = {
        "customer": {"name": "JM Trading"},
        "lines": [{"description": "Work", "quantity": 1, "unit_price_pence": 1000}],
    }
    InvoiceDraft.model_validate(ok)
    with pytest.raises(ValidationError):
        InvoiceDraft.model_validate({**ok, **change})


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("post", "/actions/approve", {"action": {}, "extra": 1}),
        ("post", "/invoices/INV-0001/send", {"confirm": True, "bcc": "x@example.com"}),
        ("post", "/invoices/INV-0001/mark-paid", {"paid_on": "2026-10-27", "amount": 1}),
        ("post", "/plan/day/apply", {"date": "2026-10-27", "plan": [], "force": True}),
        ("put", "/payroll/runs/2026-10", {"lines": [{"staff_id": "a", "hours": 1, "rate_pence": 1, "bonus": 1}]}),
    ],
)
def test_unknown_fields_on_the_new_routes_are_a_422(client: TestClient, method: str, path: str, body: dict[str, Any]):
    r = getattr(client, method)(path, json=body, headers=H)
    assert r.status_code == 422
    assert any(e["type"] == "extra_forbidden" for e in r.json()["detail"])


# --------------------------------------------------------------------------- #
# Outbound: Graph (the connector), allow-listed AI base URLs, Baseten. No URL from a document, email or to-do.
# --------------------------------------------------------------------------- #

APP = __import__("pathlib").Path(__file__).resolve().parents[1] / "app"
NET_MODULES = {"httpx", "requests", "urllib.request", "aiohttp", "socket", "http.client", "urllib3"}
#: The only runtime modules that may import an HTTP library, and what they call.
TALKS_HTTP = {
    "main.py": "/ai/test: the allow-listed AI base URL",
    "ai/ask.py": "cfg.base_url",
    "ai/extract.py": "cfg.base_url",
    "ai/duplicates.py": "cfg.base_url, or a chain provider's c.base_url (server env, ai/providers.py)",
    "ai/cis_read.py": "cfg.base_url",
    "ai/property_read.py": "cfg.base_url",
    "ai/classify.py": "cfg.base_url (what kind of document, before a scan job reads it in full)",
    "ai/crop.py": "cfg.base_url (SAM, key mode)",
    "ai/voice.py": "cfg.base_url",
    "ai/stt.py": "Muse: the user's key-mode cfg.base_url or MODEL_API_BASE; local: SPARK_WHISPER_URL/STT_BASE (env)",
    "ai/anthropic.py": "the anthropic chain provider's c.base_url (ANTHROPIC_BASE, server env, ai/providers.py)",
    "ai/hosted.py": "cfg.base_url, or a chain provider's (SPARK_LLM_BASE, GEMINI_BASE; server env)",
    "ai/verify.py": "cfg.base_url or BASETEN_BASE",
    "ai/remind.py": "httpx errors only",
    "ai/plan.py": "httpx errors only",
    "ai/triage.py": "httpx errors only",
    "public_chat.py": "httpx errors only (the call is ai/ask.py's, to the server's own config)",
    "company_lookup.py": "Companies House (CH_BASE constant) and the relay (HMRC_RELAY_URL): server env only",
    "payment_providers.py": "Stripe and PayPal: the bases in StripeConfig/PayPalConfig, from server env only",
    "online_fakes.py": "test fakes: builds httpx.Response objects, sends nothing",
    "paypal_disputes.py": "httpx errors only (the model call is ai/ask.py's; PayPal calls are payment_providers.py's)",
    "ai/config.py": "httpx.Timeout only; sends nothing",
    "ai/chain.py": "httpx errors and timeouts only; sends nothing",
    "routes_ai.py": "/ai/health and /ai/warm: the chain providers' c.base_url (server env, ai/providers.py)",
    "truelayer.py": "TrueLayer (bank feeds): the bases in TrueLayerConfig, from server env only",
    "bankfeed_fakes.py": "test fakes: builds httpx.Response objects, sends nothing",
    "ebay.py": "eBay (Connect eBay): the hosts in EbayConfig (SANDBOX/PRODUCTION constants), chosen by server env",
    "ebay_fakes.py": "test fakes: builds httpx.Response objects, sends nothing",
    "billing/registry.py": "Supabase (PostgREST and Storage) at SUPABASE_URL: server env only",
    "billing/stripe_api.py": "Stripe Billing at the API constant (api.stripe.com); key from server env only",
    "billing/paypal_api.py": "PayPal Subscriptions at PAYPAL_BASE (sandbox by default; live only with PAYMENTS_LIVE=1)",
    "billing/fakes.py": "test fakes: builds httpx.Response objects, sends nothing",
}


def _modules_importing_http() -> set[str]:
    import ast

    found = set()
    for path in APP.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            names = (
                [a.name for a in node.names]
                if isinstance(node, ast.Import)
                else [node.module or ""]
                if isinstance(node, ast.ImportFrom)
                else []
            )
            if any(n in NET_MODULES or n.split(".")[0] in {"httpx", "requests", "aiohttp", "urllib3"} for n in names):
                found.add(path.relative_to(APP).as_posix())
    return found


def test_only_known_modules_can_make_http_calls():
    assert _modules_importing_http() == set(TALKS_HTTP)


def test_payment_provider_calls_go_only_to_the_configured_provider_bases():
    """app/payment_providers.py: every request URL starts with a base from StripeConfig/PayPalConfig (server env or
    the documented constants); never a URL a provider, the app or a user sent. Its one client follows no redirect."""
    import ast

    from app.payment_providers import PAYPAL_SANDBOX, PayPalConfig, StripeConfig

    src = (APP / "payment_providers.py").read_text(encoding="utf-8")
    bases = {"self.cfg.connect_base", "self.cfg.api_base", "self.cfg.base"}
    seen = 0
    for node in ast.walk(ast.parse(src)):
        if isinstance(node, ast.JoinedStr) and node.values and isinstance(node.values[0], ast.FormattedValue):
            head = ast.unparse(node.values[0].value)
            if head.startswith("self.cfg."):
                assert head in bases, head
                seen += 1
        if isinstance(node, ast.Call) and ast.unparse(node.func) in ("httpx.AsyncClient", "httpx.Client"):
            assert any(k.arg == "follow_redirects" and ast.unparse(k.value) == "False" for k in node.keywords)
    assert seen >= 8
    cfg = StripeConfig(secret_key="sk_test_x", client_id="ca_x", redirect_uri="https://x/cb")
    assert (cfg.api_base, cfg.connect_base) == ("https://api.stripe.com", "https://connect.stripe.com")
    assert PayPalConfig("a", "b", "c", "d", "https://x/cb").base == PAYPAL_SANDBOX == "https://api-m.sandbox.paypal.com"


def test_truelayer_calls_go_only_to_the_configured_bases():
    """app/truelayer.py: every request URL starts with TrueLayerConfig's auth or API base (server env or the
    documented constants), never a URL TrueLayer, the app or a user sent; its one client follows no redirect. An
    account id read back from the user's books must match bank_feeds.ID_RE before it is put in a path."""
    import ast

    from app.bank_feeds import FeedAccount
    from app.truelayer import SANDBOX_API, SANDBOX_AUTH, TrueLayerConfig

    src = (APP / "truelayer.py").read_text(encoding="utf-8")
    seen = 0
    for node in ast.walk(ast.parse(src)):
        if isinstance(node, ast.JoinedStr) and node.values and isinstance(node.values[0], ast.FormattedValue):
            head = ast.unparse(node.values[0].value)
            if head.startswith(("self.cfg.", "cfg.")):
                assert head in {"self.cfg.auth_base", "self.cfg.api_base", "cfg.auth_base"}, head
                seen += 1
        if isinstance(node, ast.Call) and ast.unparse(node.func) in ("httpx.AsyncClient", "httpx.Client"):
            assert any(k.arg == "follow_redirects" and ast.unparse(k.value) == "False" for k in node.keywords)
    assert seen >= 5
    cfg = TrueLayerConfig("id", "secret", "https://x/cb")
    assert (cfg.auth_base, cfg.api_base) == (SANDBOX_AUTH, SANDBOX_API)
    for bad in ("../me", "..", "."):
        with pytest.raises(ValueError):
            FeedAccount(id=bad, name="x")


def test_every_runtime_http_call_goes_to_an_allow_listed_base_and_follows_no_redirects():
    """Request URLs are f"{<base_url>}/..." where the base is the AI config (allow-listed in app/ai/config.py),
    the verifier backend (that config, or the BASETEN_BASE constant) or /ai/test's checked `base`; never a URL
    read from a document, an email, a to-do or a model reply. And no client follows a redirect off that host."""
    import ast

    calls = 0
    for rel in TALKS_HTTP:
        for node in ast.walk(ast.parse((APP / rel).read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call) and ast.unparse(node.func) in ("httpx.AsyncClient", "httpx.Client"):
                assert not any(
                    k.arg == "follow_redirects" and ast.unparse(k.value) != "False" for k in node.keywords
                ), rel
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr in ("get", "post")
                and ast.unparse(node.func.value) in ("client", "http")
            ):
                calls += 1
                url = node.args[0]
                assert isinstance(url, ast.JoinedStr) and isinstance(url.values[0], ast.FormattedValue), (
                    f"{rel}:{node.lineno}"
                )
                assert ast.unparse(url.values[0].value) in (
                    "cfg.base_url",
                    "be.base_url",
                    "base",
                    "cfg.base_url.rstrip('/')",
                    "c.base_url",  # the AI provider chain: the caller's cfg or a provider from server env only
                ), f"{rel}:{node.lineno} {ast.unparse(url)}"
    assert calls >= 9


def test_the_verifier_only_leaves_for_baseten_or_the_users_own_ai():
    from app.ai.config import AiConfig
    from app.ai.verify import BASETEN_BASE, select_backend

    assert BASETEN_BASE.startswith("https://inference.baseten.co")
    local = AiConfig(mode="local", base_url="http://127.0.0.1:11434", model="m")
    assert select_backend(local, {"BASETEN_API_KEY": "k"}).base_url == local.base_url  # type: ignore[union-attr]
    key = AiConfig(mode="key", base_url="https://api.meta.ai/v1", model="m", api_key="k")
    assert select_backend(key, {"BASETEN_API_KEY": "b", "BASETEN_ENABLED": "1"}).base_url == BASETEN_BASE  # type: ignore[union-attr]
    assert select_backend(key, {}).base_url == key.base_url  # type: ignore[union-attr]


# --------------------------------------------------------------------------- #
# Test mode is inert unless ACCNOMOS_TEST_MODE=1
# --------------------------------------------------------------------------- #

_PROBE = r"""
import json
from fastapi.testclient import TestClient
from app.main import app
from app import security

def walk(items):
    for r in items:
        if hasattr(r, "original_router"):
            yield from walk(r.original_router.routes)
        else:
            yield r

c = TestClient(app)
pre = c.options("/books/summary", headers={"Origin": "http://localhost:3000", "Access-Control-Request-Method": "GET",
                                           "Access-Control-Request-Headers": "x-test-tenant"})
print(json.dumps({
    "test_paths": sorted(p for r in walk(app.routes) if (p := getattr(r, "path", "")).startswith("/__test")),
    "middleware": [m.cls.__name__ for m in app.user_middleware],
    "state": c.get("/__test/state").status_code,
    "reset": c.post("/__test/reset").status_code,
    "graph": c.get("/__test/graph/v1.0/me/drive/special/approot").status_code,
    "tenant_header_allowed": "x-test-tenant" in pre.headers.get("access-control-allow-headers", "").lower(),
    "health_test_mode": "test_mode" in c.get("/health").json(),
    "unlimited": list(security.UNLIMITED_PREFIXES),
}))
"""


@pytest.mark.parametrize("flag", [None, "0", "true", ""])
def test_without_the_flag_no_test_route_header_or_middleware_exists(flag: str | None):
    """Imported fresh, the way the Docker image starts it (ACCNOMOS_TEST_MODE=0) and with the variable unset."""
    import json
    import os
    import subprocess
    import sys

    env = {k: v for k, v in os.environ.items() if not k.startswith("ACCNOMOS_")}
    env.update({"CORS_ORIGINS": "http://localhost:3000", **({"ACCNOMOS_TEST_MODE": flag} if flag is not None else {})})
    out = subprocess.run(
        [sys.executable, "-c", _PROBE], cwd=APP.parent, env=env, capture_output=True, text=True, timeout=120
    )
    assert out.returncode == 0, out.stderr[-2000:]
    got = json.loads(out.stdout.strip().splitlines()[-1])
    assert got == {
        "test_paths": [],
        "middleware": got["middleware"],
        "state": 404,
        "reset": 404,
        "graph": 404,
        "tenant_header_allowed": False,
        "health_test_mode": False,
        "unlimited": [],
    }
    assert "TenantMiddleware" not in got["middleware"]


def test_cors_allows_every_method_a_route_uses_and_no_other():
    """The web app edits vehicles and mileage with PATCH; a method missing here fails only in the browser."""
    used = {m for r in routes() for m in r.methods} - {"HEAD", "OPTIONS"}
    c = TestClient(app)
    for method in sorted(used | {"TRACE", "CONNECT"}):
        r = c.options(
            "/vehicles/abc", headers={"Origin": "http://localhost:3000", "Access-Control-Request-Method": method}
        )
        assert (r.status_code == 200) == (method in used), method


def test_the_test_mode_web_build_is_never_published():
    root = APP.parents[2] / ".github/workflows"
    deploy, e2e = (root / "deploy-web.yml").read_text(encoding="utf-8"), (root / "ci.yml").read_text(encoding="utf-8")
    assert 'NEXT_PUBLIC_TEST_MODE: ""' in deploy and "publish_dir: apps/web/out\n" in deploy
    guard, publish = deploy.index("Refuse to publish a test-mode build"), deploy.index("publish_dir:")
    assert guard < publish and "__test/(graph|ai)" in deploy[guard:publish]
    assert "permissions:\n  contents: read" in e2e and "pnpm run e2e:build" in e2e
    assert not any(word in e2e for word in ("secrets.", "gh-pages", "publish_dir", "contents: write", "docker push"))
    build = (APP.parents[2] / "apps/web/e2e/build.mjs").read_text(encoding="utf-8")
    assert "out-e2e" in build and 'NEXT_PUBLIC_TEST_MODE: "1"' in build


# --------------------------------------------------------------------------- #
# Upload caps and rate limits on the logo route
# --------------------------------------------------------------------------- #


def test_logo_route_has_its_own_small_body_cap():
    from app.security import JSON_LIMIT, SMALL_UPLOADS, body_limit

    assert body_limit("/invoices/profile/logo") == SMALL_UPLOADS["/invoices/profile/logo"] == 2 * 1024 * 1024
    assert body_limit("/invoices/profile") == JSON_LIMIT


def test_logo_upload_over_the_cap_is_refused_before_the_route_reads_it(client: TestClient, books: Books):
    big = {"file": ("logo.png", b"\x89PNG\r\n\x1a\n" + b"0" * (3 * 1024 * 1024), "image/png")}
    r = client.post("/invoices/profile/logo", files=big, headers=H)
    assert r.status_code == 413 and "2 MB" in r.json()["detail"]
    assert not books.storage.files


def test_logo_upload_counts_against_the_rate_limit():
    from fastapi import FastAPI

    from app.security import SecurityMiddleware, TokenBucket

    tiny = FastAPI()
    tiny.add_middleware(SecurityMiddleware, limiter=TokenBucket(2))

    @tiny.post("/invoices/profile/logo")
    async def logo() -> dict:
        return {}

    c = TestClient(tiny)
    codes = [c.post("/invoices/profile/logo", content=b"x").status_code for _ in range(3)]
    assert codes == [200, 200, 429]


# --------------------------------------------------------------------------- #
# Identity: writes need X-User; audit lines say who (user:) or what (agent:)
# --------------------------------------------------------------------------- #

#: Write-method routes that do not take X-User, and why. Anything else that writes must depend on require_user.
NO_USER_NEEDED = {
    "POST /ai/test": "pings the AI the caller names (allow-listed); writes nothing",
    "POST /ai/grid-filter": "turns words into a grid filter (allow-listed columns and operators); writes nothing",
    "POST /extract": "reads one document; writes nothing",
    "POST /books/scan": "the extractor agent files the inbox; audited as agent:extractor / agent:autopilot",
    "POST /books/scan/jobs": (
        "starts the extractor agent on 00 Inbox in the background (as /books/scan); its confirm step needs X-User"
    ),
    "POST /books/rebuild": "rebuilds Books.xlsx from the files already there; no new facts",
    "POST /contacts/import/check": "marks which of the phone's rows are already in the books; saves nothing",
    "POST /books/ask": "answers, or proposes a signed action that only /actions/approve (X-User) runs",
    "POST /books/ask/voice": "as /books/ask",
    "POST /books/ask/transcribe": "speech to text only; writes nothing (the approval it leads to needs X-User)",
    "POST /mail/scan": (
        "the intake agent copies receipts to 00 Inbox; audited as agent:intake (user: when X-User is sent)"
    ),
    "POST /mail/triage": "reads previews; one counts-only audit line as agent:triage (user: when X-User is sent)",
    "POST /jobs/{job_id}/invoice-lines": "proposes lines; marks nothing",
    "POST /invoices/{number}/pdf": "renders the PDF of an invoice the user already wrote; no new facts",
    "POST /credit-notes/{number}/pdf": "renders the PDF of a credit note the user already made; no new facts",
    "POST /quotes/{number}/pdf": "renders the PDF of a quote the user already wrote, as invoices do; no new facts",
    "POST /purchase-orders/{number}/pdf": "renders the PDF of an order the user already wrote; no new facts",
    "POST /statements/{contact_id}/pdf": "renders a customer statement from posted entries; writes nothing",
    "POST /invoices/{number}/reminder-draft": "drafts text for the user to read; sends and writes nothing",
    "POST /plan/day": "proposes a day; writes nothing (apply needs X-User)",
    "POST /ai/warm": "pings the server's own Modal provider (one ping a minute at most); no books, writes nothing",
    "POST /files/archive/preview": "lists what archiving would move; writes nothing (archive needs X-User)",
    "POST /backups/restore/preview": "compares a backup with the books; writes nothing (restore needs X-User)",
    "POST /books/prices/suggest": "the model suggests item matches; nothing is stored (POST /books/prices/matches is)",
    "POST /shopping/lookup": "reads the price history (and a live search, when on); writes nothing",
    "POST /shopping/propose": "proposes a signed card that only /actions/approve (X-User) runs",
    "POST /public/chat": "the website's Accnomos-only chat: no sign-in, reads no user data, writes nothing",
    "POST /ebay/account-deletion": "eBay's account deletion notice: acknowledged; reads and writes no books",
    # app/billing: the account registry, not the books; each verifies the Graph/Google identity itself
    "PATCH /account": "the caller's own analytics opt-out in the registry (verified identity); no books",
    "POST /billing/checkout": "a PayPal subscription (or Stripe Checkout) for the caller's own account; no books",
    "POST /billing/portal": "a PayPal/Stripe billing-management link for the caller's own account; no books",
    "POST /billing/change-plan": "a PayPal plan revision (or Stripe portal) for the caller's own account; no books",
    "POST /billing/cancel": "stops the verified caller's own subscription renewing; no books",
    "POST /billing/redeem": "a promo code on the verified caller's own account; no books",
    "POST /billing/topup": "a Stripe Checkout for a document top-up on the caller's own account; no books",
    "POST /billing/stripe/webhook": "Stripe's signed webhook (STRIPE_WEBHOOK_SECRET); no user, no books",
    "POST /billing/paypal/webhook": "PayPal's webhook, verified with PayPal (PAYPAL_WEBHOOK_ID); no user, no books",
    "PATCH /admin/users/{account_id}": "admin (ADMIN_EMAILS, verified identity); written to admin_audit",
    "POST /admin/users/{account_id}/actions": "admin (ADMIN_EMAILS, verified identity); written to admin_audit",
    "POST /admin/codes": "admin (ADMIN_EMAILS, verified identity); written to admin_audit",
    "PATCH /admin/codes/{code}": "admin (ADMIN_EMAILS, verified identity); written to admin_audit",
    "POST /admin/accountants": "admin (ADMIN_EMAILS, verified identity); written to admin_audit",
    "PATCH /admin/accountants/{accountant_id}": "admin (ADMIN_EMAILS, verified identity); written to admin_audit",
    "POST /admin/accountants/{accountant_id}/codes": "admin (ADMIN_EMAILS, verified identity); in admin_audit",
    "POST /admin/accountants/{accountant_id}/clients": "admin (ADMIN_EMAILS, verified identity); in admin_audit",
    "POST /admin/accountants/{accountant_id}/clients/{account_id}/end": (
        "admin (ADMIN_EMAILS, verified identity); written to admin_audit"
    ),
    "POST /admin/accountants/{accountant_id}/payouts": "admin (ADMIN_EMAILS, verified identity); in admin_audit",
    "POST /admin/accountants/{accountant_id}/adjustments": "admin (ADMIN_EMAILS, verified identity); in admin_audit",
    "POST /partner/clients/{account_id}/end": "a verified accountant partner ends their own link; no books",
    "POST /billing/accountant/remove": "the verified caller ends their own link to an accountant; no books",
    "PATCH /admin/plans/{code}": "admin (ADMIN_EMAILS, verified identity); written to admin_audit",
    "POST /admin/plans/sync-stripe": "admin (ADMIN_EMAILS, verified identity); written to admin_audit",
    "PATCH /admin/bug-reports/{report_id}": "admin (ADMIN_EMAILS, verified identity); written to admin_audit",
    "POST /events": "a product event for the verified caller's account (dropped when opted out); no books",
    "POST /bug-reports": "a problem report from the verified caller; no books",
    "POST /support/assist": "help-centre answer for a signed-in caller or demo (X-Graph-Token / demo); no books",
    "POST /support/assist/voice": "the same, spoken; no books",
    "POST /support/tickets": "a ticket on the verified caller's own registry account; no books",
    "POST /support/tickets/from-card": "the signed ticket card, for the verified caller's own account; no books",
    "POST /support/tickets/{ticket_id}/messages": "a reply on the verified caller's own ticket; no books",
    "POST /admin/support/tickets/{ticket_id}/messages": "admin (ADMIN_EMAILS, verified identity); in admin_audit",
    "PATCH /admin/support/tickets/{ticket_id}": "admin (ADMIN_EMAILS, verified identity); written to admin_audit",
}


def _depends_on(route: APIRoute, call: Any) -> bool:
    def calls(d: Any) -> Iterator[Any]:
        for sub in d.dependencies:
            yield sub.call
            yield from calls(sub)

    return call in set(calls(route.dependant))


def test_every_write_route_needs_x_user_or_is_listed_with_a_reason():
    from app.routes_books import require_user

    unlisted, stale = [], set(NO_USER_NEEDED)
    for r in routes():
        for method in sorted(r.methods & {"POST", "PUT", "PATCH", "DELETE"}):
            key = f"{method} {r.path}"
            if _depends_on(r, require_user):
                assert key not in NO_USER_NEEDED, f"{key} takes X-User now; drop it from NO_USER_NEEDED"
            elif key in NO_USER_NEEDED:
                stale.discard(key)
            else:
                unlisted.append(key)
    assert unlisted == []
    assert stale == set(), "NO_USER_NEEDED lists routes that no longer exist"


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("post", "/actions/approve", {"action": {}}),
        (
            "post",
            "/invoices",
            {"customer": {"name": "x"}, "lines": [{"description": "x", "quantity": 1, "unit_price_pence": 1}]},
        ),
        ("post", "/invoices/INV-0001/send", {"confirm": True}),
        ("post", "/plan/day/apply", {"date": "2026-10-27", "plan": []}),
        ("post", "/mail/draft-reply", {"message_id": "AAMk", "body": "Thanks"}),
        ("post", "/todos", {"text": "Ring Hartley"}),
        ("post", "/payroll/runs/prepare", {"period": "2026-10"}),
        ("post", "/vehicles", {"name": "Van", "kind": "van", "owned_by": "business"}),
    ],
)
def test_writes_without_x_user_are_refused(client: TestClient, method: str, path: str, body: dict[str, Any]):
    r = getattr(client, method)(path, json=body, headers={"X-Graph-Token": H["X-Graph-Token"]})
    assert r.status_code in (400, 422)
    assert "x-user" in r.text.lower()


_ACTOR_PREFIXES = ('f"user:', "f'user:", 'f"agent:', "f'agent:", '"agent:', "'agent:")


def _actor_ok(node: Any) -> bool:
    import ast

    if isinstance(node, ast.IfExp):
        return _actor_ok(node.body) and _actor_ok(node.orelse)
    src = ast.unparse(node)
    return src.startswith(_ACTOR_PREFIXES) or src.endswith("ACTOR") or src.startswith("_actor(") or src == "actor"


def test_every_audit_actor_is_user_or_agent():
    """`books.audit(actor, ...)` and `rebuild_safely(actor)`: an f"user:..." / "agent:..." string, an ...ACTOR
    constant (all "agent:..."), `_actor(user)` or a parameter named `actor`; never a bare e-mail address."""
    import ast
    from pathlib import Path

    bad = []
    for path in sorted((Path(__file__).resolve().parents[1] / "app").rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.args
                and node.func.attr in ("audit", "audit_autopilot", "rebuild_safely")
                and not _actor_ok(node.args[0])
            ):
                bad.append(f"{path.name}:{node.lineno} {node.func.attr}({ast.unparse(node.args[0])})")
    assert bad == []


# Routes that answer without a Graph token, each with its reason. Every other route reaches the user's books, mail or
# the server's look-up keys only through `X-Graph-Token` (get_books and its siblings) and must answer 401 without it.
PUBLIC_ROUTES = {
    "GET /repeating/dates": "date arithmetic for the repeating-schedule form; reads and writes no books",
    "GET /health": "liveness for the container healthcheck; no user data",
    "POST /ai/test": "Settings' Test connection, with the caller's own key or local agent (docs/SECURITY.md)",
    "GET /lookup/status": "says only whether look-ups are configured",
    "GET /books/bank/coding-options": "the fixed chart of accounts and VAT codes; nothing from the user's books",
    "POST /public/chat": "the website's Accnomos-only chat: no sign-in, reads no user data, writes nothing",
    "GET /ai/health": "the server's AI chain for the /models page; no keys, tokens, URLs or user data",
    "GET /ai/calls": "the last AI calls (provider, model, task, timing) for /models; no document or user data",
    "POST /ai/warm": "starts the server's Modal container before a demo; one ping a minute at most, writes nothing",
    "GET /cis/reverse-charge": "fixed text from HMRC's reverse charge guidance; nothing from the user's books",
    "GET /payments/online/stripe/callback": (
        "Stripe's browser redirect; only checks the signed one-time state and hands back to Settings, touches no books"
    ),
    "GET /payments/online/paypal/callback": (
        "PayPal's browser redirect; only checks the signed one-time state and hands back to Settings, touches no books"
    ),
    "GET /books/bankfeeds/callback": (
        "TrueLayer's browser redirect; only checks the signed one-time state and hands back to Bank, touches no books"
    ),
    "GET /books/ebay/callback": (
        "eBay's browser redirect; only checks the signed one-time state and hands back to Bank, touches no books"
    ),
    "GET /ebay/account-deletion": "eBay's endpoint challenge: a hash of its code and server env; no user data",
    "POST /ebay/account-deletion": "eBay's account deletion notice: acknowledged with 204; reads and writes no books",
    "GET /plans": "the public price list (app/billing); no user data",
    "GET /billing/accountant-code/{code}": "whose referral code it is and what it gives, for the /join link",
    "GET /support/articles": "the public help centre's articles; no user data",
    "GET /support/articles/{article_id}": "one public help article; no user data",
    "POST /billing/stripe/webhook": "Stripe's webhook: authenticated by its Stripe-Signature, not a user token",
    "POST /billing/paypal/webhook": "PayPal's webhook: checked with PayPal (verify-webhook-signature), no user token",
}


def test_every_route_but_the_public_ones_needs_a_graph_token() -> None:
    """No header at all, and an empty one: 401 before any body or path validation, on every non-public route. The
    real dependencies (no overrides), so nothing reaches Graph: a request without a token never gets that far."""
    client = TestClient(app)
    seen: set[str] = set()
    for r in routes():
        for method in sorted(r.methods):
            key = f"{method} {r.path}"
            seen.add(key)
            if key in PUBLIC_ROUTES:
                continue
            path = r.path
            for name in r.param_convertors:
                path = path.replace("{" + name + "}", "0" * 32)
            if security.LIMITER:  # ~280 requests from one address: not what this test is about
                security.LIMITER.reset()
            for headers in ({}, {"X-Graph-Token": ""}):
                resp = client.request(method, path, headers={**headers, "X-User": H["X-User"]}, json={})
                assert resp.status_code == 401, (key, headers, resp.status_code, resp.text)
    assert set(PUBLIC_ROUTES) <= seen  # the list names real routes
