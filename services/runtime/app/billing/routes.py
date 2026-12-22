"""Plans, the customer's account and billing (docs/billing/PLANS_AND_CONTRACT.md, "API").

GET  /plans                    public
GET  /account                  the caller's account, usage and limits (registers it on the first call)
PATCH /account                 {analytics_opt_out}: Settings › Privacy
POST /billing/checkout         {plan_code, interval, promo_code?, provider?} -> {url} (PayPal or Stripe Checkout)
POST /billing/portal           -> {url} (PayPal's automatic payments page, or the Stripe Customer Portal)
POST /billing/change-plan      {plan_code, interval} -> {url} (PayPal approves the revision; Stripe: the portal)
POST /billing/cancel           -> {ok, message, account} (paid-for time is kept until the period ends)
POST /billing/redeem           {code} -> {ok, message, account}
POST /billing/topup            {provider?} -> {url} (100 documents, £3 ex VAT: a PayPal order, or Stripe Checkout)
POST /billing/paypal/webhook   PayPal only (verified with PayPal, PAYPAL_WEBHOOK_ID)
POST /billing/stripe/webhook   Stripe only (signature checked)

The providers are PAYMENTS_PROVIDER (app/billing/payments.py): the customer picks one for a checkout or a top-up, and a
subscription stays with its own. `provider_or_503()` gives the client.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from app import accounts, identity
from app.billing import discounts, partners, payments, paypal_api, stripe_api
from app.billing import plans as P
from app.billing import registry as R
from app.billing import service as S
from app.billing.registry import Registry, Row, add_months
from app.validation import StrictBody

log = logging.getLogger("accnomos.billing")
router = APIRouter(tags=["billing"])

CODE_RE = re.compile(r"^[A-Z0-9_-]{3,40}$")


def require_registry() -> Registry:
    reg = R.registry()
    if reg is None:
        raise HTTPException(503, "Billing is not configured on this server")
    return reg


async def caller_account(request: Request) -> Row:
    """The verified caller's account (registered on first sight)."""
    kind = accounts.kind_of(request)
    me = await identity.signed_in_identity(request)  # 401 first, whatever else is set up
    return await S.ensure_account(require_registry(), S.who_from(me, kind))


async def maybe_account(request: Request) -> Row | None:
    """Dependency: 401 without a verified sign-in; the account when billing is configured, else None."""
    kind = accounts.kind_of(request)
    me = await identity.signed_in_identity(request)
    reg = R.registry()
    return await S.ensure_account(reg, S.who_from(me, kind)) if reg is not None else None


Account = Annotated[Row, Depends(caller_account)]


def normalise_code(raw: str) -> str:
    code = raw.strip().upper()
    if not CODE_RE.fullmatch(code):
        raise HTTPException(400, "That code isn't valid")
    return code


def code_problem(row: Row | None, plan_code: str | None, at: datetime) -> str | None:
    """Why a promo code cannot be used now (for this plan), or None."""
    if row is None or not row.get("active"):
        return "That code isn't valid"
    expires = row.get("expires_at")
    if isinstance(expires, datetime) and expires <= at:
        return "That code has expired"
    cap = row.get("max_redemptions")
    if cap is not None and int(row.get("redeemed_count") or 0) >= int(cap):
        return "That code has been used up"
    allowed = row.get("plan_codes")
    if plan_code and allowed and plan_code not in allowed:
        names = " or ".join(p.capitalize() for p in allowed)
        return f"That code is for the {names} plan only"
    return None


Provider = stripe_api.StripeBilling | paypal_api.PayPalBilling


def provider_or_503(acc: Mapping[str, Any], wanted: payments.Paid | None = None) -> Provider:
    """The client of the provider the customer asked for, else of the one that handles this account
    (payments.for_account); a 503 with a neutral sentence when nothing can be bought here."""
    if not payments.taking_payments():
        raise HTTPException(
            503, "Paid plans can't be bought on this server. Your free trial and promo codes work as usual."
        )
    if wanted is not None and wanted not in payments.offered():
        raise HTTPException(400, "That way to pay isn't available here: choose another")
    name = wanted or payments.for_account(acc)
    client: Provider | None = paypal_api.client() if name == "paypal" else stripe_api.client()
    if client is None:
        raise HTTPException(503, "Payments are not set up on this server")
    return client


