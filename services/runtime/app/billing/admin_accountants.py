"""Admin, Accountants (app/billing/partners.py). Same rules as admin.py: ADMIN_EMAILS only, every write audited.

GET   /admin/accountants                          each with linked, paying, trialing, free, owed and paid
POST  /admin/accountants                          {name, email, firm?, commission_percent?, discount_percent?, code?}
GET   /admin/accountants/{id}
PATCH /admin/accountants/{id}                     {name?, firm?, email?, commission_percent?, active?, notes?,
                                                   reset_sign_in?}
POST  /admin/accountants/{id}/codes               {kind, value, plan_code?, max_redemptions?, expires_at?, code?}
POST  /admin/accountants/{id}/clients             {client}: an account's email or id
POST  /admin/accountants/{id}/clients/{account_id}/end
POST  /admin/accountants/{id}/payouts             {expected_pence, reference?}: records a payment made elsewhere
POST  /admin/accountants/{id}/adjustments         {amount_pence, note}: a correction, up or down
"""

from __future__ import annotations

import re
import uuid
from datetime import datetime
from typing import Any, Literal

from fastapi import APIRouter, HTTPException
from pydantic import Field, field_validator

from app.accountant import EMAIL
from app.billing import partners, stripe_api
from app.billing.admin import Admin, _account_or_404, _aware, reg
from app.billing.registry import RegistryError, Row
from app.billing.routes import CODE_RE
from app.validation import StrictBody

router = APIRouter(prefix="/admin/accountants", tags=["admin"])


async def _or_404(accountant_id: str) -> Row:
    row = await reg().get_accountant(accountant_id)
    if row is None:
        raise HTTPException(404, "No such accountant")
    return row


async def _with_stats(row: Row) -> Row:
    return partners.with_stats(row, await reg().accountant_stats())


def _email(v: str | None) -> str | None:
    if v is None:
        return None
    v = v.strip().lower()
    if not EMAIL.fullmatch(v):
        raise ValueError("not an email address")
    return v


async def _make_code(accountant: Row, admin: str, row: Row, wanted: str | None, auto: tuple[str, int]) -> Row:
    """Create a promo code for the accountant (and its Stripe coupon, when Stripe is set up)."""
    code = (wanted or partners.new_code(accountant.get("firm") or accountant["name"], *auto)).strip().upper()
    if not CODE_RE.fullmatch(code):
        raise HTTPException(400, "Codes are 3-40 capital letters, digits, - or _")
    if await reg().get_code(code):
        raise HTTPException(409, "A code with that name already exists")
    row = {**row, "code": code, "accountant_id": accountant["id"], "created_by": admin}
    if row["kind"] == "percent" and (client := stripe_api.client()) is not None:
        try:
            row["stripe_coupon_id"] = await client.create_coupon(
                code=code, kind="percent", value=row["value"], duration_months=row["duration_months"]
            )
        except stripe_api.StripeError as exc:
            raise HTTPException(502, f"Stripe refused the coupon: {exc.message}") from exc
    try:
        return await reg().create_code(row)
    except RegistryError as exc:
        if exc.status == 409:
            raise HTTPException(409, "A code with that name already exists") from exc
        raise


async def _new_discount(accountant: Row, admin: str, percent: int, wanted: str | None) -> Row:
    """Give the accountant a discount code; it replaces the one they had (whose subscribers keep their price)."""
    row = {"kind": "percent", "value": percent, "duration_months": partners.DISCOUNT_MONTHS}
    made = await _make_code(accountant, admin, row, wanted, ("", 5))
    old = accountant.get("code")
    await reg().update_accountant(accountant["id"], {"code": made["code"]})
    if old:
        await reg().update_code(old, {"active": False})
    return made


@router.get("")
async def accountants(_: Admin) -> list[Row]:
    try:
        stats = await reg().accountant_stats()
    except RegistryError as exc:
        if exc.status == 404:
            raise HTTPException(503, "Run supabase/migrations/0003_accountant_partners.sql first") from exc
        raise
    return [partners.with_stats(a, stats) for a in await reg().list_accountants()]


