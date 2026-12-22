"""Accountant partners (app/billing/partners.py): codes and links, the discount at Stripe and at PayPal, free months on
a chosen plan, commission from the providers' events, refunds, payouts, and who may see what. Fakes only."""

from __future__ import annotations

import hashlib
import hmac
import json
import time
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from accnomos_connectors.base import Identity
from app import identity
from app.billing import fakes, partners, paypal_api, stripe_api
from app.billing import registry as R
from app.billing import routes as billing_routes
from app.billing import service as S

BOSS = "boss@accnomos.example"
PAT = "pat@smith-books.example"
SECRET = "whsec_partners"


def h(email: str) -> dict[str, str]:
    return {"X-Graph-Token": "tok", "X-User": email}


A, CLIENT, ACCOUNTANT = h(BOSS), h("sam@example.co.uk"), h(PAT)
SIGNED = {
    k: "x"
    for k in (
        "PAYPAL-AUTH-ALGO",
        "PAYPAL-CERT-URL",
        "PAYPAL-TRANSMISSION-ID",
        "PAYPAL-TRANSMISSION-SIG",
        "PAYPAL-TRANSMISSION-TIME",
    )
}


@pytest.fixture
def reg(monkeypatch: pytest.MonkeyPatch):
    r = R.MemoryRegistry(storage=True)
    R.install(r)
    S.forget()
    fakes.reset()
    fakes.install()
    fakes.paypal_reset()
    fakes.paypal_install()
    env = {
        "ADMIN_EMAILS": BOSS,
        "PAYMENTS_PROVIDER": "stripe,paypal",
        "STRIPE_SECRET_KEY": "sk_test_partners",
        "STRIPE_WEBHOOK_SECRET": SECRET,
        "PAYPAL_CLIENT_ID": "sandbox-client",
        "PAYPAL_CLIENT_SECRET": "sandbox-secret",
        "PAYPAL_WEBHOOK_ID": "WH-OURS",
        "ACCNOMOS_WEB_URL": "https://app.accnomos.example",
    }
    for plan in ("STARTER", "COMPREHENSIVE", "ULTIMATE"):
        for every in ("MONTH", "YEAR"):
            env[f"PAYPAL_PLAN_{plan}_{every}"] = f"P-{plan}-{every}"
            env[f"STRIPE_PRICE_{plan}_{every}"] = f"price_{plan.lower()}_{every.lower()}"
    for k in ("BILLING_RETURN_URL", "PAYPAL_BASE", "PAYMENTS_LIVE", "PAYPAL_VAT_PERCENT"):
        monkeypatch.delenv(k, raising=False)
    for k, v in env.items():
        monkeypatch.setenv(k, v)

    async def no_books(_request) -> dict:
        return {"bank_feeds": 0, "marketplaces": 0, "autopilot_rules": 0, "users": 1}

    monkeypatch.setattr(billing_routes, "read_gauges", no_books)
    yield r
    R.install(None)
    S.forget()
    stripe_api.TRANSPORT = None
    paypal_api.TRANSPORT = None


@pytest.fixture
def client():
    from app.main import app

    return TestClient(app)


def ok(r: Any, status: int = 200) -> Any:
    assert r.status_code == status, (r.request.url.path, r.status_code, r.text)
    return r.json()


def _accountant(client: TestClient, **over: Any) -> dict:
    body = {"name": "Pat Smith", "firm": "Smith Books", "email": PAT, **over}
    return ok(client.post("/admin/accountants", json=body, headers=A), 201)


def _detail(client: TestClient, accountant: dict) -> dict:
    return ok(client.get(f"/admin/accountants/{accountant['id']}", headers=A))


def _account(client: TestClient, who: dict = CLIENT) -> dict:
    return ok(client.get("/account", headers=who))


def _redeem(client: TestClient, code: str, who: dict = CLIENT) -> dict:
    return ok(client.post("/billing/redeem", json={"code": code}, headers=who))


