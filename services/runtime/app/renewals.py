"""Dates that run out: a private hire driver's licences, MOT and insurance, a landlord's safety certificates.

Kept in `_System/Renewals/renewals.json` in the user's own books. The user types each date from the document; code
only counts the days and says which are late or close (`state`), and the calendar sync offers them as deadlines
(app/routes_calendar.py). Accnomos does not check a licence or certificate with anyone.

How often each is usually renewed is shown as a hint, never used to work out a date: councils and Transport for London
set their own terms for licences, and rules differ between the UK nations. For private lets in England the usual
intervals are a gas safety check every 12 months and an electrical (EICR) check at least every 5 years
(nrla.org.uk landlord compliance checklist, checked 22 Dec 2026).
"""

from __future__ import annotations

import uuid
from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, Field, ValidationError, model_validator

from app.books import Books
from app.paths import RENEWALS
from app.validation import LENIENT, Day, StrictBody

FILE = f"{RENEWALS}/renewals.json"
MAX_RENEWALS = 300
SOON_DAYS = 30

Area = Literal["driver", "property"]
State = Literal["overdue", "soon", "ok"]

KINDS: dict[Area, dict[str, str]] = {
    "driver": {
        "phv_driver_licence": "Private hire driver licence",
        "phv_vehicle_licence": "Private hire vehicle licence",
        "mot": "MOT",
        "insurance": "Hire and reward insurance",
        "road_tax": "Vehicle tax",
        "driving_licence": "Driving licence photocard",
        "dbs": "DBS check",
        "medical": "Medical",
        "other": "Something else",
    },
    "property": {
        "gas_safety": "Gas safety record",
        "eicr": "Electrical safety report (EICR)",
        "epc": "Energy Performance Certificate (EPC)",
        "insurance": "Landlord insurance",
        "licence": "Property licence (HMO or selective)",
        "smoke_alarms": "Smoke and carbon monoxide alarm check",
        "other": "Something else",
    },
}


class RenewalError(ValueError):
    """A change the file cannot take (the route answers 409)."""


class RenewalIn(StrictBody):
    area: Area
    kind: str = Field(max_length=40)
    label: str | None = Field(default=None, max_length=80)  # None: the kind's own name
    property_id: str | None = Field(default=None, max_length=40)
    due: Day
    note: str | None = Field(default=None, max_length=200)  # e.g. the licence number

    @model_validator(mode="after")
    def _known(self) -> RenewalIn:
        if self.kind not in KINDS[self.area]:
            raise ValueError(f"kind is one of: {', '.join(KINDS[self.area])}")
        if self.area == "driver" and self.property_id:
            raise ValueError("a driver's document is not on a property")
        self.label = " ".join((self.label or "").split()) or KINDS[self.area][self.kind]
        return self


class Renewal(RenewalIn):
    id: str


class RenewalOut(Renewal):
    days_left: int  # negative: that many days late
    state: State


def view(r: Renewal, today: date) -> RenewalOut:
    left = (r.due - today).days
    state: State = "overdue" if left < 0 else "soon" if left <= SOON_DAYS else "ok"
    return RenewalOut(**r.model_dump(), days_left=left, state=state)


async def load(books: Books) -> list[Renewal]:
    """Soonest first; a hand-edited row that no longer parses is skipped."""
    raw = await books.read_json(FILE, [])
    out: list[Renewal] = []
    for item in raw if isinstance(raw, list) else []:
        try:
            out.append(Renewal.model_validate(item, **LENIENT))
        except ValidationError:
            continue
    return sorted(out, key=lambda r: (r.due, r.label or ""))


async def save(books: Books, body: RenewalIn, user: str, renewal_id: str | None = None) -> Renewal:
    """Add one, or replace `renewal_id` (KeyError when there is no such one)."""
    if body.property_id:
        from app import property as pr

        if body.property_id not in {p.id for p in await pr.load_properties(books)}:
            raise RenewalError("no such property")
    out = Renewal(**body.model_dump(), id=renewal_id or uuid.uuid4().hex[:12])

    def change(raw: Any) -> Any:
        rows = raw if isinstance(raw, list) else []
        if renewal_id is None:
            if len(rows) >= MAX_RENEWALS:
                raise RenewalError(f"at most {MAX_RENEWALS} dates")
            return [*rows, out.model_dump(mode="json")]
        if not any(isinstance(r, dict) and r.get("id") == renewal_id for r in rows):
            raise KeyError(renewal_id)
        return [out.model_dump(mode="json") if isinstance(r, dict) and r.get("id") == renewal_id else r for r in rows]

    await books._update_json(FILE, [], change)
    await books.audit(f"user:{user}", "renewal_saved", {"renewal": out.id, "label": out.label, "due": str(out.due)})
    return out


async def delete(books: Books, renewal_id: str, user: str) -> None:
    def change(raw: Any) -> Any:
        rows = raw if isinstance(raw, list) else []
        kept = [r for r in rows if not (isinstance(r, dict) and r.get("id") == renewal_id)]
        if len(kept) == len(rows):
            raise KeyError(renewal_id)
        return kept

    await books._update_json(FILE, [], change)
    await books.audit(f"user:{user}", "renewal_deleted", {"renewal": renewal_id})


class KindOut(BaseModel):
    area: Area
    kind: str
    label: str


def kinds() -> list[KindOut]:
    return [KindOut(area=a, kind=k, label=v) for a, rows in KINDS.items() for k, v in rows.items()]
