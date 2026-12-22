"""Sandbox connections are for the demo, not for a customer's own books (app/sandbox_services.py)."""

from __future__ import annotations

import pytest
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route
from starlette.testclient import TestClient

from app import bank_feeds, ebay_sync, online_fakes, online_payments
from app.sandbox_services import NOT_AVAILABLE, SandboxServicesMiddleware

OWN = {"X-Graph-Token": "tok"}
DEMO = {"X-Graph-Token": "tok", "X-Demo-Session": "d1"}


async def _state(_: Request) -> JSONResponse:
    return JSONResponse(
        {
            "paypal": online_payments.paypal_config()[1],
            "bank": bank_feeds.config()[2],
            "ebay": ebay_sync.config()[2],
        }
    )


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    for k in ("ACCNOMOS_TEST_MODE", "PAYMENTS_LIVE", "PAYPAL_BASE", "PAYPAL_DIRECT", "TRUELAYER_ENV", "EBAY_ENV"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("TEST_CONNECTIONS", "demo")
    monkeypatch.setenv("PAYPAL_CLIENT_ID", online_fakes.PAYPAL_CLIENT[0])
    monkeypatch.setenv("PAYPAL_CLIENT_SECRET", online_fakes.PAYPAL_CLIENT[1])
    monkeypatch.setenv("PAYPAL_PARTNER_MERCHANT_ID", online_fakes.PAYPAL_PARTNER)
    monkeypatch.setenv("PAYPAL_PARTNER_ATTRIBUTION_ID", "ACCNOMOS_FAKE_BN")
    monkeypatch.setenv("PAYPAL_RETURN_URL", "https://api.example/payments/online/paypal/callback")
    for k in ("TRUELAYER_CLIENT_ID", "TRUELAYER_CLIENT_SECRET", "BANKFEEDS_REDIRECT_URI"):
        monkeypatch.setenv(k, "x")
    for k in ("EBAY_CLIENT_ID", "EBAY_CLIENT_SECRET", "EBAY_RUNAME"):
        monkeypatch.setenv(k, "x")
    for k in ("BANKFEEDS_TOKEN_KEY", "EBAY_TOKEN_KEY"):
        monkeypatch.setenv(k, "QUFBQUFBQUFBQUFBQUFBQUFBQUFBQUFBQUFBQUFBQUE=")
    app = Starlette(routes=[Route("/", _state)])
    app.add_middleware(SandboxServicesMiddleware)
    return TestClient(app)


def test_a_customers_own_books_are_not_offered_the_sandboxes(client: TestClient) -> None:
    assert client.get("/", headers=OWN).json() == {k: NOT_AVAILABLE[k] for k in ("paypal", "bank", "ebay")}


def test_the_demo_and_callbacks_keep_them(client: TestClient) -> None:
    for headers in (DEMO, {}):
        assert client.get("/", headers=headers).json() == {"paypal": None, "bank": None, "ebay": None}


@pytest.mark.parametrize("value", ["", "all"])
def test_a_development_server_offers_them_to_everyone(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, value: str
) -> None:
    monkeypatch.setenv("TEST_CONNECTIONS", value)
    assert client.get("/", headers=OWN).json()["paypal"] is None


def test_live_credentials_are_never_refused(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PAYPAL_BASE", "https://api-m.paypal.com")
    monkeypatch.setenv("PAYMENTS_LIVE", "1")
    monkeypatch.setenv("TRUELAYER_ENV", "live")
    monkeypatch.setenv("BANKFEEDS_LIVE", "1")
    monkeypatch.setenv("EBAY_ENV", "production")
    assert client.get("/", headers=OWN).json() == {"paypal": None, "bank": None, "ebay": None}
