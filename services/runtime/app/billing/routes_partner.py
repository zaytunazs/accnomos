"""The accountant partner's own page, and a client's link to their accountant (app/billing/partners.py).

GET  /partner                               the signed-in accountant's code, clients, commission and payouts
POST /partner/clients/{account_id}/end      "I no longer look after this client"
GET  /billing/accountant-code/{code}        public: whose code it is and what it gives (the /join link)
POST /billing/accountant/remove             the client ends the link

An accountant is recognised by the address they sign in with (`Identity.login`, which the provider has verified; not
the profile's contact email, which a work tenant's admin can set to anything), and from their first visit by the
provider's stable id. Visiting does not open an Accnomos account of their own.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Request

from app import accounts, identity
from app.billing import partners
from app.billing import service as S
from app.billing.registry import Registry, Row
from app.billing.routes import CODE_RE, Account, code_problem, require_registry

router = APIRouter(tags=["billing"])


async def _partner(request: Request) -> tuple[Registry, Row | None, str]:
    kind = "google" if accounts.kind_of(request) == "google" else "microsoft"
    me = await identity.signed_in_identity(request)
    reg = require_registry()
    login = (me.login or "").strip().lower()
    found = await reg.find_accountant_by_sign_in(kind, me.subject) if me.subject else None
    if found is None and login:
        found = await reg.find_accountant(login)
        if found is not None and found.get("auth_subject"):
            found = None  # that accountant signs in as someone else: an admin can reset it
        elif found is not None and me.subject:
            patch = {"auth_kind": kind, "auth_subject": me.subject}
            found = await reg.update_accountant(found["id"], patch) or found
    return reg, found if found and found.get("active") else None, login or me.email


@router.get("/partner")
async def partner(request: Request) -> dict[str, Any]:
    reg, me, login = await _partner(request)
    if me is None:
        return {"partner": None, "signed_in_as": login}
    stats = partners.with_stats(me, await reg.accountant_stats())
    keys = ("name", "firm", "email", "commission_percent", "code", *partners.NO_STATS)
    return {"partner": {**{k: stats[k] for k in keys}, **await partners.detail(reg, me)}, "signed_in_as": login}


@router.post("/partner/clients/{account_id}/end")
async def end_client(account_id: str, request: Request) -> dict[str, bool]:
    reg, me, _ = await _partner(request)
    if me is None:
        raise HTTPException(403, "This sign-in is not an accountant partner")
    if not await reg.end_referral(account_id, me["id"], "accountant"):
        raise HTTPException(404, "That client is not linked to you")
    return {"ok": True}


@router.get("/billing/accountant-code/{code}")
async def accountant_code(code: str) -> dict[str, Any]:
    """Answers for an accountant's usable code only; anything else is just `valid: false`."""
    reg = require_registry()
    code = code.strip().upper()
    row = await reg.get_code(code) if CODE_RE.fullmatch(code) else None
    owner = await partners.owner_of(reg, row)
    if row is None or owner is None or not owner.get("active") or code_problem(row, None, S.now()):
        return {"valid": False}
    return {
        "valid": True,
        "code": code,
        "name": owner["name"],
        "firm": owner.get("firm"),
        "kind": row["kind"],
        "value": int(row["value"]),
        "plan_codes": row.get("plan_codes"),
    }


@router.post("/billing/accountant/remove")
async def remove_accountant(request: Request, acc: Account) -> dict[str, Any]:
    reg = require_registry()
    live = await reg.live_referral(acc["id"])
    if live:
        await reg.end_referral(acc["id"], live["accountant_id"], "client")
    return await S.account_view(reg, acc, S.own_ai(request.headers), {})
