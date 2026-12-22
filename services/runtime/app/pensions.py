"""The user's own pensions: what is in each, what goes in, and how that sits against HMRC's yearly limits.

Records only. Nothing here posts to the ledger (a person's own pension payment is not a business cost), nothing is
sent to a pension provider or HMRC, and none of it is advice. Staff pensions are payroll's (app/pension_ae.py).

`_System/Pensions/pensions.json` in the user's own books:

    {"settings": {...}, "pots": [...], "contributions": [...]}

The rules applied, checked on gov.uk on 22 Dec 2026:

* Annual allowance £60,000 for 2023-24 to 2026-27, counting the user's payments, the tax relief added to them and the
  employer's (gov.uk/tax-on-your-private-pension/annual-allowance). £10,000 for money purchase pensions once the user
  has flexibly taken money out (the money purchase annual allowance), with no carry forward against it.
* Unused allowance from the three previous years can be carried forward; the user types it, because it depends on
  years and pensions these books may not hold.
* The allowance tapers for threshold income over £200,000 with adjusted income over £260,000, to £10,000 at least.
  Not worked out: the user is told to check.
* Relief at source: the provider adds 20 % basic rate relief, so £80 paid is £100 in. Higher and additional rate
  payers claim the rest through Self Assessment, on the gross figure.
* Relief on the user's own payments is limited to the greater of their relevant UK earnings and £3,600 gross
  (HMRC PTM044100). Rent is not relevant earnings.
* A defined benefit pension uses up the allowance by the growth in the promised pension, not by the payments, so its
  payments are left out of the allowance figure and the summary says so.
"""

from __future__ import annotations

import uuid
from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, Field, ValidationError, field_validator

from app.books import Books
from app.paths import PENSIONS
from app.property import tax_year_bounds
from app.validation import LENIENT, Day, Pence, StrictBody

FILE = f"{PENSIONS}/pensions.json"
MAX_POTS = 40
MAX_CONTRIBUTIONS = 5000
MAX_VALUES = 400
MAX_PENCE = 1_000_000_000  # £10 million: a typo guard

ANNUAL_ALLOWANCE = {y: 6_000_000 for y in ("2023-24", "2024-25", "2025-26", "2026-27")}
LATEST_YEAR = "2026-27"
MPAA = 1_000_000
EARNINGS_FLOOR = 360_000

PotKind = Literal["personal", "sipp", "workplace", "defined_benefit", "other"]
Relief = Literal["relief_at_source", "net_pay", "none"]


class PensionError(ValueError):
    """A change the pension file cannot take (the route answers 409)."""


class PotIn(StrictBody):
    name: str = Field(min_length=1, max_length=80)
    kind: PotKind = "personal"
    #: How tax relief reaches the user's own payments: the provider adds 20 % / taken from pay before tax / neither.
    relief: Relief = "relief_at_source"
    bank_text: str | None = Field(default=None, max_length=60)  # words on the bank line of a payment into it
    closed: bool = False

    @field_validator("name", "bank_text")
    @classmethod
    def _tidy(cls, v: str | None) -> str | None:
        return " ".join(v.split()) or None if v else v


class Value(BaseModel):
    date: date
    pence: int


class Pot(PotIn):
    id: str
    values: list[Value] = Field(default_factory=list)  # oldest first


class ContributionIn(StrictBody):
    pot_id: str = Field(max_length=40)
    date: Day
    pence: Pence = Field(gt=0, le=MAX_PENCE)  # as paid, before any relief the provider adds
    by: Literal["me", "employer"] = "me"
    bank_line_id: str | None = Field(default=None, max_length=80)


class Contribution(ContributionIn):
    id: str


class SettingsIn(StrictBody):
    flexibly_accessed: bool = False  # the money purchase annual allowance applies
    carry_forward: dict[str, int] = Field(default_factory=dict)  # tax year -> unused allowance brought in, pence
    earnings: dict[str, int] = Field(default_factory=dict)  # tax year -> relevant UK earnings, pence

    @field_validator("carry_forward", "earnings")
    @classmethod
    def _years(cls, v: dict[str, int]) -> dict[str, int]:
        for year, pence in v.items():
            tax_year_bounds(year)
            if not 0 <= pence <= MAX_PENCE:
                raise ValueError("enter an amount of 0 or more")
        return v


class Store(BaseModel):
    settings: SettingsIn = Field(default_factory=SettingsIn)
    pots: list[Pot] = Field(default_factory=list)
    contributions: list[Contribution] = Field(default_factory=list)


def _parse(raw: Any) -> Store:
    data = raw if isinstance(raw, dict) else {}

    def rows(key: str, model: type[BaseModel]) -> list[Any]:
        out = []
        for item in data.get(key) or []:
            try:
                out.append(model.model_validate(item, **LENIENT))
            except ValidationError:
                continue
        return out

    try:
        settings = SettingsIn.model_validate(data.get("settings") or {}, **LENIENT)
    except ValidationError:
        settings = SettingsIn()
    return Store(settings=settings, pots=rows("pots", Pot), contributions=rows("contributions", Contribution))