async def ensure_customer(reg: Registry, stripe: stripe_api.StripeBilling, acc: Row) -> str:
    if acc.get("stripe_customer_id"):
        return str(acc["stripe_customer_id"])
    customer = await stripe.create_customer(acc["id"], acc["email"], acc.get("display_name"))
    await reg.update_account(acc["id"], {"stripe_customer_id": customer})
    S.forget(acc)
    return customer


async def coupon_for(reg: Registry, stripe: stripe_api.StripeBilling, row: Row, months: int | None = None) -> str:
    """The Stripe coupon behind a percent/fixed code, created on first use when the admin made the code while Stripe
    was not configured. `months`: one that lasts so long instead of the code's own time (discounts.stripe_months)."""
    if months and months != row.get("duration_months"):
        return await stripe.coupon_lasting(row["code"], row["kind"], int(row["value"]), months)
    if row.get("stripe_coupon_id"):
        return str(row["stripe_coupon_id"])
    coupon = await stripe.create_coupon(
        code=row["code"],
        kind=row["kind"],
        value=int(row["value"]),
        duration_months=row.get("duration_months"),
        forever=bool(row.get("forever")),
    )
    await reg.update_code(row["code"], {"stripe_coupon_id": coupon})
    return coupon


def _stripe_http(exc: stripe_api.StripeError) -> HTTPException:
    return HTTPException(502, f"Stripe refused: {exc.message}" if exc.status else "Stripe could not be reached")


def _paypal_http(exc: paypal_api.PayPalError) -> HTTPException:
    return HTTPException(502, f"PayPal refused: {exc.message}" if exc.status else "PayPal could not be reached")


def _approve_url(out: dict[str, Any]) -> str:
    url = paypal_api.link(out, "approve", "payer-action")
    if not url:
        raise HTTPException(502, "PayPal did not give an approval link")
    return url


# --------------------------------------------------------------------------- #
# Public
# --------------------------------------------------------------------------- #


class PlanOut(BaseModel):
    code: str
    name: str
    price_month_pence: int
    price_year_pence: int
    limits: dict[str, Any]


@router.get("/plans", response_model=list[PlanOut])
async def list_plans() -> list[PlanOut]:
    reg = R.registry()
    rows = list((await S.plans_by_code(reg)).values()) if reg is not None else P.DEFAULT_PLANS
    return [
        PlanOut(**{k: p[k] for k in PlanOut.model_fields})
        for p in sorted(rows, key=lambda p: p.get("sort", 0))
        if p.get("active", True)
    ]


# --------------------------------------------------------------------------- #
# Customer
# --------------------------------------------------------------------------- #


async def read_gauges(request: Request) -> dict[str, int | None]:
    """Bank feeds, marketplaces and Autopilot rules from the caller's books (None each when unreadable)."""
    from app.billing import gauges
    from app.routes_books import get_books

    try:
        async for books in get_books(request):
            return await gauges.read_all(books)
    except Exception:  # noqa: BLE001  the books could not be opened: the panel shows "?"
        log.info("gauges not read", exc_info=True)
    return {"bank_feeds": None, "marketplaces": None, "autopilot_rules": None, "users": 1}


@router.get("/account")
async def get_account(request: Request, gauges: bool = True) -> dict[str, Any]:
    reg = R.registry()
    if reg is None:
        await identity.signed_in_identity(request)  # still signed-in only
        return S.not_configured_view()
    acc = await caller_account(request)
    counts = await read_gauges(request) if gauges else {}
    return await S.account_view(reg, acc, S.own_ai(request.headers), counts)


class AccountPatch(StrictBody):
    analytics_opt_out: bool | None = None


@router.patch("/account")
async def patch_account(body: AccountPatch, request: Request, acc: Account) -> dict[str, Any]:
    reg = require_registry()
    patch = body.model_dump(exclude_none=True)
    if patch:
        acc = await reg.update_account(acc["id"], patch) or acc
        S.forget(acc)
    return await S.account_view(reg, acc, S.own_ai(request.headers), await read_gauges(request))


class CheckoutIn(StrictBody):
    plan_code: Literal["starter", "comprehensive", "ultimate"]
    interval: Literal["month", "year"]
    promo_code: str | None = Field(default=None, max_length=40)
    provider: payments.Paid | None = None  # with more than one offered: the customer's choice (default: the first)


class UrlOut(BaseModel):
    url: str


