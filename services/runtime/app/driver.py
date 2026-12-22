"""Private hire drivers: earnings statements from Uber, Bolt, Addison Lee and others, in the books properly.

A driver who only records what reaches the bank understates their turnover: HMRC wants the fares, with the commission
as a cost. So each weekly or monthly statement is recorded in full, and code checks that it adds up:

    fares + tips + bonuses = commission + tolls + vehicle rent + other charges + pension + cash kept + paid to the bank

Stored under `_System/Driver/` in the user's own books:

    settings.json     driver pages on or off; the Inbox files the user sent to Review instead
    statements.json   each statement as saved, with the ledger events it posted
    readings.json     what the AI read from a document, by its hash, so nothing is read (or paid for) twice

What a statement posts, as the user's own approved entry (off the VAT return, code O):

    Dr 1200 Bank                  paid to the bank (its own entry, so the payout matches the bank line)
    Dr 5410 Platform commission   SA103F box 17 takes commissions
    Dr 7400 Travel                tolls, airport and congestion charges
    Dr 7300 Motor expenses        vehicle rent
    Dr 7999 Sundry expenses       other charges
    Dr 3000 Drawings              pension contributions taken off (the driver's own, not a business cost)
    Cr 4000 Sales                 fares, tips and bonuses
    Dr 1210 Cash / Cr 4000 Sales  cash fares kept, as a second entry

An undo in the books reverses the events; the statement then shows as undone and can be recorded again.

There is no connection to Uber, Bolt or Addison Lee. Uber's Driver API is limited access, by application
(developer.uber.com/docs/drivers), and no public earnings API was found for the others (checked 22 Dec 2026). The
documents come in by email intake (app/intake.py names a file after the sender's domain), upload or photo.

A VAT-registered profile is refused: its fares need VAT treatment that depends on the contract with each platform.
"""

from __future__ import annotations

import asyncio
import hashlib
import re
import uuid
from datetime import date, timedelta
from typing import Any, Literal

from pydantic import BaseModel, Field, ValidationError, model_validator

from accnomos_ledger import LedgerEvent, Line, VatCode
from app import chart, mileage
from app import profile as profile_mod
from app.ai.config import AiConfig
from app.ai.driver_read import AMOUNTS, DriverReading, read_driver_statement
from app.ai.property_read import to_date, to_pence
from app.books import Books, now
from app.formats import guess_mime, prepare
from app.journal import BANK, CASH, CATEGORY_ACCOUNTS, DRAWINGS, PLATFORM_COMMISSION, SALES, SUNDRY
from app.paths import DRIVER, DRIVER_STATEMENTS, INBOX
from app.taxyear import uk_tax_year_start
from app.validation import LENIENT, Day, Pence, StrictBody, check_name

SETTINGS = f"{DRIVER}/settings.json"
STATEMENTS = f"{DRIVER}/statements.json"
READINGS = f"{DRIVER}/readings.json"

MAX_PENCE = 10_000_000  # £100,000 a statement: a typo guard
MAX_DAYS = 31  # the longest period on one statement (Bolt's are monthly)
MAX_STATEMENTS = 3000
MAX_READINGS = 200
VAT_THRESHOLD = 9_000_000  # £90,000 taxable turnover in any 12 months, from 1 April 2024 (as app/setup_wizard.py)
#: Gross self-employment and property income in this tax year -> when Making Tax Digital for Income Tax starts
#: (gov.uk policy papers: over £50,000 in 2024-25 from April 2026, £30,000 in 2025-26 from April 2027, £20,000 in
#: 2026-27 from April 2028).
MTD: dict[int, tuple[int, date]] = {
    2024: (5_000_000, date(2026, 4, 6)),
    2025: (3_000_000, date(2027, 4, 6)),
    2026: (2_000_000, date(2028, 4, 6)),
}