async def load(books: Books) -> Store:
    return _parse(await books.read_json(FILE, {}))


async def _change(books: Books, fn: Any) -> None:
    def change(raw: Any) -> Any:
        store = _parse(raw)
        fn(store)
        return store.model_dump(mode="json")

    await books._update_json(FILE, {}, change)


def _pot(store: Store, pot_id: str) -> Pot:
    pot = next((p for p in store.pots if p.id == pot_id), None)
    if pot is None:
        raise KeyError(pot_id)
    return pot


async def save_settings(books: Books, body: SettingsIn, user: str) -> SettingsIn:
    def fn(store: Store) -> None:
        store.settings = body

    await _change(books, fn)
    await books.audit(f"user:{user}", "pension_settings_saved", {})
    return body


async def save_pot(books: Books, body: PotIn, user: str, pot_id: str | None = None) -> Pot:
    new_id = pot_id or uuid.uuid4().hex[:12]

    def fn(store: Store) -> None:
        if pot_id is None:
            if len(store.pots) >= MAX_POTS:
                raise PensionError(f"at most {MAX_POTS} pensions")
            store.pots.append(Pot(**body.model_dump(), id=new_id))
        else:
            old = _pot(store, pot_id)
            store.pots[store.pots.index(old)] = Pot(**body.model_dump(), id=pot_id, values=old.values)

    await _change(books, fn)
    await books.audit(f"user:{user}", "pension_saved", {"pension": new_id, "name": body.name})
    return _pot(await load(books), new_id)


async def delete_pot(books: Books, pot_id: str, user: str) -> None:
    def fn(store: Store) -> None:
        pot = _pot(store, pot_id)
        if any(c.pot_id == pot_id for c in store.contributions):
            raise PensionError("Payments are recorded against it. Mark it as closed instead, so past years stay right.")
        store.pots.remove(pot)

    await _change(books, fn)
    await books.audit(f"user:{user}", "pension_deleted", {"pension": pot_id})


class ValueIn(StrictBody):
    date: Day
    pence: Pence = Field(ge=0, le=MAX_PENCE)


async def set_value(books: Books, pot_id: str, body: ValueIn, user: str) -> Pot:
    """What the pot is worth on a day, from the provider's statement or app. The same day again replaces it."""

    def fn(store: Store) -> None:
        pot = _pot(store, pot_id)
        kept = [v for v in pot.values if v.date != body.date]
        pot.values = sorted([*kept, Value(date=body.date, pence=body.pence)], key=lambda v: v.date)[-MAX_VALUES:]

    await _change(books, fn)
    pot = _pot(await load(books), pot_id)
    await books.audit(f"user:{user}", "pension_saved", {"pension": pot_id, "name": pot.name})
    return pot


async def add_contribution(books: Books, body: ContributionIn, user: str) -> Contribution:
    out = Contribution(**body.model_dump(), id=uuid.uuid4().hex[:12])

    def fn(store: Store) -> None:
        _pot(store, body.pot_id)
        if len(store.contributions) >= MAX_CONTRIBUTIONS:
            raise PensionError(f"at most {MAX_CONTRIBUTIONS} payments")
        if body.bank_line_id and any(c.bank_line_id == body.bank_line_id for c in store.contributions):
            raise PensionError("that bank payment is already recorded")
        store.contributions.append(out)

    await _change(books, fn)
    await books.audit(
        f"user:{user}",
        "pension_contribution_added",
        {"pension": body.pot_id, "contribution": out.id, "pence": out.pence},
    )
    return out


async def delete_contribution(books: Books, contribution_id: str, user: str) -> None:
    def fn(store: Store) -> None:
        kept = [c for c in store.contributions if c.id != contribution_id]
        if len(kept) == len(store.contributions):
            raise KeyError(contribution_id)
        store.contributions = kept

    await _change(books, fn)
    await books.audit(f"user:{user}", "pension_contribution_deleted", {"contribution": contribution_id})


# --------------------------------------------------------------------------- #
# The tax year
# --------------------------------------------------------------------------- #


class PotYear(Pot):
    value_pence: int | None
    value_date: date | None
    paid_pence: int
    relief_added_pence: int
    employer_pence: int


class ContributionOut(Contribution):
    pot_name: str
    relief_added_pence: int


class Suggestion(BaseModel):
    """A payment on the bank statement that looks like one into a pension."""

    bank_line_id: str
    pot_id: str
    pot_name: str
    date: date
    pence: int
    description: str


class PensionYear(BaseModel):
    tax_year: str
    pots: list[PotYear]
    contributions: list[ContributionOut]  # newest first
    suggestions: list[Suggestion]
    settings: SettingsIn
    total_value_pence: int
    paid_pence: int  # by the user, as paid
    relief_added_pence: int  # basic rate relief the providers add
    employer_pence: int
    counted_pence: int  # against the annual allowance
    allowance_pence: int  # with any carry forward typed in
    left_pence: int  # below 0: over the allowance
    self_assessment_gross_pence: int  # relief at source payments with the relief added
    warnings: list[str]