def trial_end_for(acc: Row, at: datetime) -> int | None:
    """Carry the rest of our 90-day trial (or a comp, or time already paid for before a cancel) into the new
    subscription, so nothing is charged before it ends: Stripe's trial end, PayPal's `start_time`. Stripe wants a
    trial end at least 48 hours away; the same margin is used for PayPal."""
    if acc.get("stripe_subscription_id"):
        return None
    ends = acc.get("trial_ends_at") if acc.get("status") == "trialing" else None
    if acc.get("status") == "comped":
        ends = acc.get("comp_until")
    if acc.get("status") in ("active", "past_due") and acc.get("cancel_at_period_end"):
        ends = acc.get("current_period_end")
    if isinstance(ends, datetime) and ends > at + timedelta(hours=48):
        return int(ends.timestamp())
    return None


@router.post("/billing/checkout", response_model=UrlOut)
async def checkout(body: CheckoutIn, acc: Account) -> UrlOut:
    reg = require_registry()
    missed = acc if _missed_paypal_payment(acc) else None  # a new subscription is how they pay: it takes over
    if acc.get("stripe_subscription_id") and acc.get("status") in ("active", "past_due", "trialing") and not missed:
        raise HTTPException(409, "You already have a subscription: use Change plan or Manage billing instead")
    provider = provider_or_503(acc, body.provider)
    plan = (await S.plans_by_code(reg)).get(body.plan_code)
    if plan is None or not plan.get("active", True):
        raise HTTPException(400, "That plan is not available")
    discount: discounts.Discount | None = None
    if body.promo_code:
        row = await reg.get_code(normalise_code(body.promo_code))
        if problem := code_problem(row, body.plan_code, S.now()):
            raise HTTPException(400, problem)
        assert row is not None
        if row["kind"] == "free_months":
            raise HTTPException(400, "That code gives free months: redeem it under Billing instead")
        discount = await discounts.left(reg, acc, row, S.now())
        if discount is None:
            raise HTTPException(400, "You have already used that code")
        if isinstance(provider, paypal_api.PayPalBilling):
            _paypal_price(plan, body.interval, discount)  # refused before the client is linked
        if accountant := await partners.owner_of(reg, row):
            if problem := await partners.link_problem(reg, acc, accountant):
                raise HTTPException(400, problem)
            await partners.link(reg, acc, accountant, row["code"])
    else:
        discount = await partners.discount_for(reg, acc)
    if isinstance(provider, paypal_api.PayPalBilling):
        url = await _paypal_checkout(provider, acc, plan, body, discount)
    else:
        url = await _stripe_checkout(reg, provider, acc, plan, body, discount)
    if missed:
        await _drop_missed(reg, missed)
    await S.emit(reg, acc, "checkout_started", {"plan": body.plan_code, "interval": body.interval})
    return UrlOut(url=url)


def _missed_paypal_payment(acc: Row) -> bool:
    return acc.get("status") == "past_due" and payments.of_subscription(acc.get("stripe_subscription_id")) == "paypal"


async def _drop_missed(reg: Registry, acc: Row) -> None:
    """End the PayPal subscription whose payment failed, now that the customer is starting a new one. PayPal gives a
    buyer no way to settle a suspended one, and two must not run side by side. The 30 days are not started again."""
    old = paypal_api.client()
    if old is not None:
        try:
            await old.cancel(str(acc["stripe_subscription_id"]), "Replaced after a missed payment")
        except paypal_api.PayPalError as exc:
            if exc.issue != "SUBSCRIPTION_STATUS_INVALID":  # already ended there
                raise _paypal_http(exc) from exc
    patch = {"stripe_subscription_id": None, "status": "cancelled", "cancel_at_period_end": False}
    await reg.update_account(acc["id"], patch)
    S.forget(acc)


def _paypal_price(plan: Row, interval: str, discount: discounts.Discount | None) -> tuple[str, paypal_api.Price | None]:
    """(PayPal plan id, the subscription's own price) for a plan with a discount."""
    try:
        price = discounts.paypal_price(plan, interval, discount)
    except ValueError as exc:
        how = "pay by card to use it" if "stripe" in payments.offered() else "contact us and we'll apply it for you"
        raise HTTPException(400, f"That code can't be used with PayPal: {how}") from exc
    plan_id = paypal_api.env_plan(plan["code"], interval, intro=bool(price and price.intro_payments))
    if not plan_id:
        raise HTTPException(503, "Prices are not set up in PayPal yet")
    return plan_id, price


