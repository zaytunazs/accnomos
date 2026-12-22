"""How long a percent or fixed code comes off a subscription, and how each provider is told.

A code is for every payment (`forever`), for `duration_months` from the client's first payment (an accountant's code:
12, a rolling year), or, with neither, for the first payment. When that time is over the provider takes the full price
by itself. Someone who cancels and subscribes again with the same code gets what is left of its time, not a new start.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from app.billing.paypal_api import Price
from app.billing.registry import Registry, Row, add_months


def off(pence: int, row: Row) -> int:
    """A price with a percent or fixed code taken off."""
    from app.billing.partners import share

    return max(pence - (share(pence, int(row["value"])) if row["kind"] == "percent" else int(row["value"])), 0)


@dataclass(frozen=True)
class Discount:
    row: Row
    months: int | None  # from the first payment; None: every payment

    @property
    def whole(self) -> bool:
        """Nothing of its time has been used."""
        return self.months is None or self.months == full_months(self.row)


def full_months(row: Row) -> int | None:
    return None if row.get("forever") else int(row.get("duration_months") or 1)


def months_between(start: datetime, end: datetime) -> int:
    """How many monthly payments, the first at `start`, fall before `end`."""
    n = 0
    while add_months(start, n) < end:
        n += 1
    return n


async def left(reg: Registry, acc: Row, row: Row, at: datetime, began: datetime | None = None) -> Discount | None:
    """What this account still has of a code, for payments from `at` on; None when its time is over. Its time began
    when the code was first used at checkout, or when the free trial ended if that was later. `began`: the start to
    assume when that use was not recorded."""
    months = full_months(row)
    if months is None:
        return Discount(row, None)
    used = [r["redeemed_at"] for r in await reg.redemptions(acc["id"]) if r["code"] == row["code"]]
    first = min(used) if used else began
    if first is None:
        return Discount(row, months)
    trial = acc.get("trial_ends_at")
    first = max(first, trial) if isinstance(trial, datetime) else first
    if first >= at:
        return Discount(row, months)
    remaining = months_between(at, add_months(first, months)) if months > 1 else 0
    return Discount(row, remaining) if remaining else None


def paypal_price(plan: Row, interval: str, discount: Discount | None) -> Price | None:
    """The subscription's own price at PayPal, or None for the plan's. A yearly payment inside the time is discounted
    whole, as Stripe does. ValueError when nothing would be left to pay: PayPal has no £0 price."""
    if discount is None:
        return None
    full = int(plan[f"price_{interval}_pence"])
    pence = off(full, discount.row)
    if pence <= 0:
        raise ValueError("PayPal cannot take a price of nothing")
    if discount.months is None:
        return Price(pence)
    return Price(pence, discount.months if interval == "month" else -(-discount.months // 12), full)


def stripe_months(discount: Discount, at: datetime, first_payment: datetime | None) -> int | None:
    """The length a Stripe coupon needs, or None when the code's own coupon will do. Stripe counts a coupon's months
    from the day of checkout (https://docs.stripe.com/billing/subscriptions/coupons#coupon-duration), so the rest of a
    free trial is added: the fewest months that still cover the last discounted payment."""
    if discount.months is None or (first_payment is None and discount.whole):
        return None
    last = add_months(first_payment or at, discount.months - 1)
    n = 1
    while add_months(at, n) <= last:
        n += 1
    return n