def relief_added(pence: int, by: str, relief: Relief) -> int:
    """20 % basic rate relief on the gross: £80 paid becomes £100, so a quarter of what was paid."""
    return round(pence / 4) if by == "me" and relief == "relief_at_source" else 0


async def _suggest(books: Books, store: Store, start: date, end: date) -> list[Suggestion]:
    pots = [p for p in store.pots if p.bank_text and not p.closed]
    if not pots:
        return []
    used = {c.bank_line_id for c in store.contributions if c.bank_line_id}
    known = {(c.date, c.pence) for c in store.contributions if c.by == "me"}  # typed by hand already
    out: list[Suggestion] = []
    for ln in await books.stored_bank_lines():
        if ln.amount_pence >= 0 or ln.id in used or not start <= ln.date <= end:
            continue
        if (ln.date, -ln.amount_pence) in known:
            continue
        words = f"{ln.description} {ln.reference or ''}".casefold()
        pot = next((p for p in pots if (p.bank_text or "").casefold() in words), None)
        if pot:
            out.append(
                Suggestion(
                    bank_line_id=ln.id,
                    pot_id=pot.id,
                    pot_name=pot.name,
                    date=ln.date,
                    pence=-ln.amount_pence,
                    description=ln.description,
                )
            )
    return sorted(out, key=lambda s: s.date, reverse=True)


async def year(books: Books, tax_year: str) -> PensionYear:
    start, end = tax_year_bounds(tax_year)
    store = await load(books)
    pots = {p.id: p for p in store.pots}
    rows: list[ContributionOut] = []
    for c in store.contributions:
        pot = pots.get(c.pot_id)
        if pot and start <= c.date <= end:
            added = relief_added(c.pence, c.by, pot.relief)
            rows.append(ContributionOut(**c.model_dump(), pot_name=pot.name, relief_added_pence=added))
    rows.sort(key=lambda c: (c.date, c.id), reverse=True)

    out: list[PotYear] = []
    for p in store.pots:
        mine = [c for c in rows if c.pot_id == p.id]
        latest = p.values[-1] if p.values else None
        out.append(
            PotYear(
                **p.model_dump(),
                value_pence=latest.pence if latest else None,
                value_date=latest.date if latest else None,
                paid_pence=sum(c.pence for c in mine if c.by == "me"),
                relief_added_pence=sum(c.relief_added_pence for c in mine),
                employer_pence=sum(c.pence for c in mine if c.by == "employer"),
            )
        )
    db = {p.id for p in store.pots if p.kind == "defined_benefit"}
    counted = sum(c.pence + c.relief_added_pence for c in rows if c.pot_id not in db)
    s = store.settings
    allowance = MPAA if s.flexibly_accessed else ANNUAL_ALLOWANCE.get(tax_year, ANNUAL_ALLOWANCE[LATEST_YEAR])
    if not s.flexibly_accessed:
        allowance += s.carry_forward.get(tax_year, 0)
    warnings: list[str] = []
    if tax_year not in ANNUAL_ALLOWANCE:
        warnings.append(f"The allowance shown is the {LATEST_YEAR} one. Check gov.uk for {tax_year}.")
    if counted > allowance:
        warnings.append(
            "More has gone in than the allowance shown. Tax may be due on the excess; check unused allowance from "
            "the last three years first."
        )
    if any(c.pot_id in db for c in rows):
        warnings.append(
            "Payments into a defined benefit pension are not counted here. It uses up the allowance by how much the "
            "promised pension grew; your scheme can tell you that figure."
        )
    own_gross = sum(c.pence + c.relief_added_pence for c in rows if c.by == "me")
    earned = s.earnings.get(tax_year)
    if earned is not None and own_gross > max(earned, EARNINGS_FLOOR):
        warnings.append(
            "Your own payments are more than your earnings for the year. Tax relief stops at your earnings, or at "
            "£3,600 if that is higher. Rent does not count as earnings."
        )
    return PensionYear(
        tax_year=tax_year,
        pots=sorted(out, key=lambda p: (p.closed, p.name.casefold())),
        contributions=rows,
        suggestions=await _suggest(books, store, start, end),
        settings=s,
        total_value_pence=sum(p.value_pence or 0 for p in out if not p.closed),
        paid_pence=sum(c.pence for c in rows if c.by == "me"),
        relief_added_pence=sum(c.relief_added_pence for c in rows),
        employer_pence=sum(c.pence for c in rows if c.by == "employer"),
        counted_pence=counted,
        allowance_pence=allowance,
        left_pence=allowance - counted,
        self_assessment_gross_pence=sum(c.pence + c.relief_added_pence for c in rows if c.relief_added_pence),
        warnings=warnings,
    )