def _checkout(client: TestClient, provider: str, plan: str = "starter", interval: str = "month", **over: Any):
    body = {"plan_code": plan, "interval": interval, "provider": provider, **over}
    return client.post("/billing/checkout", json=body, headers=CLIENT)


def _paypal_body(path: str = "/v1/billing/subscriptions") -> dict:
    return [b for m, p, b in fakes.PAYPAL_CALLS if p == path and m == "POST"][-1]


def _stripe_calls(path: str) -> list[dict]:
    return [f for m, p, f in fakes.CALLS if p == path and m == "POST"]


def _stripe(client: TestClient, event_id: str, kind: str, obj: dict) -> dict:
    payload = json.dumps({"id": event_id, "type": kind, "data": {"object": obj}}).encode()
    t = int(time.time())
    sig = hmac.new(SECRET.encode(), f"{t}.".encode() + payload, hashlib.sha256).hexdigest()
    return ok(client.post("/billing/stripe/webhook", content=payload, headers={"Stripe-Signature": f"t={t},v1={sig}"}))


def _paypal(client: TestClient, event_id: str, kind: str, resource: dict) -> dict:
    event = {"id": event_id, "event_type": kind, "resource": resource}
    return ok(client.post("/billing/paypal/webhook", content=json.dumps(event).encode(), headers=SIGNED))


def _invoice(acc_id: str, inv: str = "in_1", *, net: int = 750, paid: int = 900, **over: Any) -> dict:
    return {
        "id": inv,
        "billing_reason": "subscription_cycle",
        "amount_paid": paid,
        "total": paid,
        "total_excluding_tax": net,
        "customer": "cus_x",
        "parent": {"subscription_details": {"subscription": "sub_1", "metadata": {"account_id": acc_id}}},
        **over,
    }


def _paying(reg: R.MemoryRegistry, client: TestClient, code: str) -> str:
    """A client linked by `code` with an active Stripe subscription; the account id."""
    acc = _redeem(client, code)["account"]
    reg.accounts[acc["id"]].update(status="active", stripe_subscription_id="sub_1", plan_code="starter")
    S.forget()
    return acc["id"]


# --------------------------------------------------------------------------- #
# Admin adds an accountant
# --------------------------------------------------------------------------- #


def test_adding_an_accountant_makes_a_25_percent_code(reg: R.MemoryRegistry, client: TestClient):
    made = _accountant(client)
    assert made["code"].startswith("SMITHBOOKS-") and made["commission_percent"] == 25
    code = _detail(client, made)["codes"][0]
    assert (code["code"], code["kind"], code["value"], code["active"]) == (made["code"], "percent", 25, True)
    coupon = _stripe_calls("/v1/coupons")[-1]
    assert (coupon["percent_off"], coupon["duration"]) == ("25", "forever")
    assert [r["action"] for r in reg.audit] == ["create_accountant"]
    again = client.post("/admin/accountants", json={"name": "P", "email": PAT.upper()}, headers=A)
    assert again.status_code == 409


def test_a_taken_code_leaves_no_half_made_accountant(reg: R.MemoryRegistry, client: TestClient):
    _accountant(client, code="SMITH25")
    body = {"name": "Other", "email": "o@other.example", "code": "smith25"}
    assert client.post("/admin/accountants", json=body, headers=A).status_code == 409
    assert len(reg.accountants) == 1


def test_a_new_discount_replaces_the_old_code(reg: R.MemoryRegistry, client: TestClient):
    made = _accountant(client, code="SMITH25")
    body = {"kind": "percent", "value": 30}
    new = ok(client.post(f"/admin/accountants/{made['id']}/codes", json=body, headers=A), 201)
    assert _detail(client, made)["accountant"]["code"] == new["code"]
    assert reg.codes["SMITH25"]["active"] is False
    too_much = client.post(f"/admin/accountants/{made['id']}/codes", json={**body, "value": 95}, headers=A)
    assert too_much.status_code == 400


# --------------------------------------------------------------------------- #
# Linking
# --------------------------------------------------------------------------- #


