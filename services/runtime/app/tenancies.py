"""Tenants, the rent due and what has come in, for each let property (app/property.py holds the register).

Kept beside the property register in the user's own books:

    _System/Property/tenancies.json   who rents what, how much and how often, and where the deposit is protected
    _System/Property/rent.json        {ledger event id: tenancy id}: which tenant a rent entry is from

Nothing here is a second set of accounts. Rent is recorded once, as a property entry in the ledger; code works out
what fell due since `track_from` and takes away the rent in the books. An entry with no tenant named counts towards
the property's only tenancy on that day; with several tenants it is shown as unassigned for the user to place.

A deposit on an assured tenancy in England and Wales has to be in an approved scheme within 30 days of being received
(gov.uk/tenancy-deposit-protection). Accnomos reminds; it does not check with a scheme.
"""

from __future__ import annotations

import calendar
import uuid
from datetime import date, timedelta
from typing import Any, Literal

from pydantic import BaseModel, Field, ValidationError, model_validator

from app import property as pr
from app.books import Books
from app.paths import PROPERTY
from app.validation import LENIENT, Day, Pence, StrictBody

TENANCIES = f"{PROPERTY}/tenancies.json"
RENT = f"{PROPERTY}/rent.json"
MAX_TENANCIES = 200
MAX_PERIODS = 2000  # rent dates counted for one tenancy: a guard, over 38 years of weekly rent
EARLY_DAYS = 45  # rent named to a tenant can arrive this long before the first tracked date
RENT_CATEGORIES = ("rents", "rent_a_room")
DEPOSIT_DAYS = 30

Frequency = Literal["weekly", "fortnightly", "four_weekly", "monthly", "quarterly"]
_STEP_DAYS = {"weekly": 7, "fortnightly": 14, "four_weekly": 28}
_STEP_MONTHS = {"monthly": 1, "quarterly": 3}


class TenancyError(ValueError):
    """A change the tenancy files cannot take (the route answers 409)."""


class TenancyIn(StrictBody):
    property_id: str = Field(max_length=40)
    tenant: str = Field(min_length=1, max_length=80)
    rent_pence: Pence = Field(gt=0, le=100_000_000)
    frequency: Frequency = "monthly"
    track_from: Day  # a rent day; rent is counted from here on
    owed_before_pence: Pence = Field(default=0, ge=0, le=100_000_000)  # arrears already owed on that day
    end: Day | None = None  # the last day of the tenancy; no rent falls due after it
    deposit_pence: Pence = Field(default=0, ge=0, le=100_000_000)
    deposit_received: Day | None = None
    deposit_scheme: str | None = Field(default=None, max_length=80)  # scheme and reference; None: not protected yet
    note: str | None = Field(default=None, max_length=300)

    @model_validator(mode="after")
    def _checks(self) -> TenancyIn:
        self.tenant = " ".join(self.tenant.split())
        if not self.tenant:
            raise ValueError("enter the tenant's name")
        if self.end and self.end < self.track_from:
            raise ValueError("the tenancy ends before rent is counted from")
        self.deposit_scheme = " ".join((self.deposit_scheme or "").split()) or None
        return self


class Tenancy(TenancyIn):
    id: str


class TenancyOut(Tenancy):
    property_name: str
    current: bool
    due_pence: int  # fallen due since track_from, with what was owed before
    received_pence: int
    balance_pence: int  # above 0: arrears; below 0: paid ahead
    last_due: date | None
    next_due: date | None
    deposit_warning: str | None


class UnassignedRent(BaseModel):
    event_id: str
    date: date
    property_id: str
    amount_pence: int


class RentBook(BaseModel):
    tenancies: list[TenancyOut]
    unassigned: list[UnassignedRent]
    arrears_pence: int


