"""Accountant partners: accountants an admin adds, who pass Accnomos on to their clients.

* **Codes** are ordinary promo codes with an `accountant_id`. Each accountant has one discount code (`accountants.code`,
  percent off the client's first 12 months) and any number of free-month codes for a plan the admin chose.
* **The link.** A client who uses one of them is linked to that accountant (`referrals`; one live link per account).
  While linked, checkout applies the accountant's discount without the code being typed again, also after a free
  period. The full price follows by itself (discounts.py); what to offer after the first year is still to be decided,
  and until then another code starts another discount. The client, the
  accountant or an admin can end the link. That stops the commission; a discount already on a subscription stays.
* **Commission** is `commission_percent` of each plan payment, ex VAT, made while the client is linked and the
  accountant is active: so nothing for a trial, a free period or a top-up. It is written when the provider says the
  payment went through (app/billing/webhooks.py), once per payment. A refund writes the matching negative line.
* **No money moves here.** An admin pays the accountant outside Accnomos and records the payout.

The accountant's own page (`/partner`, routes_partner.py) shows their clients' name, email, plan and standing, never
their books: books are shared separately by the client (app/accountant.py). The client is told so before linking.
"""

from __future__ import annotations

import logging
import re
import secrets
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from app.billing import discounts
from app.billing.registry import Registry, RegistryError, Row

log = logging.getLogger("accnomos.billing")

ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # no 0/O, 1/I/L: codes are read out over the phone
DISCOUNT_MONTHS = 12  # a rolling year from the client's first payment (the owner, 22 Dec 2026)
MAX_DISCOUNT = 90  # a plan at £0 is a free period, not a discount (PayPal refuses a £0 price)


