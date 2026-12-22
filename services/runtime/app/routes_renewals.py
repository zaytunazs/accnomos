"""/renewals: dates that run out, for drivers and landlords (app/renewals.py). Same headers as /books/*.

GET    /renewals?area=      soonest first, each with the days left and overdue / soon / ok
GET    /renewals/kinds      the documents each area offers
POST   /renewals            add one;  PUT /renewals/{id} replaces one;  DELETE /renewals/{id}
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from app import renewals as rn
from app.books import Books
from app.books import today as current_date
from app.routes_books import get_books, require_user

router = APIRouter(prefix="/renewals", tags=["renewals"])


@router.get("", response_model=list[rn.RenewalOut])
async def list_renewals(area: rn.Area | None = None, books: Books = Depends(get_books)) -> list[rn.RenewalOut]:
    today = current_date()
    return [rn.view(r, today) for r in await rn.load(books) if area is None or r.area == area]


@router.get("/kinds", response_model=list[rn.KindOut])
async def list_kinds(_books: Books = Depends(get_books)) -> list[rn.KindOut]:
    return rn.kinds()


async def _save(books: Books, body: rn.RenewalIn, user: str, renewal_id: str | None) -> rn.RenewalOut:
    try:
        return rn.view(await rn.save(books, body, user, renewal_id), current_date())
    except KeyError as exc:
        raise HTTPException(404, "No such date") from exc
    except rn.RenewalError as exc:
        raise HTTPException(409, str(exc)) from exc


@router.post("", response_model=rn.RenewalOut, status_code=201)
async def add(
    body: rn.RenewalIn, books: Books = Depends(get_books), user: str = Depends(require_user)
) -> rn.RenewalOut:
    return await _save(books, body, user, None)


@router.put("/{renewal_id}", response_model=rn.RenewalOut)
async def replace(
    renewal_id: str, body: rn.RenewalIn, books: Books = Depends(get_books), user: str = Depends(require_user)
) -> rn.RenewalOut:
    return await _save(books, body, user, renewal_id)


@router.delete("/{renewal_id}", status_code=204)
async def remove(renewal_id: str, books: Books = Depends(get_books), user: str = Depends(require_user)) -> None:
    try:
        await rn.delete(books, renewal_id, user)
    except KeyError as exc:
        raise HTTPException(404, "No such date") from exc