def due_dates(t: TenancyIn, until: date) -> list[date]:
    """Every rent day from `track_from` to `until` (and not after the tenancy ends). A monthly rent day of the 31st
    falls on the last day of a shorter month, then on the 31st again."""
    last = min(until, t.end) if t.end else until
    out: list[date] = []
    for n in range(MAX_PERIODS):
        day = _nth(t, n)
        if day > last:
            break
        out.append(day)
    return out


def _nth(t: TenancyIn, n: int) -> date:
    if days := _STEP_DAYS.get(t.frequency):
        return t.track_from + timedelta(days=days * n)
    month = t.track_from.month - 1 + _STEP_MONTHS[t.frequency] * n
    year, month = t.track_from.year + month // 12, month % 12 + 1
    return date(year, month, min(t.track_from.day, calendar.monthrange(year, month)[1]))


async def load(books: Books) -> list[Tenancy]:
    raw = await books.read_json(TENANCIES, [])
    out: list[Tenancy] = []
    for item in raw if isinstance(raw, list) else []:
        try:
            out.append(Tenancy.model_validate(item, **LENIENT))
        except ValidationError:
            continue
    return out


async def save(books: Books, body: TenancyIn, user: str, tenancy_id: str | None = None) -> Tenancy:
    if body.property_id not in {p.id for p in await pr.load_properties(books)}:
        raise TenancyError("no such property")
    out = Tenancy(**body.model_dump(), id=tenancy_id or uuid.uuid4().hex[:12])

    def change(raw: Any) -> Any:
        rows = raw if isinstance(raw, list) else []
        if tenancy_id is None:
            if len(rows) >= MAX_TENANCIES:
                raise TenancyError(f"at most {MAX_TENANCIES} tenancies")
            return [*rows, out.model_dump(mode="json")]
        if not any(isinstance(r, dict) and r.get("id") == tenancy_id for r in rows):
            raise KeyError(tenancy_id)
        return [out.model_dump(mode="json") if isinstance(r, dict) and r.get("id") == tenancy_id else r for r in rows]

    await books._update_json(TENANCIES, [], change)
    await books.audit(f"user:{user}", "tenancy_saved", {"tenancy": out.id, "tenant": out.tenant})
    return out


async def delete(books: Books, tenancy_id: str, user: str) -> None:
    """Remove the tenancy. The rent already in the books stays there."""

    def change(raw: Any) -> Any:
        rows = raw if isinstance(raw, list) else []
        kept = [r for r in rows if not (isinstance(r, dict) and r.get("id") == tenancy_id)]
        if len(kept) == len(rows):
            raise KeyError(tenancy_id)
        return kept

    await books._update_json(TENANCIES, [], change)
    await books.audit(f"user:{user}", "tenancy_deleted", {"tenancy": tenancy_id})


async def load_links(books: Books) -> dict[str, str]:
    raw = await books.read_json(RENT, {})
    return {str(k): str(v) for k, v in raw.items()} if isinstance(raw, dict) else {}


async def assign(books: Books, event_id: str, tenancy_id: str, user: str) -> None:
    """Say which tenant a rent entry already in the books is from."""
    t = next((t for t in await load(books) if t.id == tenancy_id), None)
    if t is None:
        raise KeyError(tenancy_id)
    tag = (await pr.load_tags(books)).get(event_id)
    if tag is not None and tag.property_id != t.property_id:
        raise TenancyError("that rent is on another property")
    await books.get_event(event_id)  # FileNotFoundError → 404
    await books._update_json(RENT, {}, lambda raw: {**(raw or {}), event_id: tenancy_id})
    await books.audit(f"user:{user}", "tenancy_saved", {"tenancy": t.id, "tenant": t.tenant, "event": event_id})


class RentIn(StrictBody):
    date: Day
    amount_pence: Pence = Field(gt=0, le=100_000_000)
    paid_via: Literal["bank", "cash"] = "bank"