def share(pence: int, part: int, whole: int = 100) -> int:
    """`pence` x part/whole, rounded half up to the penny."""
    return int((Decimal(pence) * part / whole).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def new_code(name: str, middle: str = "", length: int = 5) -> str:
    """`SMITH-7KQ4M`, `SMITH-FREE12-W3XHN7P`: the name for people, the random end so nobody guesses another's."""
    stem = re.sub(r"[^A-Z0-9]", "", name.upper())[:12] or "ACCOUNTANT"
    tail = "".join(secrets.choice(ALPHABET) for _ in range(length))
    return "-".join(p for p in (stem, middle, tail) if p)


def label(accountant: Row) -> str:
    firm = accountant.get("firm")
    return f"{accountant['name']}, {firm}" if firm else str(accountant["name"])


def linked_text(accountant: Row) -> str:
    """Said when a code has linked a client. The website asks before it uses the code; other apps may not."""
    return (
        f"{label(accountant)} is now your accountant here: they see your name, email, plan and what you pay for it, "
        "never your books. You can remove them under Plan & billing on our website"
    )


# --------------------------------------------------------------------------- #
# Linking a client
# --------------------------------------------------------------------------- #


async def owner_of(reg: Registry, code: Row | None) -> Row | None:
    """The accountant a promo code belongs to, or None for an ordinary code."""
    return await reg.get_accountant(code["accountant_id"]) if code and code.get("accountant_id") else None


async def link_problem(reg: Registry, acc: Row, accountant: Row) -> str | None:
    """Why `acc` can't become this accountant's client by using their code, or None."""
    if not accountant.get("active"):
        return "That code isn't valid"
    if acc.get("email") == accountant["email"] or (acc.get("auth_subject") or "") == accountant.get("auth_subject"):
        return "That is your own code: it is for your clients"
    live = await reg.live_referral(acc["id"])
    if live and live["accountant_id"] != accountant["id"]:
        return "You are already linked to another accountant: remove them first (Settings › Plan & billing)"
    if live is None and acc.get("status") in ("active", "past_due"):
        return "You already have a paid plan: contact us and we'll link your accountant to it"
    return None


async def link(reg: Registry, acc: Row, accountant: Row, code: str | None) -> None:
    """Start the link (nothing to do when it is already there)."""
    if await reg.live_referral(acc["id"]):
        return
    try:
        await reg.start_referral(acc["id"], accountant["id"], code)
    except RegistryError as exc:
        if exc.status != 409:  # 409: a second request got there first
            raise


async def accountant_of(reg: Registry, acc: Row) -> tuple[Row, Row] | None:
    """(link, accountant) for a client linked now."""
    live = await reg.live_referral(acc["id"])
    accountant = await reg.get_accountant(live["accountant_id"]) if live else None
    return (live, accountant) if live and accountant else None


async def standing_discount(reg: Registry, accountant: Row) -> Row | None:
    """The accountant's discount code while it can be used, whatever number of clients have used it."""
    row = await reg.get_code(accountant["code"]) if accountant.get("active") and accountant.get("code") else None
    return row if row and row.get("active") else None


async def discount_for(reg: Registry, acc: Row, accountant: Row | None = None) -> discounts.Discount | None:
    """The discount a linked client gets at checkout without typing a code: what is left of the one they have used,
    else the accountant's code of today. The first year does not start again when the accountant's code changes."""
    if accountant is None:
        found = await accountant_of(reg, acc)
        if found is None:
            return None
        accountant = found[1]
    at = datetime.now(UTC)
    for used in await reg.redemptions(acc["id"]):  # the latest first
        row = await reg.get_code(used["code"])
        if row and row.get("accountant_id") and row["kind"] == "percent":
            return await discounts.left(reg, acc, row, at)
    standing = await standing_discount(reg, accountant)
    return await discounts.left(reg, acc, standing, at) if standing else None


async def client_view(reg: Registry, acc: Row) -> dict[str, Any] | None:
    """`accountant` on GET /account."""
    try:
        found = await accountant_of(reg, acc)
        if found is None:
            return None
        live, accountant = found
        discount = await discount_for(reg, acc, accountant)
    except RegistryError:  # a side panel must not take the account page down
        log.warning("the client's accountant could not be read", exc_info=True)
        return None
    return {
        "name": accountant["name"],
        "firm": accountant.get("firm"),
        "since": live["started_at"],
        "discount_percent": int(discount.row["value"]) if discount else None,
        "discount_months": discount.months if discount else None,
    }


# --------------------------------------------------------------------------- #
# Commission
# --------------------------------------------------------------------------- #


async def record_payment(reg: Registry, acc: Row, ref: str, *, gross: int, net: int, plan: str | None) -> bool:
    """One plan payment went through: the accountant's share, if the client has one now."""
    if net <= 0:
        return False
    found = await accountant_of(reg, acc)
    if found is None or not found[1].get("active"):
        return False
    accountant = found[1]
    percent = int(accountant["commission_percent"])
    amount = share(net, percent)
    if amount <= 0:
        return False
    return await reg.add_commission(
        {
            "accountant_id": accountant["id"],
            "account_id": acc["id"],
            "kind": "payment",
            "source_ref": ref,
            "payment_ref": ref,
            "gross_pence": gross,
            "net_pence": net,
            "percent": percent,
            "amount_pence": amount,
            "plan_code": plan,
        }
    )


async def record_refund(
    reg: Registry, payment_ref: str, refund_ref: str, *, refunded: int, of: int | None = None, total: bool = False
) -> bool:
    """Take back the share of a payment that was refunded. `refunded` out of `of` (default: what the client paid);
    `total` when `refunded` is everything refunded so far (Stripe), not just this refund (PayPal)."""
    lines = await reg.commissions_for(payment_ref)
    paid = next((c for c in lines if c["kind"] == "payment"), None)
    whole = of or (int(paid["gross_pence"]) if paid else 0)
    if paid is None or whole <= 0 or refunded <= 0:
        return False
    back = -sum(int(c["amount_pence"]) for c in lines if c["kind"] == "refund")
    earned = int(paid["amount_pence"])
    want = share(earned, min(refunded, whole), whole)
    amount = min(want if not total else want - back, earned - back)
    if amount <= 0:
        return False
    return await reg.add_commission(
        {
            "accountant_id": paid["accountant_id"],
            "account_id": paid.get("account_id"),
            "kind": "refund",
            "source_ref": refund_ref,
            "payment_ref": payment_ref,
            "gross_pence": -min(refunded, whole),
            "net_pence": -share(int(paid["net_pence"]), amount, earned),
            "percent": paid["percent"],
            "amount_pence": -amount,
            "plan_code": paid.get("plan_code"),
        }
    )


# --------------------------------------------------------------------------- #
# What the admin and the accountant see
# --------------------------------------------------------------------------- #

NO_STATS = {"linked": 0, "paying": 0, "trialing": 0, "free": 0, "owed_pence": 0, "paid_pence": 0}


def with_stats(accountant: Row, stats: dict[str, Row]) -> Row:
    mine = stats.get(accountant["id"]) or {}
    return {**accountant, **{k: int(mine.get(k) or 0) for k in NO_STATS}}


def code_view(row: Row) -> dict[str, Any]:
    keys = ("code", "kind", "value", "plan_codes", "max_redemptions", "redeemed_count", "expires_at", "active")
    return {k: row.get(k) for k in keys}


async def detail(reg: Registry, accountant: Row) -> dict[str, Any]:
    """Codes, clients (those linked now first), the latest commission lines and the payouts."""
    links = await reg.referrals(accountant["id"])
    lines = await reg.commissions(accountant["id"])
    ids = [r["account_id"] for r in links] + [c["account_id"] for c in lines if c.get("account_id")]
    accounts = await reg.accounts_by_id(ids)
    clients: list[dict[str, Any]] = []
    seen: set[str] = set()
    for r in sorted(links, key=lambda r: r["ended_at"] is not None):
        acc = accounts.get(r["account_id"])
        if acc is None or acc["id"] in seen:
            continue
        seen.add(acc["id"])
        ended = isinstance(r.get("ended_at"), datetime)
        clients.append(
            {
                "account_id": acc["id"],
                # once the link has ended the client's standing is no longer this accountant's to see
                "email": acc.get("email"),
                "display_name": acc.get("display_name"),
                "plan_code": None if ended else acc.get("plan_code"),
                "status": None if ended else acc.get("status"),
                "billing_interval": None if ended else acc.get("billing_interval"),
                "free_until": None if ended or acc.get("status") != "comped" else acc.get("comp_until"),
                "since": r["started_at"],
                "ended_at": r.get("ended_at"),
            }
        )
    return {
        "codes": [code_view(c) for c in await reg.accountant_codes(accountant["id"])],
        "clients": clients,
        "commissions": [
            {
                "id": c["id"],
                "at": c["created_at"],
                "client": (accounts.get(c.get("account_id") or "") or {}).get("email"),
                "kind": c["kind"],
                "net_pence": c["net_pence"],
                "percent": c["percent"],
                "amount_pence": c["amount_pence"],
                "plan_code": c.get("plan_code"),
                "note": c.get("note"),
                "paid_out": c.get("payout_id") is not None,
            }
            for c in lines
        ],
        "payouts": [
            {k: p.get(k) for k in ("id", "paid_at", "amount_pence", "reference")}
            for p in await reg.payouts(accountant["id"])
        ],
    }
