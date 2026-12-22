"""Which payment providers take money for Accnomos plans: `PAYMENTS_PROVIDER`, a comma-separated list of `stripe` and
`paypal` in the order they are offered (`stripe,paypal`: both, the owner's choice, 22 Dec 2026), or `none` (the
default).

With both, the customer picks one at checkout (`provider` on POST /billing/checkout and /billing/topup), and from then
on their subscription's own provider handles changes, cancelling and its self-service page. Which one that is needs no
extra column: PayPal subscription ids start `I-`, Stripe's `sub_` (`of_subscription`). Take a provider out of the list
only when nobody still subscribes through it: its client goes with it, so those customers could not cancel here.

With `none` the plans, the free trial and promo codes (free months) all work, and nothing can be bought: checkout,
the billing portal and top-ups answer 503, and `GET /account` reports `payments_provider: "none"` so the apps show no
buy buttons and no provider's name. A provider is a module next to `stripe_api.py` (checkout for a plan and a top-up,
a self-service portal or its equivalent, a verified webhook): `stripe_api.py` and `paypal_api.py`. The routes pick the
client with `routes.provider_or_503()`.

Not the same as the invoice payment links (app/online_payments.py), which pay the user's own Stripe or PayPal.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from typing import Any, Literal

Paid = Literal["stripe", "paypal"]
Provider = Literal["none", "stripe", "paypal"]
PAID: tuple[Paid, ...] = ("stripe", "paypal")


def providers() -> tuple[Paid, ...]:
    """The configured providers in order; anything unknown is left out, so a typo never opens payments by accident."""
    names = [v.strip().lower() for v in os.getenv("PAYMENTS_PROVIDER", "").split(",")]
    return tuple(p for p in dict.fromkeys(names) if p in PAID)  # type: ignore[misc]


def taking_payments() -> bool:
    return bool(providers())


def offered() -> tuple[Paid, ...]:
    """What a customer can choose now: the configured providers that also have their keys. With none ready, the
    configured ones, so the apps still show payments and the server says what is missing."""
    from app.billing import paypal_api, stripe_api

    ready = {"stripe": stripe_api.client, "paypal": paypal_api.client}
    return tuple(p for p in providers() if ready[p]() is not None) or providers()


def of_subscription(sub_id: Any) -> Paid | None:
    """The provider a subscription id belongs to, or None without one."""
    if not sub_id:
        return None
    return "paypal" if str(sub_id).startswith("I-") else "stripe"


def for_account(acc: Mapping[str, Any]) -> Provider:
    """Who handles this account's billing: its subscription's provider; else Stripe when it has a customer (invoices,
    a saved card) there; else the first one offered."""
    if not taking_payments():
        return "none"
    if current := of_subscription(acc.get("stripe_subscription_id")):
        return current
    choices = offered()
    return "stripe" if acc.get("stripe_customer_id") and "stripe" in choices else choices[0]