class AccountantIn(StrictBody):
    name: str = Field(min_length=1, max_length=120)
    email: str = Field(max_length=254)
    firm: str | None = Field(default=None, max_length=120)
    commission_percent: int = Field(default=25, ge=0, le=100)
    discount_percent: int = Field(default=25, ge=1, le=partners.MAX_DISCOUNT)
    code: str | None = Field(default=None, max_length=40)

    _check = field_validator("email")(_email)


@router.post("", status_code=201)
async def create(body: AccountantIn, admin: Admin) -> Row:
    if body.code:  # before the accountant is made: a taken or malformed code must not leave one without a code
        code = body.code.strip().upper()
        if not CODE_RE.fullmatch(code):
            raise HTTPException(400, "Codes are 3-40 capital letters, digits, - or _")
        if await reg().get_code(code):
            raise HTTPException(409, "A code with that name already exists")
    row = {
        "name": body.name.strip() or body.email,
        "email": body.email,
        "firm": (body.firm or "").strip() or None,
        "commission_percent": body.commission_percent,
        "created_by": admin,
    }
    try:
        made = await reg().create_accountant(row)
    except RegistryError as exc:
        if exc.status == 409:
            raise HTTPException(409, "That email is already an accountant's") from exc
        raise
    code_row = await _new_discount(made, admin, body.discount_percent, body.code)
    detail = {"id": made["id"], **row, "code": code_row["code"], "discount_percent": body.discount_percent}
    await reg().add_audit(admin, None, "create_accountant", detail)
    return await _with_stats(await _or_404(made["id"]))


@router.get("/{accountant_id}")
async def one(accountant_id: str, _: Admin) -> dict[str, Any]:
    row = await _or_404(accountant_id)
    return {"accountant": await _with_stats(row), **await partners.detail(reg(), row)}


class AccountantPatch(StrictBody):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    email: str | None = Field(default=None, max_length=254)
    firm: str | None = Field(default=None, max_length=120)
    commission_percent: int | None = Field(default=None, ge=0, le=100)  # payments from now on
    active: bool | None = None
    notes: str | None = Field(default=None, max_length=5000)
    reset_sign_in: bool = False  # let the next person who signs in with the email in: they changed account

    _check = field_validator("email")(_email)


@router.patch("/{accountant_id}")
async def patch(accountant_id: str, body: AccountantPatch, admin: Admin) -> Row:
    row = await _or_404(accountant_id)
    change: Row = body.model_dump(exclude_unset=True, exclude={"reset_sign_in"})
    change = {k: v for k, v in change.items() if v is not None or k in ("firm", "notes")}
    if body.reset_sign_in or change.get("email", row["email"]) != row["email"]:
        change.update(auth_kind=None, auth_subject=None)
    if change:
        try:
            await reg().update_accountant(accountant_id, change)
        except RegistryError as exc:
            if exc.status == 409:
                raise HTTPException(409, "That email is already an accountant's") from exc
            raise
        detail = {"id": accountant_id, "before": {k: row.get(k) for k in change}, "after": change}
        await reg().add_audit(admin, None, "update_accountant", detail)
    return await _with_stats(await _or_404(accountant_id))


class PartnerCodeIn(StrictBody):
    kind: Literal["percent", "free_months"]
    value: int = Field(ge=1, le=100)  # percent off the first 12 months | months free
    plan_code: Literal["starter", "comprehensive", "ultimate"] | None = None  # free months: the plan they get
    max_redemptions: int | None = Field(default=None, ge=1, le=10_000)
    expires_at: datetime | None = None
    code: str | None = Field(default=None, max_length=40)


@router.post("/{accountant_id}/codes", status_code=201)
async def add_code(accountant_id: str, body: PartnerCodeIn, admin: Admin) -> dict[str, Any]:
    accountant = await _or_404(accountant_id)
    if body.kind == "percent":
        if body.value > partners.MAX_DISCOUNT:
            raise HTTPException(400, f"A discount is at most {partners.MAX_DISCOUNT}%: use free months instead")
        if body.plan_code or body.max_redemptions or body.expires_at:
            raise HTTPException(400, "The discount code covers every plan and does not run out")
        made = await _new_discount(accountant, admin, body.value, body.code)
    else:
        if body.value > 36:
            raise HTTPException(400, "Free months are at most 36")
        if not body.plan_code or not body.max_redemptions:
            raise HTTPException(400, "Choose the plan and how many clients can use the code")
        row = {
            "kind": "free_months",
            "value": body.value,
            "plan_codes": [body.plan_code],
            "max_redemptions": body.max_redemptions,
            "expires_at": _aware(body.expires_at),
        }
        made = await _make_code(accountant, admin, row, body.code, (f"FREE{body.value}", 7))
    out = partners.code_view(made)
    await reg().add_audit(admin, None, "create_accountant_code", {"id": accountant_id, **out})
    return out


