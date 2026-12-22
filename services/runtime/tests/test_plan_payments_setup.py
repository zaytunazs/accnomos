"""Plan payments with their own live keys (PLANS_…), and tools/plan_payments_setup.py, which makes the prices, plans,
webhooks and portal settings in Stripe and PayPal and saves their ids. Fakes only."""

from __future__ import annotations

import importlib.util
import os
from pathlib import Path

import pytest

from app.billing import fakes, payments, paypal_api, stripe_api
from app.billing import registry as R

LIVE_STRIPE = "sk_live_plans"
SHARED = {
    "STRIPE_SECRET_KEY": "sk_test_shared",
    "PAYPAL_CLIENT_ID": "sandbox-client",
    "PAYPAL_CLIENT_SECRET": "sandbox-secret",
    "PAYMENTS_PROVIDER": "stripe,paypal",
}
OWN = {
    "PLANS_STRIPE_SECRET_KEY": LIVE_STRIPE,
    "PLANS_PAYPAL_CLIENT_ID": "live-client",
    "PLANS_PAYPAL_CLIENT_SECRET": "live-secret",
    "PLANS_PAYPAL_BASE": paypal_api.LIVE,
}


def _tool():
    path = Path(__file__).resolve().parents[3] / "tools" / "plan_payments_setup.py"
    spec = importlib.util.spec_from_file_location("plan_payments_setup", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


tool = _tool()


@pytest.fixture
def reg(monkeypatch: pytest.MonkeyPatch):
    for k in list(os.environ):
        if k.startswith(("STRIPE_", "PAYPAL_", "PLANS_", "PAYMENTS_")):
            monkeypatch.delenv(k)
    for k, v in {**SHARED, "PAYMENTS_LIVE": ""}.items():
        monkeypatch.setenv(k, v)
    r = R.MemoryRegistry()
    R.install(r)
    fakes.reset()
    fakes.paypal_reset()
    fakes.install()
    fakes.paypal_install()
    yield r
    R.install(None)
    stripe_api.TRANSPORT = paypal_api.TRANSPORT = None


@pytest.fixture
def env(tmp_path: Path) -> Path:
    path = tmp_path / ".env"
    path.write_text("A=1\nSTRIPE_WEBHOOK_SECRET=\nPAYPAL_PLAN_STARTER_MONTH=P-OLD\nB=2")
    return path


def _values(path: Path) -> dict[str, str]:
    return dict(line.split("=", 1) for line in path.read_text().splitlines())


def _load(monkeypatch: pytest.MonkeyPatch, path: Path) -> None:
    for k, v in _values(path).items():
        monkeypatch.setenv(k, v)


def test_the_plans_own_keys_are_used_only_when_payments_are_live(reg, monkeypatch: pytest.MonkeyPatch):
    for k, v in OWN.items():
        monkeypatch.setenv(k, v)
    assert stripe_api.settings().secret_key == "sk_test_shared"
    assert paypal_api.settings().sandbox and paypal_api.settings().client_id == "sandbox-client"
    monkeypatch.setenv("PAYMENTS_LIVE", "1")
    assert stripe_api.settings().secret_key == LIVE_STRIPE
    live = paypal_api.settings()
    assert (live.client_id, live.client_secret, live.base) == ("live-client", "live-secret", paypal_api.LIVE)
    assert payments.offered() == ("stripe", "paypal")


def test_a_half_set_paypal_pair_never_mixes_with_the_shared_one(reg, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("PAYMENTS_LIVE", "1")
    monkeypatch.setenv("PLANS_PAYPAL_CLIENT_ID", "live-client")
    cfg = paypal_api.settings()
    assert cfg.client_secret == "" and not cfg.configured


def test_setup_saves_every_id_and_prints_no_secret(reg, env: Path, capsys: pytest.CaptureFixture[str]):
    assert tool.main(["stripe", "paypal", "--write", str(env)]) == 0
    got = _values(env)
    assert got["A"] == "1" and got["B"] == "2"
    assert got["STRIPE_WEBHOOK_SECRET"].startswith("whsec_") and got["STRIPE_PORTAL_CONFIG"].startswith("bpc_")
    assert got["PAYPAL_WEBHOOK_ID"].startswith("WH-") and got["PAYPAL_PRODUCT_ID"].startswith("PROD-")
    assert len({v for k, v in got.items() if k.startswith("PAYPAL_PLAN_") and v.startswith("P-FAKE")}) == 12
    assert env.stat().st_mode & 0o777 == 0o600
    assert "whsec_" not in "".join(capsys.readouterr())
    assert all(p["stripe_price_month"] and p["stripe_price_year"] for p in reg.plans.values())
    portal = next(f for m, p, f in fakes.CALLS if p == "/v1/billing_portal/configurations")
    assert portal["features[subscription_cancel][mode]"] == "at_period_end"
    assert {f"features[subscription_update][products][{i}][product]" for i in range(3)} <= set(portal)
    hook = next(b for m, p, b in fakes.PAYPAL_CALLS if m == "POST" and p == "/v1/notifications/webhooks")
    assert hook["url"] == "https://api.accnomos.com/billing/paypal/webhook"
    assert {"name": "BILLING.SUBSCRIPTION.PAYMENT.FAILED"} in hook["event_types"]


def test_running_it_again_makes_nothing_new(reg, env: Path, monkeypatch: pytest.MonkeyPatch):
    assert tool.main(["stripe", "paypal", "--write", str(env)]) == 0
    first = _values(env)
    _load(monkeypatch, env)
    fakes.CALLS.clear()
    fakes.PAYPAL_CALLS.clear()
    assert tool.main(["stripe", "paypal", "--write", str(env)]) == 0
    assert _values(env) == first
    assert [p for m, p, _ in fakes.CALLS if m == "POST"] == [
        f"/v1/billing_portal/configurations/{first['STRIPE_PORTAL_CONFIG']}"
    ]
    assert {p for m, p, _ in fakes.PAYPAL_CALLS if m == "POST"} <= {"/v1/oauth2/token"}


def test_a_lost_webhook_secret_needs_a_new_webhook(reg, env: Path, capsys: pytest.CaptureFixture[str]):
    assert tool.main(["stripe", "--write", str(env)]) == 0
    before = env.read_text()
    assert tool.main(["stripe", "--write", str(env)]) == 1  # this process has no STRIPE_WEBHOOK_SECRET
    assert "--new-webhook" in capsys.readouterr().err and env.read_text() == before
    assert tool.main(["stripe", "--write", str(env), "--new-webhook"]) == 0
    assert len(fakes.STATE["webhooks"]) == 1


def test_prices_made_with_the_other_key_are_made_again(reg, env: Path):
    reg.plans["starter"]["stripe_price_month"] = "price_other_mode"
    assert tool.main(["stripe", "--write", str(env)]) == 0
    assert reg.plans["starter"]["stripe_price_month"].startswith("price_fake")


def test_live_needs_the_plans_own_live_keys(reg, env: Path, monkeypatch: pytest.MonkeyPatch):
    before = env.read_text()
    assert tool.main(["stripe", "paypal", "--write", str(env), "--live"]) == 1
    assert env.read_text() == before and not fakes.CALLS and not fakes.PAYPAL_CALLS
    for k, v in OWN.items():
        monkeypatch.setenv(k, v)
    assert tool.main(["stripe", "paypal", "--write", str(env), "--live"]) == 0