async def _paypal_checkout(
    paypal: paypal_api.PayPalBilling, acc: Row, plan: Row, body: CheckoutIn, discount: discounts.Discount | None
) -> str:
    plan_id, price = _paypal_price(plan, body.interval, discount)
    try:
        out = await paypal.create_subscription(
            plan_id=plan_id,
            account_id=acc["id"],
            email=acc.get("email"),
            start=trial_end_for(acc, S.now()),
            code=discount.row["code"] if discount else None,
            price=price,
        )
    except paypal_api.PayPalError as exc:
        raise _paypal_http(exc) from exc
    return _approve_url(out)


async def _stripe_checkout(
    reg: Registry,
    stripe: stripe_api.StripeBilling,
    acc: Row,
    plan: Row,
    body: CheckoutIn,
    discount: discounts.Discount | None,
) -> str:
    price = stripe_api.env_price(body.plan_code, body.interval) or plan.get(f"stripe_price_{body.interval}")
    if not price:
        raise HTTPException(503, "Prices are not set up in Stripe yet")
    at = S.now()
    trial_end = trial_end_for(acc, at)
    coupon = None
    try:
        if discount:
            first = datetime.fromtimestamp(trial_end, UTC) if trial_end else None
            coupon = await coupon_for(reg, stripe, discount.row, discounts.stripe_months(discount, at, first))
        customer = await ensure_customer(reg, stripe, acc)
        session = await stripe.checkout_subscription(
            customer=customer,
            account_id=acc["id"],
            price=str(price),
            plan_code=body.plan_code,
            interval=body.interval,
            trial_end=trial_end,
            coupon=coupon,
            promo_code=discount.row["code"] if discount else None,
        )
    except stripe_api.StripeError as exc:
        raise _stripe_http(exc) from exc
    return str(session["url"])


@router.post("/billing/portal", response_model=UrlOut)
async def portal(acc: Account) -> UrlOut:
    provider = provider_or_503(acc)
    if isinstance(provider, paypal_api.PayPalBilling):
        if not acc.get("stripe_subscription_id"):
            raise HTTPException(409, "There is no PayPal subscription on this account yet: choose a plan first")
        return UrlOut(url=provider.cfg.autopay_url)  # PayPal has no per-merchant portal: the payer's own page
    if not acc.get("stripe_customer_id"):
        raise HTTPException(409, "There is no card or invoice on this account yet: choose a plan first")
    try:
        session = await provider.portal(str(acc["stripe_customer_id"]))
    except stripe_api.StripeError as exc:
        raise _stripe_http(exc) from exc
    return UrlOut(url=str(session["url"]))


class ChangePlanIn(StrictBody):
    plan_code: Literal["starter", "comprehensive", "ultimate"]
    interval: Literal["month", "year"]


@router.post("/billing/change-plan", response_model=UrlOut)
async def change_plan(body: ChangePlanIn, acc: Account) -> UrlOut:
    """Move a subscription to another plan or interval. PayPal: a revision the buyer approves at PayPal (the
    BILLING.SUBSCRIPTION.UPDATED webhook then moves the plan here). Stripe: its Customer Portal does it."""
    reg = require_registry()
    provider = provider_or_503(acc)
    sub = acc.get("stripe_subscription_id")
    if not sub or acc.get("status") not in ("active", "past_due", "trialing"):
        raise HTTPException(409, "There is no subscription to change: choose a plan first")
    if body.plan_code == acc.get("plan_code") and body.interval == acc.get("billing_interval"):
        raise HTTPException(400, "You are already on that plan")
    if isinstance(provider, stripe_api.StripeBilling):
        return await portal(acc)
    if not paypal_api.env_plan(body.plan_code, body.interval):
        raise HTTPException(503, "Prices are not set up in PayPal yet")
    plan = (await S.plans_by_code(reg))[body.plan_code]
    try:
        now_at_paypal = await provider.subscription(str(sub))
        _, code = paypal_api.split_custom(now_at_paypal.get("custom_id"))
        kept = await reg.get_code(code) if code else None  # PayPal drops the discounted price unless it is sent again
        if kept and kept.get("plan_codes") and body.plan_code not in kept["plan_codes"]:
            kept = None
        began = paypal_api.parse_time(now_at_paypal.get("start_time"))
        following = paypal_api.parse_time((now_at_paypal.get("billing_info") or {}).get("next_billing_time"))
        at = max(following or S.now(), began or S.now())  # the first payment at the new price
        plan_id, price = _paypal_price(
            plan, body.interval, await discounts.left(reg, acc, kept, at, began) if kept else None
        )
        out = await provider.revise(str(sub), plan_id, price)
    except paypal_api.PayPalError as exc:
        raise _paypal_http(exc) from exc
    await S.emit(reg, acc, "plan_change_started", {"plan": body.plan_code, "interval": body.interval})
    return UrlOut(url=_approve_url(out))