Platform = Literal["uber", "bolt", "addison_lee", "freenow", "other"]
PLATFORM_LABEL: dict[str, str] = {
    "uber": "Uber",
    "bolt": "Bolt",
    "addison_lee": "Addison Lee",
    "freenow": "FREENOW",
    "other": "Another operator",
}
#: Sender domains in the names email intake gives files ("2026-10-21_uber.com_…"), and the same words in a file name.
_SENDER = re.compile(
    r"_(?:[a-z0-9-]+\.)*(?P<uber>uber\.com)_|_(?:[a-z0-9-]+\.)*(?P<bolt>bolt\.eu)_|"
    r"_(?:[a-z0-9-]+\.)*(?P<addison_lee>addisonlee\.(?:com|co\.uk))_|"
    r"_(?:[a-z0-9-]+\.)*(?P<freenow>free-?now\.com)_",
    re.I,
)
_NAMED = re.compile(
    r"(?P<addison_lee>addison[ _-]?lee)|(?<![a-z])(?P<uber>uber)(?![a-z])|(?<![a-z])(?P<bolt>bolt)(?![a-z])", re.I
)
#: What the Driving page puts in front of a file uploaded there (apps/web LiveDriving.tsx), so it waits there too.
UPLOAD_PREFIX = "driver statement "
#: A passenger's own receipt from the same senders is a purchase and belongs in Review.
_PASSENGER = re.compile(r"\btrip with\b|\bride with\b|\byour .*\b(trip|ride|order)\b|uber eats|receipt", re.I)


class DriverError(ValueError):
    """A change the driver files cannot take (the route answers 409)."""


class Settings(BaseModel):
    driver_mode: bool = False
    released: list[str] = Field(default_factory=list)  # Inbox file names the user sent to Review


async def load_settings(books: Books) -> Settings:
    raw = await books.read_json(SETTINGS, {})
    try:
        return Settings.model_validate(raw if isinstance(raw, dict) else {}, **LENIENT)
    except ValidationError:
        return Settings()


async def set_mode(books: Books, on: bool, user: str) -> Settings:
    await books._update_json(SETTINGS, {}, lambda raw: {**(raw if isinstance(raw, dict) else {}), "driver_mode": on})
    await books.audit(f"user:{user}", "driver_settings_saved", {"driver_mode": on})
    return await load_settings(books)


# --------------------------------------------------------------------------- #
# Documents waiting in 00 Inbox
# --------------------------------------------------------------------------- #


class InboxFile(BaseModel):
    name: str
    platform: Platform
    size: int


def platform_of(name: str) -> Platform | None:
    """The platform an Inbox file looks to be from, by its name; None when it is not a driver's document."""
    if _PASSENGER.search(name.replace("_", " ")):
        return None
    m = _SENDER.search(name) or _NAMED.search(name)
    if m:
        return next((k for k, v in m.groupdict().items() if v), None)  # type: ignore[return-value]
    return "other" if name.lower().startswith(UPLOAD_PREFIX) else None


async def waiting(books: Books) -> list[InboxFile]:
    s = await load_settings(books)
    if not s.driver_mode:
        return []
    out = []
    for f in await books.list_files(INBOX):
        platform = platform_of(f.name)
        if platform and guess_mime(f.name) and f.name not in s.released:
            out.append(InboxFile(name=f.name, platform=platform, size=f.size))
    return out


async def held_back(books: Books) -> frozenset[str]:
    """Inbox paths the receipt reader leaves alone: with driver pages on, an earnings statement read as a supplier's
    bill would be booked the wrong way round, or twice."""
    return frozenset(f"{INBOX}/{f.name}" for f in await waiting(books))


async def release(books: Books, name: str, user: str) -> None:
    """ "Not my earnings": the file goes to Review with the next scan."""
    check_name(name)

    def change(raw: Any) -> Any:
        old = raw if isinstance(raw, dict) else {}
        names = [n for n in old.get("released") or [] if n != name]
        return {**old, "released": [*names, name][-500:]}

    await books._update_json(SETTINGS, {}, change)
    await books.audit(f"user:{user}", "driver_file_released", {"file": name})


# --------------------------------------------------------------------------- #
# Reading a document
# --------------------------------------------------------------------------- #


class Draft(BaseModel):
    """What the AI read, in pence, for the form. Nothing is posted from here."""

    file: str
    platform: Platform
    platform_name: str | None = None
    period_start: date | None = None
    period_end: date | None = None
    paid_on: date | None = None
    reference: str | None = None
    amounts: dict[str, int]
    difference_pence: int  # money in less money accounted for; 0 when the statement adds up
    problems: list[str]
    confidence: float


