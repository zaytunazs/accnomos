"""Where accountant partners are kept: the part of the account registry (app/billing/registry.py) behind
app/billing/partners.py, as a mixin for each store. Tables: supabase/migrations/0003_accountant_partners.sql."""

from __future__ import annotations

import contextlib
import copy
import uuid
from abc import ABC, abstractmethod
from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Any

Row = dict[str, Any]
PAYING = ("active",)  # a missed payment is not a paying client


def _now() -> datetime:
    return datetime.now(UTC)


class PartnerStore(ABC):
    @abstractmethod
    async def list_accountants(self) -> list[Row]: ...
    @abstractmethod
    async def get_accountant(self, accountant_id: str) -> Row | None: ...
    @abstractmethod
    async def find_accountant(self, email: str) -> Row | None: ...
    @abstractmethod
    async def find_accountant_by_sign_in(self, auth_kind: str, auth_subject: str) -> Row | None: ...
    @abstractmethod
    async def create_accountant(self, row: Row) -> Row:
        """RegistryError(409) when the email is already an accountant's."""

    @abstractmethod
    async def update_accountant(self, accountant_id: str, patch: Row) -> Row | None: ...
    @abstractmethod
    async def accountant_stats(self) -> dict[str, Row]:
        """By accountant id: linked, paying, trialing, free, owed_pence, paid_pence."""

    @abstractmethod
    async def accountant_codes(self, accountant_id: str) -> list[Row]: ...
    @abstractmethod
    async def accounts_by_id(self, account_ids: list[str]) -> dict[str, Row]: ...

    @abstractmethod
    async def live_referral(self, account_id: str) -> Row | None: ...
    @abstractmethod
    async def referrals(self, accountant_id: str) -> list[Row]:
        """Every link this accountant has had, newest first."""

    @abstractmethod
    async def start_referral(self, account_id: str, accountant_id: str, code: str | None) -> Row:
        """RegistryError(409) when the account already has a live one."""

    @abstractmethod
    async def end_referral(self, account_id: str, accountant_id: str, by: str) -> bool: ...

    @abstractmethod
    async def add_commission(self, row: Row) -> bool:
        """False when `source_ref` is already there."""

    @abstractmethod
    async def commissions(self, accountant_id: str, limit: int = 200) -> list[Row]: ...
    @abstractmethod
    async def commissions_for(self, payment_ref: str) -> list[Row]: ...
    @abstractmethod
    async def pay_commissions(self, accountant_id: str, expected: int, reference: str | None, admin: str) -> Row:
        """{ok: True, payout} or {ok: False, owed_pence}. Atomic."""

    @abstractmethod
    async def payouts(self, accountant_id: str) -> list[Row]: ...