class ClientIn(StrictBody):
    client: str = Field(min_length=3, max_length=254)


@router.post("/{accountant_id}/clients", status_code=201)
async def add_client(accountant_id: str, body: ClientIn, admin: Admin) -> dict[str, bool]:
    """Link an account by hand, also one that already pays: commission counts from its next payment."""
    accountant = await _or_404(accountant_id)
    who = body.client.strip().lower()
    if "@" in who:
        rows, _total = await reg().list_accounts(who, None, None, 1, 100)
        same = [a for a in rows if (a.get("email") or "").lower() == who]
        if len(same) > 1:
            raise HTTPException(409, "More than one account has that email: give the account id from its page instead")
        acc = same[0] if same else None
    else:
        acc = await reg().get_account(who) if re.fullmatch(r"[0-9a-f-]{36}", who) else None
    if acc is None:
        raise HTTPException(404, "No account has that email: the client has to sign up first")
    try:
        await reg().start_referral(acc["id"], accountant["id"], None)
    except RegistryError as exc:
        if exc.status == 409:
            raise HTTPException(409, "That account already has an accountant: remove that link first") from exc
        raise
    await reg().add_audit(admin, acc["id"], "link_accountant", {"id": accountant_id, "accountant": accountant["email"]})
    return {"ok": True}


@router.post("/{accountant_id}/clients/{account_id}/end")
async def end_client(accountant_id: str, account_id: str, admin: Admin) -> dict[str, bool]:
    accountant = await _or_404(accountant_id)
    acc = await _account_or_404(account_id)
    if not await reg().end_referral(acc["id"], accountant["id"], "admin"):
        raise HTTPException(404, "That client is not linked to this accountant")
    detail = {"id": accountant_id, "accountant": accountant["email"]}
    await reg().add_audit(admin, acc["id"], "unlink_accountant", detail)
    return {"ok": True}


class PayoutIn(StrictBody):
    expected_pence: int = Field(ge=1)  # what the admin saw as owed and paid
    reference: str | None = Field(default=None, max_length=200)


@router.post("/{accountant_id}/payouts", status_code=201)
async def payout(accountant_id: str, body: PayoutIn, admin: Admin) -> dict[str, Any]:
    await _or_404(accountant_id)
    reference = (body.reference or "").strip() or None
    out = await reg().pay_commissions(accountant_id, body.expected_pence, reference, admin)
    if not out.get("ok"):
        owed = int(out.get("owed_pence") or 0)
        raise HTTPException(409, f"What is owed is now £{owed / 100:.2f}: check it and record the payment again")
    paid = {k: out["payout"].get(k) for k in ("id", "paid_at", "amount_pence", "reference")}
    await reg().add_audit(admin, None, "accountant_payout", {"accountant": accountant_id, **paid})
    return paid


class AdjustmentIn(StrictBody):
    amount_pence: int = Field(ge=-1_000_000, le=1_000_000)
    note: str = Field(min_length=3, max_length=300)


@router.post("/{accountant_id}/adjustments", status_code=201)
async def adjust(accountant_id: str, body: AdjustmentIn, admin: Admin) -> Row:
    await _or_404(accountant_id)
    if body.amount_pence == 0:
        raise HTTPException(400, "Give an amount")
    row = {
        "accountant_id": accountant_id,
        "kind": "adjustment",
        "source_ref": f"adjustment:{uuid.uuid4()}",
        "amount_pence": body.amount_pence,
        "note": body.note.strip(),
    }
    await reg().add_commission(row)
    await reg().add_audit(admin, None, "accountant_adjustment", {"id": accountant_id, **body.model_dump()})
    return await _with_stats(await _or_404(accountant_id))