def difference(a: dict[str, int]) -> int:
    came = a["fares"] + a["tips"] + a["bonuses"]
    went = a["commission"] + a["tolls"] + a["vehicle_rent"] + a["other_costs"] + a["pension"] + a["cash"] + a["paid"]
    return came - went


def _pounds(pence: int) -> str:
    return f"£{abs(pence) // 100:,}.{abs(pence) % 100:02d}"


def to_draft(read: DriverReading, name: str) -> Draft:
    amounts = {k: abs(to_pence(getattr(read, k)) or 0) for k in AMOUNTS}
    problems: list[str] = []
    if not read.is_statement:
        problems.append("This does not look like a driver's earnings statement. Check it before you save anything.")
    start, end = to_date(read.period_start), to_date(read.period_end)
    if start is None or end is None:
        problems.append("The dates it covers were not read.")
    if gap := difference(amounts):
        problems.append(f"The figures read do not add up: they are {_pounds(gap)} apart.")
    return Draft(
        file=name,
        platform=read.platform,
        platform_name=(read.platform_name or "")[:80] or None,
        period_start=start,
        period_end=end,
        paid_on=to_date(read.paid_on),
        reference=(read.reference or "")[:60] or None,
        amounts=amounts,
        difference_pence=gap,
        problems=problems,
        confidence=read.confidence,
    )


async def read_document(books: Books, name: str, cfg: AiConfig, user: str) -> Draft:
    """Read `00 Inbox/<name>` with the user's AI. The same file is never read twice."""
    if not (await load_settings(books)).driver_mode:
        raise DriverError("Turn on the driver pages first")
    check_name(name)
    path = f"{INBOX}/{name}"
    data = await books.storage.read(path)
    digest = hashlib.sha256(data).hexdigest()
    saved = await books.read_json(READINGS, {})
    if isinstance(saved, dict) and digest in saved:
        try:
            return Draft.model_validate({**saved[digest], "file": name})
        except ValidationError:
            pass  # written by an older version: read again
    prepared = await asyncio.to_thread(prepare, data, "text/plain" if name.lower().endswith(".txt") else name)
    text = prepared.text if prepared.kind != "image" else None
    draft = to_draft(await read_driver_statement(prepared.image, prepared.mime, cfg, text=text), name)

    def change(raw: Any) -> Any:
        rows = {**(raw if isinstance(raw, dict) else {}), digest: draft.model_dump(mode="json")}
        return dict(list(rows.items())[-MAX_READINGS:])

    await books._update_json(READINGS, {}, change)
    await books.audit("agent:driver-reader", "driver_statement_read", {"file": path, "requested_by": user})
    return draft


# --------------------------------------------------------------------------- #
# Statements
# --------------------------------------------------------------------------- #


class StatementIn(StrictBody):
    platform: Platform
    platform_name: str | None = Field(default=None, max_length=80)  # for "other"
    period_start: Day
    period_end: Day
    paid_on: Day | None = None  # when the money arrives; the entry's date (None: the period's last day)
    reference: str | None = Field(default=None, max_length=60)
    fares: Pence = Field(ge=0, le=MAX_PENCE)
    tips: Pence = Field(default=0, ge=0, le=MAX_PENCE)
    bonuses: Pence = Field(default=0, ge=0, le=MAX_PENCE)
    commission: Pence = Field(default=0, ge=0, le=MAX_PENCE)
    tolls: Pence = Field(default=0, ge=0, le=MAX_PENCE)
    vehicle_rent: Pence = Field(default=0, ge=0, le=MAX_PENCE)
    other_costs: Pence = Field(default=0, ge=0, le=MAX_PENCE)
    pension: Pence = Field(default=0, ge=0, le=MAX_PENCE)
    cash: Pence = Field(default=0, ge=0, le=MAX_PENCE)
    paid: Pence = Field(default=0, ge=0, le=MAX_PENCE)
    file: str | None = Field(default=None, max_length=200)  # the Inbox document it came from, filed on saving

    @model_validator(mode="after")
    def _checks(self) -> StatementIn:
        if self.period_end < self.period_start:
            raise ValueError("the period ends before it starts")
        if (self.period_end - self.period_start).days >= MAX_DAYS:
            raise ValueError(f"one statement covers at most {MAX_DAYS} days")
        if self.gross == 0:
            raise ValueError("enter the fares first")
        if gap := difference({k: getattr(self, k) for k in AMOUNTS}):
            more = "more came in than is accounted for" if gap > 0 else "more is accounted for than came in"
            raise ValueError(f"the statement does not add up: {more}, by {_pounds(gap)}")
        if self.platform == "other" and not (self.platform_name or "").strip():
            raise ValueError("say which operator it is from")
        return self

    @property
    def gross(self) -> int:
        return self.fares + self.tips + self.bonuses

    @property
    def costs(self) -> int:
        return self.commission + self.tolls + self.vehicle_rent + self.other_costs

    @property
    def who(self) -> str:
        return (self.platform_name or "").strip() if self.platform == "other" else PLATFORM_LABEL[self.platform]