class MemoryPartners(PartnerStore):
    accounts: dict[str, Row]
    codes: dict[str, Row]

    def _init_partners(self) -> None:
        self.accountants: dict[str, Row] = {}
        self.referral_rows: list[Row] = []
        self.commission_rows: list[Row] = []
        self.payout_rows: list[Row] = []

    async def list_accountants(self) -> list[Row]:
        return copy.deepcopy(sorted(self.accountants.values(), key=lambda a: a["name"].lower()))

    async def get_accountant(self, accountant_id: str) -> Row | None:
        return copy.deepcopy(self.accountants.get(accountant_id))

    async def find_accountant(self, email: str) -> Row | None:
        return copy.deepcopy(next((a for a in self.accountants.values() if a["email"] == email), None))

    async def find_accountant_by_sign_in(self, auth_kind: str, auth_subject: str) -> Row | None:
        want = (auth_kind, auth_subject)
        found = (a for a in self.accountants.values() if (a["auth_kind"], a["auth_subject"]) == want)
        return copy.deepcopy(next(found, None))

    async def create_accountant(self, row: Row) -> Row:
        self._unique_email(row["email"], None)
        base: Row = {
            "id": str(uuid.uuid4()),
            "firm": None,
            "commission_percent": 25,
            "code": None,
            "active": True,
            "auth_kind": None,
            "auth_subject": None,
            "notes": None,
            "created_by": None,
            "created_at": _now(),
        }
        rec = {**base, **copy.deepcopy(row)}
        self.accountants[rec["id"]] = rec
        return copy.deepcopy(rec)

    def _unique_email(self, email: str, but: str | None) -> None:
        from app.billing.registry import RegistryError

        if any(a["email"] == email and a["id"] != but for a in self.accountants.values()):
            raise RegistryError(409, "already exists")

    async def update_accountant(self, accountant_id: str, patch: Row) -> Row | None:
        rec = self.accountants.get(accountant_id)
        if rec is None:
            return None
        if "email" in patch:
            self._unique_email(patch["email"], accountant_id)
        rec.update(copy.deepcopy(patch))
        return copy.deepcopy(rec)

    async def accountant_stats(self) -> dict[str, Row]:
        out: dict[str, Row] = {}
        for aid in self.accountants:
            live = [r for r in self.referral_rows if r["accountant_id"] == aid and r["ended_at"] is None]
            status = [self.accounts[r["account_id"]]["status"] for r in live]
            unpaid = [c for c in self.commission_rows if c["accountant_id"] == aid and c["payout_id"] is None]
            out[aid] = {
                "accountant_id": aid,
                "linked": len(live),
                "paying": sum(s in PAYING for s in status),
                "trialing": status.count("trialing"),
                "free": status.count("comped"),
                "owed_pence": sum(c["amount_pence"] for c in unpaid),
                "paid_pence": sum(p["amount_pence"] for p in self.payout_rows if p["accountant_id"] == aid),
            }
        return out

    async def accountant_codes(self, accountant_id: str) -> list[Row]:
        rows = [c for c in self.codes.values() if c.get("accountant_id") == accountant_id]
        return copy.deepcopy(sorted(rows, key=lambda c: c["created_at"], reverse=True))

    async def accounts_by_id(self, account_ids: list[str]) -> dict[str, Row]:
        return {i: copy.deepcopy(self.accounts[i]) for i in account_ids if i in self.accounts}

    def _live(self, account_id: str) -> Row | None:
        rows = (r for r in self.referral_rows if r["account_id"] == account_id and r["ended_at"] is None)
        return next(rows, None)

    async def live_referral(self, account_id: str) -> Row | None:
        return copy.deepcopy(self._live(account_id))

    async def referrals(self, accountant_id: str) -> list[Row]:
        return copy.deepcopy([r for r in reversed(self.referral_rows) if r["accountant_id"] == accountant_id])

    async def start_referral(self, account_id: str, accountant_id: str, code: str | None) -> Row:
        from app.billing.registry import RegistryError

        if self._live(account_id):
            raise RegistryError(409, "already exists")
        rec: Row = {
            "id": str(uuid.uuid4()),
            "account_id": account_id,
            "accountant_id": accountant_id,
            "code": code,
            "started_at": _now(),
            "ended_at": None,
            "ended_by": None,
        }
        self.referral_rows.append(rec)
        return copy.deepcopy(rec)

    async def end_referral(self, account_id: str, accountant_id: str, by: str) -> bool:
        rec = self._live(account_id)
        if rec is None or rec["accountant_id"] != accountant_id:
            return False
        rec.update(ended_at=_now(), ended_by=by)
        return True

    async def add_commission(self, row: Row) -> bool:
        if any(c["source_ref"] == row["source_ref"] for c in self.commission_rows):
            return False
        base: Row = {
            "id": str(uuid.uuid4()),
            "created_at": _now(),
            "account_id": None,
            "payment_ref": None,
            "gross_pence": 0,
            "net_pence": 0,
            "percent": 0,
            "plan_code": None,
            "note": None,
            "payout_id": None,
        }
        self.commission_rows.append({**base, **copy.deepcopy(row)})
        return True

    async def commissions(self, accountant_id: str, limit: int = 200) -> list[Row]:
        rows = [c for c in reversed(self.commission_rows) if c["accountant_id"] == accountant_id]
        return copy.deepcopy(rows[:limit])

    async def commissions_for(self, payment_ref: str) -> list[Row]:
        return copy.deepcopy([c for c in self.commission_rows if c["payment_ref"] == payment_ref])

    async def pay_commissions(self, accountant_id: str, expected: int, reference: str | None, admin: str) -> Row:
        lines = [c for c in self.commission_rows if c["accountant_id"] == accountant_id and c["payout_id"] is None]
        owed = sum(c["amount_pence"] for c in lines)
        if owed <= 0 or owed != expected:
            return {"ok": False, "owed_pence": owed}
        payout: Row = {
            "id": str(uuid.uuid4()),
            "accountant_id": accountant_id,
            "paid_at": _now(),
            "amount_pence": owed,
            "reference": reference,
            "admin_email": admin,
        }
        self.payout_rows.append(payout)
        for c in lines:
            c["payout_id"] = payout["id"]
        return {"ok": True, "payout": copy.deepcopy(payout)}

    async def payouts(self, accountant_id: str) -> list[Row]:
        return copy.deepcopy([p for p in reversed(self.payout_rows) if p["accountant_id"] == accountant_id])