def test_the_link_page_says_whose_code_it_is(reg: R.MemoryRegistry, client: TestClient):
    code = _accountant(client)["code"]
    out = ok(client.get(f"/billing/accountant-code/{code.lower()}"))
    assert (out["valid"], out["name"], out["firm"], out["value"]) == (True, "Pat Smith", "Smith Books", 25)
    assert "email" not in out
    ok(client.post("/admin/codes", json={"code": "WELCOME20", "kind": "percent", "value": 20}, headers=A), 201)
    for other in ("WELCOME20", "NOPE-1", "x"):
        assert ok(client.get(f"/billing/accountant-code/{other}")) == {"valid": False}


def test_using_the_code_links_the_client(reg: R.MemoryRegistry, client: TestClient):
    made = _accountant(client)
    assert _account(client)["accountant"] is None
    out = _redeem(client, made["code"])
    assert out["ok"] and "Pat Smith, Smith Books" in out["message"]
    assert out["account"]["accountant"]["discount_percent"] == 25
    stats = _detail(client, made)["accountant"]
    assert (stats["linked"], stats["trialing"], stats["paying"]) == (1, 1, 0)


def test_codes_refused(reg: R.MemoryRegistry, client: TestClient):
    code = _accountant(client)["code"]
    second = _accountant(client, email="kim@other.example", name="Kim", firm=None)
    assert "your own code" in _redeem(client, code, ACCOUNTANT)["message"]
    assert _redeem(client, code)["ok"]
    assert _redeem(client, code)["ok"]  # twice is harmless
    assert "another accountant" in _redeem(client, second["code"])["message"]
    assert _checkout(client, "stripe", promo_code=second["code"]).status_code == 400
    assert len(reg.referral_rows) == 1
    # someone who already pays is for an admin to link
    payer = _account(client, h("payer@example.co.uk"))
    reg.accounts[payer["id"]]["status"] = "active"
    S.forget()
    assert "already have a paid plan" in _redeem(client, code, h("payer@example.co.uk"))["message"]
    link = f"/admin/accountants/{second['id']}/clients"
    ok(client.post(link, json={"client": "Payer@example.co.uk"}, headers=A), 201)
    assert _detail(client, second)["accountant"]["paying"] == 1
    assert client.post(link, json={"client": "payer@example.co.uk"}, headers=A).status_code == 409
    assert client.post(link, json={"client": "nobody@example.co.uk"}, headers=A).status_code == 404


def test_an_inactive_accountants_codes_stop_working(reg: R.MemoryRegistry, client: TestClient):
    made = _accountant(client)
    ok(client.patch(f"/admin/accountants/{made['id']}", json={"active": False}, headers=A))
    assert _redeem(client, made["code"])["ok"] is False
    assert ok(client.get(f"/billing/accountant-code/{made['code']}")) == {"valid": False}
    assert ok(client.get("/partner", headers=ACCOUNTANT))["partner"] is None


# --------------------------------------------------------------------------- #
# The discount at checkout
# --------------------------------------------------------------------------- #


def test_stripe_takes_the_discount_without_typing_it_again(reg: R.MemoryRegistry, client: TestClient):
    code = _accountant(client)["code"]
    _redeem(client, code)
    ok(_checkout(client, "stripe"))
    session = _stripe_calls("/v1/checkout/sessions")[-1]
    assert session["metadata[promo_code]"] == code and session["discounts[0][coupon]"]


def test_paypal_takes_it_as_the_price_of_every_payment(reg: R.MemoryRegistry, client: TestClient):
    code = _accountant(client)["code"]
    ok(_checkout(client, "paypal", promo_code=code))
    body = _paypal_body()
    acc = _account(client)
    assert body["custom_id"] == f"{acc['id']}|{code}" and len(body["custom_id"]) <= 127
    price = next(p for p in ok(client.get("/plans")) if p["code"] == "starter")["price_month_pence"]
    want = paypal_api.value(price - partners.share(price, 25))
    assert body["plan"]["billing_cycles"] == [
        {
            "sequence": 1,
            "total_cycles": 0,
            "pricing_scheme": {"fixed_price": {"currency_code": "GBP", "value": want}},
        }
    ]
    assert acc["accountant"]["name"] == "Pat Smith"  # typing it at checkout links too


