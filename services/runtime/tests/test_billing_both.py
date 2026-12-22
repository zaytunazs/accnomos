"""Stripe and PayPal offered together (PAYMENTS_PROVIDER=stripe,paypal): the customer picks one at checkout, and their
subscription's own provider then handles changes, cancelling, its self-service page and the webhooks. Fakes only."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.billing import fakes, payments, paypal_api, stripe_api
from app.billing import registry as R
from app.billing import routes as billing_routes
from app.billing import service as S

USER = "sam@example.co.uk"
BOSS = "boss@accnomos.example"
H = {"X-Graph-Token": "tok", "X-User": USER}
A = {"X-Graph-Token": "tok", "X-User": BOSS}
SECRET = "whsec_both"
CHECKOUT = {"plan_code": "starter", "interval": "month"}
SIGNED = dict.fromkeys(paypal_api.VERIFY_HEADERS.values(), "fake")


@pytest.fixture
def reg(monkeypatch: pytest.MonkeyPatch):
    r = R.MemoryRegistry(storage=True)
    R.install(r)
    S.forget()
    fakes.reset()
    fakes.install()
    fakes.paypal_reset()
    fakes.paypal_install()
    for k, v in {
        "PAYMENTS_PROVIDER": "stripe, PayPal",
        "STRIPE_SECRET_KEY": "sk_test_both",
        "STRIPE_WEBHOOK_SECRET": SECRET,
        "PAYPAL_CLIENT_ID": "sandbox-client",
        "PAYPAL_CLIENT_SECRET": "sandbox-secret",
        "PAYPAL_WEBHOOK_ID": "WH-OURS",
        "PAYPAL_PLAN_STARTER_MONTH": "P-STARTER-M",
        "PAYPAL_PLAN_STARTER_MONTH_INTRO": "P-STARTER-M-INTRO",
        "PAYPAL_PLAN_ULTIMATE_MONTH": "P-ULT-M",
        "ACCNOMOS_WEB_URL": "https://app.accnomos.example",
        "ADMIN_EMAILS": BOSS,
    }.items():
        monkeypatch.setenv(k, v)
    for k in ("BILLING_RETURN_URL", "PAYPAL_BASE", "PAYMENTS_LIVE", "STRIPE_PRICE_TOPUP", "STRIPE_PRICE_STARTER_MONTH"):
        monkeypatch.delenv(k, raising=False)

    async def no_books(_request) -> dict:
        return {"bank_feeds": 0, "marketplaces": 0, "autopilot_rules": 0, "users": 1}

    monkeypatch.setattr(billing_routes, "read_gauges", no_books)
    r.plans["starter"].update(stripe_price_month="price_starter_m")
    yield r
    R.install(None)
    S.forget()
    paypal_api.TRANSPORT = None
    stripe_api.TRANSPORT = None


@pytest.fixture
def client():
    from app.main import app

    return TestClient(app)


def _acc(reg: R.MemoryRegistry) -> dict:
    return next(a for a in reg.accounts.values() if a["email"] == USER)


def _account(client: TestClient) -> dict:
    S.forget()
    return client.get("/account", headers=H).json()


def _paypal(client: TestClient, reg: R.MemoryRegistry, event_id: str, kind: str, sub_id: str, **over) -> dict:
    sub = {
        "id": sub_id,
        "status": "ACTIVE",
        "plan_id": "P-STARTER-M",
        "custom_id": _acc(reg)["id"],
        "start_time": "2026-11-01T00:00:00Z",
        "billing_info": {"next_billing_time": (datetime.now(UTC) + timedelta(days=20)).strftime("%Y-%m-%dT%H:%M:%SZ")},
        **over,
    }
    fakes.PAYPAL_STATE["subscriptions"].setdefault(sub_id, sub)
    event = {"id": event_id, "event_type": f"BILLING.SUBSCRIPTION.{kind}", "resource": sub}
    r = client.post("/billing/paypal/webhook", content=json.dumps(event).encode(), headers=SIGNED)
    assert r.status_code == 200, r.text
    return r.json()


def _stripe(client: TestClient, event_id: str, kind: str, obj: dict) -> dict:
    payload = json.dumps({"id": event_id, "type": kind, "data": {"object": obj}}).encode()
    r = client.post(
        "/billing/stripe/webhook", content=payload, headers={"Stripe-Signature": stripe_api.sign(payload, SECRET)}
    )
    assert r.status_code == 200, r.text
    return r.json()


def _stripe_sub(acc: dict, status: str = "active", sub_id: str = "sub_1") -> dict:
    price = {"id": "price_starter_m", "recurring": {"interval": "month"}}
    return {
        "id": sub_id,
        "customer": "cus_1",
        "status": status,
        "metadata": {"account_id": acc["id"]},
        "items": {"data": [{"price": price, "current_period_end": 1_900_000_000}]},
    }


def _stripe_calls(path: str) -> list[dict]:
    return [form for m, p, form in fakes.CALLS if p == path and m == "POST"]


def _paypal_calls(path: str) -> list:
    return [body for m, p, body in fakes.PAYPAL_CALLS if p == path and m == "POST"]


@pytest.mark.parametrize(
    ("value", "want"),
    [
        ("stripe,paypal", ("stripe", "paypal")),
        (" PayPal , STRIPE ", ("paypal", "stripe")),
        ("stripe,stripe", ("stripe",)),
        ("stripe,paypal-typo", ("stripe",)),
        ("none", ()),
        ("", ()),
    ],
)
def test_the_setting_is_a_list(value: str, want: tuple, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("PAYMENTS_PROVIDER", value)
    assert payments.providers() == want and payments.taking_payments() is bool(want)


def test_both_are_offered_and_one_without_keys_is_not(reg: R.MemoryRegistry, client: TestClient, monkeypatch):
    acc = client.get("/account", headers=H).json()
    assert acc["payments_providers"] == ["stripe", "paypal"] and acc["payments_provider"] == "stripe"
    assert acc["subscribed"] is False
    monkeypatch.delenv("PAYPAL_CLIENT_SECRET")
    assert _account(client)["payments_providers"] == ["stripe"]
    r = client.post("/billing/checkout", json={**CHECKOUT, "provider": "paypal"}, headers=H)
    assert r.status_code == 400 and "isn't available" in r.json()["detail"]


def test_a_live_stripe_key_needs_payments_live(reg: R.MemoryRegistry, monkeypatch):
    for key in ("sk_live_x", "rk_live_x"):
        monkeypatch.setenv("STRIPE_SECRET_KEY", key)
        monkeypatch.delenv("PAYMENTS_LIVE", raising=False)
        assert stripe_api.client() is None and payments.offered() == ("paypal",)
        monkeypatch.setenv("PAYMENTS_LIVE", "1")
        assert stripe_api.client() is not None


def test_the_customer_picks_at_checkout_and_for_a_top_up(reg: R.MemoryRegistry, client: TestClient):
    r = client.post("/billing/checkout", json={**CHECKOUT, "provider": "paypal"}, headers=H)
    assert r.status_code == 200 and "paypal" in r.json()["url"] and fakes.CALLS == []
    r = client.post("/billing/checkout", json={**CHECKOUT, "provider": "stripe"}, headers=H)
    assert r.status_code == 200 and "stripe" in r.json()["url"]
    assert "stripe" in client.post("/billing/checkout", json=CHECKOUT, headers=H).json()["url"]  # the first by default
    assert "stripe" in client.post("/billing/topup", headers=H).json()["url"]  # no body: older apps
    r = client.post("/billing/topup", json={"provider": "paypal"}, headers=H)
    assert r.status_code == 200 and len(_paypal_calls("/v2/checkout/orders")) == 1
    assert client.post("/billing/topup", json={"provider": "cheque"}, headers=H).status_code == 422
    # an abandoned Stripe checkout leaves a customer there, not a subscription: both can still be chosen
    acc = _account(client)
    assert acc["has_payment_account"] is True and acc["subscribed"] is False


async def test_a_discount_code_works_with_both_but_a_price_of_nothing_only_by_card(
    reg: R.MemoryRegistry, client: TestClient
):
    await reg.create_code({"code": "TENOFF", "kind": "percent", "value": 10})
    r = client.post("/billing/checkout", json={**CHECKOUT, "provider": "paypal", "promo_code": "TENOFF"}, headers=H)
    assert r.status_code == 200, r.text
    assert "at checkout" in client.post("/billing/redeem", json={"code": "TENOFF"}, headers=H).json()["message"]
    await reg.create_code({"code": "ALLOFF", "kind": "percent", "value": 100})
    r = client.post("/billing/checkout", json={**CHECKOUT, "provider": "paypal", "promo_code": "ALLOFF"}, headers=H)
    assert r.status_code == 400 and "pay by card" in r.json()["detail"]
    r = client.post("/billing/checkout", json={**CHECKOUT, "provider": "stripe", "promo_code": "TENOFF"}, headers=H)
    assert r.status_code == 200


def test_a_paypal_subscriber_stays_with_paypal(reg: R.MemoryRegistry, client: TestClient):
    client.post("/billing/checkout", json={**CHECKOUT, "provider": "stripe"}, headers=H)  # abandoned
    _paypal(client, reg, "WH-1", "ACTIVATED", "I-1")
    acc = _account(client)
    assert acc["payments_provider"] == "paypal" and acc["subscribed"] is True and acc["status"] == "active"
    fakes.CALLS.clear()
    assert "paypal" in client.post("/billing/portal", headers=H).json()["url"]
    r = client.post("/billing/change-plan", json={"plan_code": "ultimate", "interval": "month"}, headers=H)
    assert r.status_code == 200 and len(_paypal_calls("/v1/billing/subscriptions/I-1/revise")) == 1
    # an old Stripe invoice failing says nothing about a plan paid with PayPal
    customer = _acc(reg)["stripe_customer_id"]
    assert _stripe(client, "evt_f", "invoice.payment_failed", {"customer": customer})["handled"] is False
    assert _account(client)["status"] == "active"
    S.forget()
    assert client.post("/billing/cancel", headers=H).json()["ok"] is True
    assert len(_paypal_calls("/v1/billing/subscriptions/I-1/cancel")) == 1
    assert fakes.CALLS == []
    # the paid-for time runs on, and a late Stripe "deleted" for something else does not end it
    gone = _stripe_sub(_acc(reg), "canceled", "sub_old")
    assert _stripe(client, "evt_d", "customer.subscription.deleted", gone)["handled"] is False
    acc = _account(client)
    assert acc["status"] == "active" and acc["cancel_at_period_end"] is True and acc["subscribed"] is False


def test_a_stripe_subscriber_stays_with_stripe(reg: R.MemoryRegistry, client: TestClient):
    client.get("/account", headers=H)
    _stripe(client, "evt_1", "customer.subscription.created", _stripe_sub(_acc(reg)))
    acc = _account(client)
    assert acc["payments_provider"] == "stripe" and acc["subscribed"] is True
    fakes.PAYPAL_CALLS.clear()
    assert "stripe" in client.post("/billing/portal", headers=H).json()["url"]
    r = client.post("/billing/checkout", json={**CHECKOUT, "provider": "paypal"}, headers=H)
    assert r.status_code == 409  # one plan at a time
    assert client.post("/billing/cancel", headers=H).json()["account"]["cancel_at_period_end"] is True
    assert _stripe_calls("/v1/subscriptions/sub_1")[-1]["cancel_at_period_end"] == "true"
    assert fakes.PAYPAL_CALLS == []


def test_a_second_paypal_subscription_is_stopped_and_noted(reg: R.MemoryRegistry, client: TestClient):
    client.get("/account", headers=H)
    _stripe(client, "evt_1", "customer.subscription.created", _stripe_sub(_acc(reg)))
    assert _paypal(client, reg, "WH-2", "ACTIVATED", "I-2")["handled"] is False
    assert fakes.PAYPAL_STATE["subscriptions"]["I-2"]["status"] == "CANCELLED"
    assert _acc(reg)["stripe_subscription_id"] == "sub_1" and _account(client)["status"] == "active"
    note = reg.audit[-1]
    assert note["action"] == "duplicate_subscription" and note["detail"]["subscription"] == "I-2"
    # a late repeat for the one already stopped does nothing more
    _paypal(client, reg, "WH-3", "ACTIVATED", "I-2")
    assert len(_paypal_calls("/v1/billing/subscriptions/I-2/cancel")) == 1 and len(reg.audit) == 1


def test_a_second_stripe_subscription_is_stopped_and_noted(reg: R.MemoryRegistry, client: TestClient):
    client.get("/account", headers=H)
    _paypal(client, reg, "WH-1", "ACTIVATED", "I-1")
    acc = _acc(reg)
    done = {"mode": "subscription", "client_reference_id": acc["id"], "customer": "cus_1", "subscription": "sub_9"}
    assert _stripe(client, "evt_c", "checkout.session.completed", done)["handled"] is False
    assert _stripe_calls("/v1/subscriptions/sub_9")[-1]["cancel_at_period_end"] == "true"
    second = _stripe_sub(acc, "active", "sub_9")
    assert _stripe(client, "evt_s", "customer.subscription.updated", second)["handled"] is False
    assert _acc(reg)["stripe_subscription_id"] == "I-1" and reg.audit[-1]["detail"]["provider"] == "stripe"


def test_admin_actions_follow_the_subscription(reg: R.MemoryRegistry, client: TestClient):
    client.get("/account", headers=H)
    _paypal(client, reg, "WH-1", "ACTIVATED", "I-1")
    fakes.CALLS.clear()
    acc = _acc(reg)
    url = f"/admin/users/{acc['id']}"
    assert client.get(url, headers=A).status_code == 200
    r = client.post(f"{url}/actions", json={"action": "send_portal_link"}, headers=A)
    assert r.status_code == 200 and "paypal.com/myaccount/autopay" in r.json()["url"]
    assert client.post(f"{url}/actions", json={"action": "resume"}, headers=A).status_code == 409
    r = client.post(f"{url}/actions", json={"action": "cancel_at_period_end"}, headers=A)
    assert r.status_code == 200 and r.json()["account"]["cancel_at_period_end"] is True
    assert r.json()["account"]["status"] == "active" and r.json()["account"]["stripe_subscription_id"] is None
    assert fakes.PAYPAL_STATE["subscriptions"]["I-1"]["status"] == "CANCELLED" and fakes.CALLS == []