async def receive(books: Books, tenancy_id: str, body: RentIn, user: str) -> str:
    """Rent in from this tenant: one property entry in the books, linked to the tenancy. Returns the event id."""
    t = next((t for t in await load(books) if t.id == tenancy_id), None)
    if t is None:
        raise KeyError(tenancy_id)
    prop = next((p for p in await pr.load_properties(books) if p.id == t.property_id), None)
    if prop is None:
        raise TenancyError("no such property")
    event, _ = await pr.add_entry(
        books,
        pr.EntryIn(
            property_id=t.property_id,
            date=body.date,
            category="rent_a_room" if prop.use == "rent_a_room" else "rents",
            amount_pence=body.amount_pence,
            description=f"Rent from {t.tenant}",
            paid_via=body.paid_via,
        ),
        user,
    )
    await books._update_json(RENT, {}, lambda raw: {**(raw or {}), event.id: tenancy_id})
    return event.id


def _deposit_warning(t: Tenancy, today: date) -> str | None:
    if not t.deposit_pence or t.deposit_scheme:
        return None
    if t.deposit_received is None:
        return "Deposit not marked as protected. Add the scheme and its reference."
    by = t.deposit_received + timedelta(days=DEPOSIT_DAYS)
    if by < today:
        return f"Deposit not marked as protected. The usual 30 days ended on {by.day} {by:%B %Y}."
    return f"Deposit not marked as protected. The usual 30 days end on {by.day} {by:%B %Y}."


async def rent_book(books: Books, today: date) -> RentBook:
    tenancies = await load(books)
    if not tenancies:
        return RentBook(tenancies=[], unassigned=[], arrears_pence=0)
    props = {p.id: p for p in await pr.load_properties(books)}
    only = next(iter(props)) if len(props) == 1 else None
    tags, links = await pr.load_tags(books), await load_links(books)
    by_id = {t.id: t for t in tenancies}
    received = dict.fromkeys(by_id, 0)
    loose: dict[str, UnassignedRent] = {}
    since = min(t.track_from for t in tenancies) - timedelta(days=EARLY_DAYS)
    for ev in await books.list_events(since, today):
        key = ev.reverses or ev.credits or ev.id
        tag = tags.get(key)
        pid = tag.property_id if tag else only
        if pid not in props:
            continue
        lines = pr._event_lines(ev, props[pid].use, tag, property_accounts_only=tag is None)
        pence = sum(p for c, p in lines if c.key in RENT_CATEGORIES)
        if not pence:
            continue
        home = links.get(key)
        if home not in by_id:
            fits = [
                t.id
                for t in tenancies
                if t.property_id == pid
                and t.track_from <= ev.date
                and (t.end is None or ev.date <= t.end + timedelta(days=EARLY_DAYS))
            ]
            home = fits[0] if len(fits) == 1 else None
            if home is None:
                if fits:
                    row = loose.setdefault(
                        key, UnassignedRent(event_id=key, date=ev.date, property_id=pid, amount_pence=0)
                    )
                    row.amount_pence += pence
                continue
        received[home] += pence
    out: list[TenancyOut] = []
    for t in tenancies:
        dues = due_dates(t, today)
        due = t.owed_before_pence + len(dues) * t.rent_pence
        upcoming = _nth(t, len(dues))
        out.append(
            TenancyOut(
                **t.model_dump(),
                property_name=props[t.property_id].name if t.property_id in props else "Removed property",
                current=t.end is None or t.end >= today,
                due_pence=due,
                received_pence=received[t.id],
                balance_pence=due - received[t.id],
                last_due=dues[-1] if dues else None,
                next_due=upcoming if t.end is None or upcoming <= t.end else None,
                deposit_warning=_deposit_warning(t, today),
            )
        )
    out.sort(key=lambda t: (not t.current, t.property_name, t.tenant))
    return RentBook(
        tenancies=out,
        unassigned=[r for r in loose.values() if r.amount_pence],
        arrears_pence=sum(max(0, t.balance_pence) for t in out),
    )