def _activate(client: TestClient, sub_id: str) -> dict:
    sub = fakes.PAYPAL_STATE["subscriptions"][sub_id]
    sub.update(status="ACTIVE", start_time="2026-11-01T00:00:00Z")
    _paypal(client, f"WH-{sub_id}", "BILLING.SUBSCRIPTION.ACTIVATED", sub)
    return sub


def test_paypal_counts_the_code_and_keeps_it_when_the_plan_changes(reg: R.MemoryRegistry, client: TestClient):
    code = _accountant(client)["code"]
    ok(_checkout(client, "paypal", promo_code=code))
    sub_id = next(iter(fakes.PAYPAL_STATE["subscriptions"]))
    _activate(client, sub_id)
    assert _account(client)["status"] == "active" and reg.codes[code]["redeemed_count"] == 1
    ok(client.post("/billing/change-plan", json={"plan_code": "ultimate", "interval": "year"}, headers=CLIENT))
    price = reg.plans["ultimate"]["price_year_pence"]
    override = _paypal_body(f"/v1/billing/subscriptions/{sub_id}/revise")["plan"]["billing_cycles"][0]
    want = paypal_api.value(price - partners.share(price, 25))
    assert override["pricing_scheme"]["fixed_price"]["value"] == want


def test_ordinary_codes_at_paypal_must_be_for_every_payment(reg: R.MemoryRegistry, client: TestClient):
    for body in ({"code": "ONCE20", "value": 20}, {"code": "ALWAYS20", "value": 20, "forever": True}):
        ok(client.post("/admin/codes", json={"kind": "percent", **body}, headers=A), 201)
    refused = _checkout(client, "paypal", promo_code="ONCE20")
    assert refused.status_code == 400 and "pay by card" in refused.json()["detail"]
    ok(_checkout(client, "paypal", promo_code="ALWAYS20"))
    assert "plan" in _paypal_body()
    free = {"code": "FREE100", "kind": "percent", "value": 100, "forever": True}
    ok(client.post("/admin/codes", json=free, headers=A), 201)
    assert _checkout(client, "paypal", promo_code="FREE100").status_code == 400  # PayPal has no £0 price
    both = {"code": "BOTH", "kind": "percent", "value": 5, "forever": True, "duration_months": 3}
    assert client.post("/admin/codes", json=both, headers=A).status_code == 400


# --------------------------------------------------------------------------- #
# Free months on a chosen plan
# --------------------------------------------------------------------------- #


def test_free_months_on_the_chosen_plan_link_the_client(reg: R.MemoryRegistry, client: TestClient):
    made = _accountant(client)
    path = f"/admin/accountants/{made['id']}/codes"
    assert client.post(path, json={"kind": "free_months", "value": 12}, headers=A).status_code == 400
    gift = {"kind": "free_months", "value": 12, "plan_code": "ultimate", "max_redemptions": 1}
    code = ok(client.post(path, json=gift, headers=A), 201)["code"]
    out = _redeem(client, code)
    acc = out["account"]
    assert out["ok"] and "12 months free" in out["message"] and "Pat Smith" in out["message"]
    assert (acc["status"], acc["plan_code"], acc["accountant"]["discount_percent"]) == ("comped", "ultimate", 25)
    shown = _detail(client, made)
    assert shown["accountant"]["free"] == 1 and shown["clients"][0]["free_until"]
    assert _redeem(client, code, h("two@example.co.uk"))["ok"] is False  # one use only
    assert "own code" not in out["message"]


