"""/pensions/*: the user's own pensions (app/pensions.py). Records only. Same headers as /books/*.

GET    /pensions?tax_year=            pots, payments, the annual allowance and likely payments from the bank
PUT    /pensions/settings             flexible access, carry forward and earnings
POST   /pensions/pots                 add one;  PUT /pensions/pots/{id} replaces it;  DELETE removes an unused one
POST   /pensions/pots/{id}/value      what it is worth on a day
POST   /pensions/contributions        a payment in;  DELETE /pensions/contributions/{id}
"""

from __future__ import annotations

from collections.abc import Awaitable
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query

from app import pensions as pn
from app.books import Books
from app.books import today as current_date
from app.property import tax_year_bounds, tax_year_of
from app.routes_books import get_books, require_uk, require_user

router = APIRouter(prefix="/pensions", tags=["pensions"], dependencies=[require_uk()])

TaxYearQ = Annotated[str | None, Query(pattern=r"^20\d{2}-\d{2}$", max_length=7)]


async def _run[T](work: Awaitable[T]) -> T:
    try:
        return await work
    except KeyError as exc:
        raise HTTPException(404, "No such pension or payment") from exc
    except pn.PensionError as exc:
        raise HTTPException(409, str(exc)) from exc


@router.get("", response_model=pn.PensionYear)
async def get_year(tax_year: TaxYearQ = None, books: Books = Depends(get_books)) -> pn.PensionYear:
    year = tax_year or tax_year_of(current_date())
    try:
        tax_year_bounds(year)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return await pn.year(books, year)


@router.put("/settings", response_model=pn.SettingsIn)
async def put_settings(
    body: pn.SettingsIn, books: Books = Depends(get_books), user: str = Depends(require_user)
) -> pn.SettingsIn:
    return await _run(pn.save_settings(books, body, user))


@router.post("/pots", response_model=pn.Pot, status_code=201)
async def add_pot(body: pn.PotIn, books: Books = Depends(get_books), user: str = Depends(require_user)) -> pn.Pot:
    return await _run(pn.save_pot(books, body, user))


@router.put("/pots/{pot_id}", response_model=pn.Pot)
async def put_pot(
    pot_id: str, body: pn.PotIn, books: Books = Depends(get_books), user: str = Depends(require_user)
) -> pn.Pot:
    return await _run(pn.save_pot(books, body, user, pot_id))


@router.delete("/pots/{pot_id}", status_code=204)
async def delete_pot(pot_id: str, books: Books = Depends(get_books), user: str = Depends(require_user)) -> None:
    await _run(pn.delete_pot(books, pot_id, user))


@router.post("/pots/{pot_id}/value", response_model=pn.Pot)
async def post_value(
    pot_id: str, body: pn.ValueIn, books: Books = Depends(get_books), user: str = Depends(require_user)
) -> pn.Pot:
    return await _run(pn.set_value(books, pot_id, body, user))


@router.post("/contributions", response_model=pn.Contribution, status_code=201)
async def add_contribution(
    body: pn.ContributionIn, books: Books = Depends(get_books), user: str = Depends(require_user)
) -> pn.Contribution:
    return await _run(pn.add_contribution(books, body, user))


@router.delete("/contributions/{contribution_id}", status_code=204)
async def delete_contribution(
    contribution_id: str, books: Books = Depends(get_books), user: str = Depends(require_user)
) -> None:
    await _run(pn.delete_contribution(books, contribution_id, user))