@router.post("/billing/cancel")
async def cancel(request: Request, acc: Account) -> dict[str, Any]:
    """Stop the subscription renewing. Time already paid for is kept: the plan stays until the period ends, then the
    account becomes read-only (`cancelled`); a deferred (still in trial) subscription just ends and the trial runs on.
    PayPal cancels at once (it has no cancel-at-period-end), so the end date is ours; Stripe cancels at period end."""
    reg = require_registry()
    provider = provider_or_503(acc)
    sub = acc.get("stripe_subscription_id")
    own = S.own_ai(request.headers)
    if not sub or acc.get("status") not in ("active", "past_due", "trialing"):
        return {
            "ok": False,
            "message": "There is no subscription to cancel",
            "account": await S.account_view(reg, acc, own, {}),
        }
    try:
        if isinstance(provider, paypal_api.PayPalBilling):
            await provider.cancel(str(sub))
            patch = S.paypal_cancelled_patch(acc, S.now())
        else:
            await provider.set_cancel_at_period_end(str(sub), True)
            patch = {"cancel_at_period_end": True}
    except paypal_api.PayPalError as exc:
        raise _paypal_http(exc) from exc
    except stripe_api.StripeError as exc:
        raise _stripe_http(exc) from exc
    acc = await reg.update_account(acc["id"], patch) or {**acc, **patch}
    S.forget(acc)
    await S.emit(reg, acc, "subscription_cancel_requested", {"plan": acc.get("plan_code")})
    end = acc.get("current_period_end") if acc.get("cancel_at_period_end") else None
    message = (
        f"Cancelled: your plan carries on until {end.day} {end:%B %Y}, and nothing more is taken"
        if isinstance(end, datetime)
        else "Cancelled: nothing more is taken"
    )
    return {"ok": True, "message": message, "account": await S.account_view(reg, acc, own, {})}


class TopupIn(StrictBody):
    provider: payments.Paid | None = None


@router.post("/billing/topup", response_model=UrlOut)
async def topup(acc: Account, body: TopupIn | None = None) -> UrlOut:
    import os

    reg = require_registry()
    provider = provider_or_503(acc, body.provider if body else None)
    if isinstance(provider, paypal_api.PayPalBilling):
        try:
            order = await provider.create_topup_order(
                account_id=acc["id"], pence=P.TOPUP_PRICE_PENCE, docs=P.TOPUP_DOCS
            )
        except paypal_api.PayPalError as exc:
            raise _paypal_http(exc) from exc
        url = _approve_url(order)
    else:
        try:
            customer = await ensure_customer(reg, provider, acc)
            session = await provider.checkout_topup(
                customer=customer,
                account_id=acc["id"],
                price=os.getenv("STRIPE_PRICE_TOPUP", "").strip() or None,
                pence=P.TOPUP_PRICE_PENCE,
                docs=P.TOPUP_DOCS,
            )
        except stripe_api.StripeError as exc:
            raise _stripe_http(exc) from exc
        url = str(session["url"])
    await S.emit(reg, acc, "checkout_started", {"plan": "topup"})
    return UrlOut(url=url)


class RedeemIn(StrictBody):
    code: str = Field(min_length=1, max_length=40)