def test_a_free_code_from_another_accountant_is_not_spent(reg: R.MemoryRegistry, client: TestClient):
    first = _accountant(client)
    second = _accountant(client, email="kim@other.example", name="Kim")
    gift = {"kind": "free_months", "value": 6, "plan_code": "starter", "max_redemptions": 1}
    code = ok(client.post(f"/admin/accountants/{second['id']}/codes", json=gift, headers=A), 201)["code"]
    _redeem(client, first["code"])
    assert _redeem(client, code)["ok"] is False
    assert reg.codes[code]["redeemed_count"] == 0


# --------------------------------------------------------------------------- #
# Commission
# --------------------------------------------------------------------------- #


def test_commission_is_a_share_of_each_payment_ex_vat(reg: R.MemoryRegistry, client: TestClient):
    made = _accountant(client)
    acc_id = _paying(reg, client, made["code"])
    assert _stripe(client, "evt_1", "invoice.paid", _invoice(acc_id))["handled"]
    _stripe(client, "evt_2", "invoice.paid", _invoice(acc_id))  # the same invoice told twice
    line = _detail(client, made)["commissions"][0]
    assert (line["net_pence"], line["percent"], line["amount_pence"]) == (750, 25, 188)  # 187.5 rounds up
    assert len(reg.commission_rows) == 1
    # part of it paid from credit: only what was taken counts
    _stripe(client, "evt_3", "invoice.paid", _invoice(acc_id, "in_2", amount_paid=450))
    assert reg.commission_rows[-1]["net_pence"] == 375


@pytest.mark.parametrize(
    "over",
    [
        {"amount_paid": 0, "total": 0, "total_excluding_tax": 0, "billing_reason": "subscription_create"},
        {"billing_reason": "manual"},
        {"parent": {"subscription_details": {"subscription": "sub_other", "metadata": {}}}, "customer": "cus_1"},
    ],
    ids=["trial", "top-up", "another subscription"],
)
def test_no_commission(over: dict, reg: R.MemoryRegistry, client: TestClient):
    acc_id = _paying(reg, client, _accountant(client)["code"])
    reg.accounts[acc_id]["stripe_customer_id"] = "cus_1"
    assert _stripe(client, "evt_1", "invoice.paid", _invoice(acc_id, **over))["handled"] is False
    assert reg.commission_rows == []


def test_commission_stops_when_the_link_ends_or_the_accountant_is_inactive(reg: R.MemoryRegistry, client: TestClient):
    made = _accountant(client)
    acc_id = _paying(reg, client, made["code"])
    ok(client.patch(f"/admin/accountants/{made['id']}", json={"active": False}, headers=A))
    _stripe(client, "evt_1", "invoice.paid", _invoice(acc_id))
    assert reg.commission_rows == []
    ok(client.patch(f"/admin/accountants/{made['id']}", json={"active": True}, headers=A))
    assert ok(client.post("/billing/accountant/remove", headers=CLIENT))["accountant"] is None
    _stripe(client, "evt_2", "invoice.paid", _invoice(acc_id, "in_2"))
    assert reg.commission_rows == []
    gone = _detail(client, made)["clients"][0]
    assert gone["ended_at"] and gone["status"] is None and gone["plan_code"] is None


def test_stripe_refunds_take_it_back_in_step(reg: R.MemoryRegistry, client: TestClient, monkeypatch):
    acc_id = _paying(reg, client, _accountant(client)["code"])
    _stripe(client, "evt_1", "invoice.paid", _invoice(acc_id, net=1000, paid=1200))

    async def invoice_of(_self, intent: str) -> str | None:
        return {"pi_1": "in_1"}.get(intent)

    monkeypatch.setattr(stripe_api.StripeBilling, "invoice_of", invoice_of)
    charge = {"id": "ch_1", "amount": 1200, "payment_intent": "pi_1"}
    for n, refunded in enumerate((600, 600, 1200)):  # half, the same event again, then all of it
        _stripe(client, f"evt_r{n}", "charge.refunded", {**charge, "amount_refunded": refunded})
    assert [c["amount_pence"] for c in reg.commission_rows] == [250, -125, -125]
    assert _stripe(client, "evt_x", "charge.refunded", {**charge, "payment_intent": "pi_9"})["handled"] is False