@contextlib.contextmanager
def _none_before_migration() -> Iterator[None]:
    """Reads that run for everyone (the account page, webhooks) find nothing while migration 0003 has not been run
    (PostgREST: 404 for an unknown table): there are no accountants then."""
    from app.billing.registry import RegistryError

    try:
        yield
    except RegistryError as exc:
        if exc.status != 404:
            raise


class SupabasePartners(PartnerStore):
    """Over PostgREST, with SupabaseRegistry's request helpers."""

    _rows: Any
    _one: Any
    _patch: Any
    _insert: Any
    _rpc: Any
    _req: Any

    async def _maybe(self, table: str, params: list[tuple[str, str]]) -> Row | None:
        with _none_before_migration():
            return await self._one(table, params)
        return None

    async def list_accountants(self) -> list[Row]:
        return await self._rows("accountants", [("order", "name.asc")])

    async def get_accountant(self, accountant_id: str) -> Row | None:
        try:
            uuid.UUID(accountant_id)
        except ValueError:
            return None
        return await self._one("accountants", [("id", f"eq.{accountant_id}")])

    async def find_accountant(self, email: str) -> Row | None:
        return await self._maybe("accountants", [("email", f"eq.{email}")])

    async def find_accountant_by_sign_in(self, auth_kind: str, auth_subject: str) -> Row | None:
        params = [("auth_kind", f"eq.{auth_kind}"), ("auth_subject", f"eq.{auth_subject}")]
        return await self._maybe("accountants", params)

    async def create_accountant(self, row: Row) -> Row:
        return (await self._insert("accountants", row))[0]

    async def update_accountant(self, accountant_id: str, patch: Row) -> Row | None:
        return await self._patch("accountants", [("id", f"eq.{accountant_id}")], patch)

    async def accountant_stats(self) -> dict[str, Row]:
        return {r["accountant_id"]: r for r in await self._rpc("accountant_stats", {}) or []}

    async def accountant_codes(self, accountant_id: str) -> list[Row]:
        params = [("accountant_id", f"eq.{accountant_id}"), ("order", "created_at.desc")]
        return await self._rows("promo_codes", params)

    async def accounts_by_id(self, account_ids: list[str]) -> dict[str, Row]:
        out: dict[str, Row] = {}
        ids = sorted(set(account_ids))
        for i in range(0, len(ids), 100):  # the ids go in the URL
            for r in await self._rows("accounts", [("id", f"in.({','.join(ids[i : i + 100])})")]):
                out[r["id"]] = r
        return out

    async def live_referral(self, account_id: str) -> Row | None:
        return await self._maybe("referrals", [("account_id", f"eq.{account_id}"), ("ended_at", "is.null")])

    async def referrals(self, accountant_id: str) -> list[Row]:
        return await self._rows("referrals", [("accountant_id", f"eq.{accountant_id}"), ("order", "started_at.desc")])

    async def start_referral(self, account_id: str, accountant_id: str, code: str | None) -> Row:
        row = {"account_id": account_id, "accountant_id": accountant_id, "code": code}
        return (await self._insert("referrals", row))[0]

    async def end_referral(self, account_id: str, accountant_id: str, by: str) -> bool:
        params = [
            ("account_id", f"eq.{account_id}"),
            ("accountant_id", f"eq.{accountant_id}"),
            ("ended_at", "is.null"),
        ]
        return await self._patch("referrals", params, {"ended_at": _now(), "ended_by": by}) is not None

    async def add_commission(self, row: Row) -> bool:
        data, _ = await self._req(
            "POST",
            "commissions",
            params=[("on_conflict", "source_ref")],
            body=row,
            prefer="resolution=ignore-duplicates, return=representation",
        )
        return bool(data)

    async def commissions(self, accountant_id: str, limit: int = 200) -> list[Row]:
        params = [("accountant_id", f"eq.{accountant_id}"), ("order", "created_at.desc"), ("limit", str(limit))]
        return await self._rows("commissions", params)

    async def commissions_for(self, payment_ref: str) -> list[Row]:
        with _none_before_migration():
            return await self._rows("commissions", [("payment_ref", f"eq.{payment_ref}")])
        return []

    async def pay_commissions(self, accountant_id: str, expected: int, reference: str | None, admin: str) -> Row:
        args = {"p_accountant": accountant_id, "p_expected": expected, "p_reference": reference, "p_admin": admin}
        return await self._rpc("pay_commissions", args) or {"ok": False, "owed_pence": 0}

    async def payouts(self, accountant_id: str) -> list[Row]:
        params = [("accountant_id", f"eq.{accountant_id}"), ("order", "paid_at.desc")]
        return await self._rows("commission_payouts", params)