class Statement(StatementIn):
    id: str
    event_ids: list[str]
    filed_path: str | None = None
    created_at: str


class StatementOut(BaseModel):
    id: str
    platform: Platform
    name: str
    period_start: date
    period_end: date
    date: date
    reference: str | None
    gross_pence: int
    commission_pence: int
    other_costs_pence: int  # tolls, vehicle rent and other charges
    pension_pence: int
    cash_pence: int
    paid_pence: int
    event_ids: list[str]
    filed_path: str | None
    undone: bool


async def load_statements(books: Books) -> list[Statement]:
    raw = await books.read_json(STATEMENTS, [])
    out: list[Statement] = []
    for item in raw if isinstance(raw, list) else []:
        try:
            out.append(Statement.model_validate(item, **LENIENT))
        except ValidationError:
            continue
    return out


def _is_undone(s: Statement, reversed_ids: set[str]) -> bool:
    return any(e in reversed_ids for e in s.event_ids)


def out(s: Statement, reversed_ids: set[str]) -> StatementOut:
    return StatementOut(
        id=s.id,
        platform=s.platform,
        name=s.who,
        period_start=s.period_start,
        period_end=s.period_end,
        date=s.paid_on or s.period_end,
        reference=s.reference,
        gross_pence=s.gross,
        commission_pence=s.commission,
        other_costs_pence=s.costs - s.commission,
        pension_pence=s.pension,
        cash_pence=s.cash,
        paid_pence=s.paid,
        event_ids=s.event_ids,
        filed_path=s.filed_path,
        undone=_is_undone(s, reversed_ids),
    )


async def _commission_account(books: Books) -> str:
    try:
        accounts, _ = await chart.load_chart(books)
    except chart.ChartError:
        accounts = chart.default_chart()
    return chart.resolve_label(accounts, PLATFORM_COMMISSION)


def build_events(s: StatementIn, commission_account: str, user: str) -> list[LedgerEvent]:
    """The ledger entries of one statement: the payout with everything taken off, then any cash fares."""
    day = s.paid_on or s.period_end
    memo = f"{s.who} earnings {s.period_start:%d %b} to {s.period_end:%d %b %Y}"
    out_of_scope = VatCode.OUT_OF_SCOPE

    def event(debits: list[tuple[str, int, VatCode | None]], sales: int) -> LedgerEvent:
        lines = [Line(account=a, debit=p, vat_code=v, memo=memo) for a, p, v in debits if p]
        return LedgerEvent(
            kind="sale",
            date=day,
            lines=[*lines, Line(account=SALES, credit=sales, vat_code=out_of_scope, memo=memo)],
            approved_by=user,
            approved_at=now(),
            net=sales,
            vat=0,
            counterparty=s.who,
        )

    events = []
    if (rest := s.gross - s.cash) > 0:
        events.append(
            event(
                [
                    (BANK, s.paid, None),
                    (commission_account, s.commission, out_of_scope),
                    (CATEGORY_ACCOUNTS["Travel"], s.tolls, out_of_scope),
                    (CATEGORY_ACCOUNTS["Motor expenses"], s.vehicle_rent, out_of_scope),
                    (SUNDRY, s.other_costs, out_of_scope),
                    (DRAWINGS, s.pension, None),
                ],
                rest,
            )
        )
    if s.cash:
        events.append(event([(CASH, s.cash, None)], s.cash))
    return events