def test_paypal_sales_and_refunds(reg: R.MemoryRegistry, client: TestClient):
    made = _accountant(client)
    ok(_checkout(client, "paypal", promo_code=made["code"]))
    sub_id = next(iter(fakes.PAYPAL_STATE["subscriptions"]))
    fakes.PAYPAL_STATE["subscriptions"][sub_id].update(status="ACTIVE", start_time="2026-11-01T00:00:00Z")
    sale = {"id": "SALE1", "billing_agreement_id": sub_id, "state": "completed"}
    sale["amount"] = {"total": "9.00", "currency": "GBP"}
    _paypal(client, "WH-1", "PAYMENT.SALE.COMPLETED", sale)  # before the subscription's own event
    assert _account(client)["status"] == "active"
    assert [(c["net_pence"], c["amount_pence"]) for c in reg.commission_rows] == [(750, 188)]
    _activate(client, sub_id)
    assert reg.codes[made["code"]]["redeemed_count"] == 1
    part = {"id": "REF1", "sale_id": "SALE1", "amount": {"total": "4.50", "currency": "GBP"}}
    _paypal(client, "WH-2", "PAYMENT.SALE.REFUNDED", part)
    assert reg.commission_rows[-1]["amount_pence"] == -94
    _paypal(client, "WH-3", "PAYMENT.SALE.REVERSED", sale)
    assert sum(c["amount_pence"] for c in reg.commission_rows) == 0
    unknown = {**sale, "id": "SALE2", "billing_agreement_id": "I-NOBODY"}
    assert _paypal(client, "WH-4", "PAYMENT.SALE.COMPLETED", unknown)["handled"] is False


def test_a_payout_settles_exactly_what_the_admin_saw(reg: R.MemoryRegistry, client: TestClient):
    made = _accountant(client)
    acc_id = _paying(reg, client, made["code"])
    _stripe(client, "evt_1", "invoice.paid", _invoice(acc_id, net=1000, paid=1200))
    path = f"/admin/accountants/{made['id']}"
    ok(client.post(f"{path}/adjustments", json={"amount_pence": 100, "note": "Goodwill"}, headers=A), 201)
    stale = client.post(f"{path}/payouts", json={"expected_pence": 250}, headers=A)
    assert stale.status_code == 409 and "£3.50" in stale.json()["detail"]
    ok(client.post(f"{path}/payouts", json={"expected_pence": 350, "reference": "BACS 1"}, headers=A), 201)
    shown = _detail(client, made)
    assert (shown["accountant"]["owed_pence"], shown["accountant"]["paid_pence"]) == (0, 350)
    assert all(c["paid_out"] for c in shown["commissions"]) and shown["payouts"][0]["reference"] == "BACS 1"
    assert client.post(f"{path}/payouts", json={"expected_pence": 350}, headers=A).status_code == 409


# --------------------------------------------------------------------------- #
# The accountant's own page
# --------------------------------------------------------------------------- #


def test_the_accountant_sees_their_clients_and_can_let_one_go(reg: R.MemoryRegistry, client: TestClient):
    made = _accountant(client)
    ok(client.patch(f"/admin/accountants/{made['id']}", json={"notes": "secret note"}, headers=A))
    acc_id = _paying(reg, client, made["code"])
    r = client.get("/partner", headers=ACCOUNTANT)
    mine = ok(r)["partner"]
    assert (
        mine["code"] == made["code"]
        and mine["paying"] == mine["linked"] == 1
        and mine["clients"][0]["account_id"] == acc_id
    )
    assert "secret note" not in r.text and "auth_subject" not in r.text
    assert all(a["email"] != PAT for a in reg.accounts.values())  # looking does not open an account
    assert client.post(f"/partner/clients/{acc_id}/end", headers=h("x@example.co.uk")).status_code == 403
    other = h("kim@other.example")
    _accountant(client, email="kim@other.example", name="Kim")
    assert client.post(f"/partner/clients/{acc_id}/end", headers=other).status_code == 404
    ok(client.post(f"/partner/clients/{acc_id}/end", headers=ACCOUNTANT))
    assert _account(client)["accountant"] is None