async def apply_free_months(reg: Registry, acc: Row, row: Row) -> tuple[bool, str, Row]:
    """Claim a free-months code for `acc` and set `comp_until` (status comped). No Stripe involved. An accountant's
    code also links the account to them."""
    if acc.get("stripe_subscription_id") and acc.get("status") in ("active", "past_due"):
        return (
            False,
            "You already have a paid plan: contact us and we'll apply the free months to it",
            acc,
        )
    accountant = await partners.owner_of(reg, row)
    if accountant and (problem := await partners.link_problem(reg, acc, accountant)):
        return False, problem, acc
    allowed = row.get("plan_codes") or []
    plan_code = acc.get("plan_code") or P.TRIAL_PLAN
    if allowed and plan_code not in allowed:
        plan_code = allowed[0]
    claimed = await reg.claim_code(row["code"], acc["id"])
    if claimed is None:
        return False, "That code has already been used on this account, or has run out", acc
    at = S.now()
    starts = max(
        (d for d in (at, acc.get("comp_until"), acc.get("trial_ends_at")) if isinstance(d, datetime)), default=at
    )
    until = add_months(starts, int(row["value"]))
    updated = await reg.update_account(acc["id"], {"status": "comped", "comp_until": until, "plan_code": plan_code})
    S.forget(acc)
    if accountant:
        await partners.link(reg, acc, accountant, row["code"])
    months = int(row["value"])
    return (
        True,
        f"Done: {months} month{'s' if months != 1 else ''} free, until {until.day} {until:%B %Y}"
        + (f". {partners.linked_text(accountant)}" if accountant else ""),
        updated or acc,
    )


@router.post("/billing/redeem")
async def redeem(body: RedeemIn, request: Request, acc: Account) -> dict[str, Any]:
    reg = require_registry()
    code = normalise_code(body.code)
    row = await reg.get_code(code)
    own = S.own_ai(request.headers)
    if problem := code_problem(row, None, S.now()):
        return {"ok": False, "message": problem, "account": await S.account_view(reg, acc, own, {})}
    assert row is not None
    accountant = await partners.owner_of(reg, row)
    if accountant and row["kind"] != "free_months":
        problem = await partners.link_problem(reg, acc, accountant)
        if not problem and acc.get("stripe_subscription_id"):
            problem = "You already have a plan: contact us and we'll add the code to it"
        if not problem and await discounts.left(reg, acc, row, S.now()) is None:
            problem = "You have already used that code"
        if not problem:
            await partners.link(reg, acc, accountant, code)
        return {
            "ok": problem is None,
            "message": problem
            or f"{row['value']}% comes off your first {row.get('duration_months')} months when you choose a plan. "
            f"{partners.linked_text(accountant)}",
            "code": code,
            "kind": row["kind"],
            "account": await S.account_view(reg, acc, own, {}),
        }
    if row["kind"] != "free_months":
        off = f"{row['value']}% off" if row["kind"] == "percent" else f"£{int(row['value']) / 100:.2f} off"
        return {
            "ok": True,
            "message": f"Code {code} gives {off}: choose a plan and add it at checkout",
            "code": code,
            "kind": row["kind"],
            "account": await S.account_view(reg, acc, own, {}),
        }
    ok, message, acc = await apply_free_months(reg, acc, row)
    if ok:
        await S.emit(reg, acc, "code_redeemed", {"kind": "free_months"})
    return {
        "ok": ok,
        "message": message,
        "code": code,
        "kind": row["kind"],
        "account": await S.account_view(reg, acc, own, {}),
    }


@router.post("/billing/paypal/webhook", include_in_schema=False)
async def paypal_webhook(request: Request) -> dict[str, Any]:
    """PayPal's notifications, each checked with PayPal (verify-webhook-signature, PAYPAL_WEBHOOK_ID) before use."""
    from app.billing import webhooks

    reg = require_registry()
    client = paypal_api.client()
    if client is None:
        raise HTTPException(503, "PayPal billing is not set up on this server")
    payload = await request.body()
    try:
        await client.verify_webhook(request.headers, payload)
    except paypal_api.BadSignature as exc:
        raise HTTPException(400, f"Bad signature: {exc}") from exc
    return await webhooks.handle_paypal(reg, client, payload)


@router.post("/billing/stripe/webhook", include_in_schema=False)
async def stripe_webhook(request: Request) -> dict[str, Any]:
    from app.billing import webhooks

    reg = require_registry()
    payload = await request.body()
    try:
        stripe_api.verify_signature(
            payload, request.headers.get("Stripe-Signature", ""), stripe_api.settings().webhook_secret
        )
    except stripe_api.BadSignature as exc:
        raise HTTPException(400, f"Bad signature: {exc}") from exc
    return await webhooks.handle(reg, payload)