async def _reversed_ids(books: Books, since: date | None = None) -> set[str]:
    return {e.reverses for e in await books.list_events(since) if e.reverses}


async def record(books: Books, body: StatementIn, user: str) -> StatementOut:
    """Post one statement. Refused when the same platform and period is already in the books, or the profile is
    VAT-registered; the document then moves from the Inbox to the driver statements folder."""
    p = await profile_mod.load(books)
    if p.settings.get("vat_registered"):
        raise DriverError(
            f"{p.name} is VAT-registered, and the VAT on fares depends on your contract with each platform. Record "
            "these as sales with your accountant, or turn VAT off in Settings › Profile if you are not registered."
        )
    if (body.paid_on or body.period_end) > now().date() + timedelta(days=MAX_DAYS):
        raise DriverError("That date is too far ahead; check the year")
    if body.file:
        check_name(body.file)
    reversed_ids = await _reversed_ids(books, body.period_start)
    for s in await load_statements(books):
        if s.platform != body.platform or s.who.casefold() != body.who.casefold() or _is_undone(s, reversed_ids):
            continue
        if s.period_start <= body.period_end and body.period_start <= s.period_end:
            raise DriverError(
                f"{s.who} from {s.period_start:%d %b %Y} to {s.period_end:%d %b %Y} is already recorded. Undo that "
                "one first if it was wrong."
            )
    events = build_events(body, await _commission_account(books), user)
    done: list[str] = []
    for e in events:
        await books.post_event(e)
        done.append(e.id)
    st = Statement(**body.model_dump(), id=uuid.uuid4().hex[:12], event_ids=done, created_at=now().isoformat())
    if body.file:
        from app.files import FileError, move_files  # app.files imports the inbox modules, which import this one

        try:
            moved = await move_files(books, [f"{INBOX}/{body.file}"], DRIVER_STATEMENTS, user)
            st.filed_path = moved[0].new if moved else None
        except (FileError, FileNotFoundError):  # moved or renamed meanwhile: the entry stands without it
            st.filed_path = None

    def change(raw: Any) -> Any:
        rows = raw if isinstance(raw, list) else []
        return [*rows, st.model_dump(mode="json")][-MAX_STATEMENTS:]

    await books._update_json(STATEMENTS, [], change)
    await books.audit(
        f"user:{user}",
        "driver_statement_recorded",
        {"statement": st.id, "platform": st.who, "pence": st.gross, "events": done},
    )
    await books.rebuild_safely(f"user:{user}")
    return out(st, set())


async def undo(books: Books, statement_id: str, user: str) -> StatementOut:
    """Reverse every entry of a statement (app/approve.py's undo, with its checks: a matched bank line first)."""
    from app import approve

    st = next((s for s in await load_statements(books) if s.id == statement_id), None)
    if st is None:
        raise KeyError(statement_id)
    reversed_ids = await _reversed_ids(books, st.period_start)
    left = [e for e in st.event_ids if e not in reversed_ids]
    if not left:
        raise DriverError("Already undone")
    for event_id in left:
        try:
            await approve.undo(books, event_id, user)
        except (approve.ApprovalError, approve.ProposalStateError) as exc:
            raise DriverError(str(exc)) from exc
        reversed_ids.add(event_id)
    return out(st, reversed_ids)


# --------------------------------------------------------------------------- #
# The year
# --------------------------------------------------------------------------- #


class PlatformYear(BaseModel):
    platform: Platform
    name: str
    statements: int
    gross_pence: int
    commission_pence: int
    commission_percent: float | None  # of gross
    other_costs_pence: int
    paid_pence: int
    cash_pence: int


class Threshold(BaseModel):
    limit_pence: int
    so_far_pence: int
    over: bool
    note: str


class DriverSummary(BaseModel):
    tax_year: str
    start: date
    end: date
    gross_pence: int
    commission_pence: int
    other_costs_pence: int
    mileage_allowance_pence: int
    mileage_claimed_pence: int
    business_miles: float
    after_costs_pence: int  # gross less platform charges and the mileage allowance; fuel and other receipts not here
    gross_per_mile_pence: int | None
    platforms: list[PlatformYear]
    vat: Threshold
    mtd: Threshold | None
    warnings: list[str]