def test_an_accountant_is_known_by_verified_login_then_by_stable_id(
    reg: R.MemoryRegistry, client: TestClient, monkeypatch
):
    made = _accountant(client)
    people = {
        # a work tenant can give anyone this contact address: it is not a sign-in name
        "impostor": Identity(email=PAT, subject="oid-9", login="mallory@evil.example"),
        "unverified": Identity(email=PAT, subject="oid-8", login=""),
        "pat": Identity(email="pat.other@smith-books.example", subject="oid-1", login=PAT),
        "renamed": Identity(email=PAT, subject="oid-1", login="pat.jones@smith-books.example"),
        "recycled": Identity(email=PAT, subject="oid-2", login=PAT),  # the address given to someone new
    }

    async def who(token: str, hint: str | None = None, kind: str | None = None) -> Identity:
        if token not in people:
            raise HTTPException(401, "who?")
        return people[token]

    def seen(name: str) -> bool:
        return ok(client.get("/partner", headers={"X-Graph-Token": name}))["partner"] is not None

    monkeypatch.setattr(identity, "verified_identity", who)
    assert not seen("impostor") and not seen("unverified")
    assert seen("pat") and seen("renamed") and not seen("recycled")
    reg.accountants[made["id"]].update(auth_kind=None, auth_subject=None)  # what "reset sign-in" does
    assert seen("recycled") and not seen("pat")


def test_admin_routes_are_for_admins(reg: R.MemoryRegistry, client: TestClient):
    made = _accountant(client)
    path = f"/admin/accountants/{made['id']}"
    calls = [
        ("GET", "/admin/accountants"),
        ("POST", "/admin/accountants"),
        ("GET", path),
        ("PATCH", path),
        *(("POST", f"{path}/{p}") for p in ("codes", "clients", "clients/x/end", "payouts", "adjustments")),
    ]
    for method, url in calls:
        assert client.request(method, url, json={}, headers=ACCOUNTANT).status_code in (403, 422), url
        assert client.request(method, url, json={}, headers={}).status_code in (401, 422), url
    assert client.get(path, headers=ACCOUNTANT).status_code == 403


def test_the_account_page_survives_a_registry_failure(reg: R.MemoryRegistry, client: TestClient, monkeypatch):
    async def broken(_account_id: str) -> dict | None:
        raise R.RegistryError(500, "down")

    monkeypatch.setattr(reg, "live_referral", broken)
    assert _account(client)["accountant"] is None


@pytest.mark.parametrize(("pence", "percent", "want"), [(1000, 25, 750), (999, 25, 749), (1, 50, 0), (2500, 33, 1675)])
def test_discounted(pence: int, percent: int, want: int):
    assert partners.discounted(pence, {"kind": "percent", "value": percent}) == want


def test_the_rest_of_the_trial_is_kept(reg: R.MemoryRegistry, client: TestClient):
    code = _accountant(client)["code"]
    ok(_checkout(client, "paypal", promo_code=code))
    start = paypal_api.parse_time(_paypal_body()["start_time"])
    assert start is not None and start > datetime.now(UTC) + timedelta(days=80)


async def test_before_the_migration_there_are_simply_no_accountants(monkeypatch: pytest.MonkeyPatch):
    """The runtime may be deployed before migration 0003 is run: reads for everyone find nothing, writes still fail."""
    seen: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(404, json={"code": "PGRST205", "message": "Could not find the table"})

    monkeypatch.setattr(R, "TRANSPORT", httpx.MockTransport(handle))
    db = R.SupabaseRegistry("https://proj.supabase.co", "service-key")
    assert await db.live_referral("a1") is None
    assert await db.commissions_for("stripe:in_1") == []
    assert await db.find_accountant(PAT) is None
    assert seen[0].url.params["ended_at"] == "is.null"
    with pytest.raises(R.RegistryError):
        await db.start_referral("a1", "b1", None)