def _turnover(events: list[LedgerEvent]) -> int:
    """Sales in the books: 4000-4699 and 4750-4899, so not rent (47xx) or other income (49xx)."""
    total = 0
    for e in events:
        for ln in e.lines:
            code = ln.account[:4]
            if code.isdigit() and (4000 <= int(code) <= 4699 or 4750 <= int(code) <= 4899):
                total += ln.credit - ln.debit
    return total


async def summary(books: Books, tax_year: str, today: date) -> DriverSummary:
    start, end = mileage.tax_year_bounds(tax_year)
    events = await books.list_events(start, None)
    reversed_ids = {e.reverses for e in events if e.reverses}
    rows = [
        r
        for r in (out(s, reversed_ids) for s in await load_statements(books))
        if start <= r.date <= end and not r.undone
    ]
    by: dict[tuple[str, str], list[StatementOut]] = {}
    for r in rows:
        by.setdefault((r.platform, r.name), []).append(r)
    platforms = []
    for (platform, name), rs in by.items():
        gross = sum(r.gross_pence for r in rs)
        commission = sum(r.commission_pence for r in rs)
        platforms.append(
            PlatformYear(
                platform=platform,  # type: ignore[arg-type]
                name=name,
                statements=len(rs),
                gross_pence=gross,
                commission_pence=commission,
                commission_percent=round(commission * 100 / gross, 1) if gross else None,
                other_costs_pence=sum(r.other_costs_pence for r in rs),
                paid_pence=sum(r.paid_pence for r in rs),
                cash_pence=sum(r.cash_pence for r in rs),
            )
        )
    platforms.sort(key=lambda p: -p.gross_pence)
    gross = sum(p.gross_pence for p in platforms)
    commission = sum(p.commission_pence for p in platforms)
    other = sum(p.other_costs_pence for p in platforms)
    miles = await mileage.summary(books, tax_year)
    year_ago = today - timedelta(days=364)
    rolling = _turnover([e for e in await books.list_events(year_ago, today)])
    vat = Threshold(
        limit_pence=VAT_THRESHOLD,
        so_far_pence=rolling,
        over=rolling > VAT_THRESHOLD,
        note="Sales in your books over the last 12 months, before commission. You must register for VAT when taxable "
        "turnover passes £90,000 in any 12 months.",
    )
    mtd = None
    if rule := MTD.get(uk_tax_year_start(start).year):
        limit, begins = rule
        so_far = _turnover([e for e in events if e.date <= end])
        mtd = Threshold(
            limit_pence=limit,
            so_far_pence=so_far,
            over=so_far > limit,
            note=f"Sales this tax year, before commission. Over £{limit // 100:,}, counting any rent you receive too, "
            f"HMRC's quarterly Income Tax updates apply to you from {begins.day} {begins:%B %Y}.",
        )
    warnings: list[str] = []
    rent = sum(s.vehicle_rent for s in await load_statements(books) if s.id in {r.id for r in rows})
    if rent and miles.allowance_pence:
        warnings.append(
            "You have both vehicle rent and a mileage allowance this year. The allowance already covers the cost of "
            "the vehicle, so for one vehicle claim one or the other."
        )
    if gross and not miles.car_van_miles and not any(v.owned_by == "business" for v in miles.vehicles):
        warnings.append("No business miles logged this tax year. Keep a mileage log, or your fuel and car receipts.")
    return DriverSummary(
        tax_year=tax_year,
        start=start,
        end=end,
        gross_pence=gross,
        commission_pence=commission,
        other_costs_pence=other,
        mileage_allowance_pence=miles.allowance_pence,
        mileage_claimed_pence=miles.claimed_pence,
        business_miles=sum(v.miles for v in miles.vehicles),
        after_costs_pence=gross - commission - other - miles.allowance_pence,
        gross_per_mile_pence=round(gross / m) if (m := sum(v.miles for v in miles.vehicles)) else None,
        platforms=platforms,
        vat=vat,
        mtd=mtd,
        warnings=warnings,
    )
