"""/property/tenancies: tenants, rent due and rent received (app/tenancies.py). Same headers as /books/*.

GET    /property/tenancies                    every tenancy with its rent due, received and owed; rent to place
POST   /property/tenancies                    add one;  PUT /{id} replaces it;  DELETE /{id} removes it
POST   /property/tenancies/{id}/rent          rent in from this tenant (posts one property entry)
PUT    /property/tenancies/{id}/rent/{event}  say that a rent entry already in the books is from this tenant
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app import property as pr
from app import tenancies as tn
from app.books import Books
from app.books import today as current_date
from app.routes_books import get_books, require_uk, require_user

router = APIRouter(prefix="/property/tenancies", tags=["property"], dependencies=[require_uk()])


@router.get("", response_model=tn.RentBook)
async def rent_book(books: Books = Depends(get_books)) -> tn.RentBook:
    return await tn.rent_book(books, current_date())


async def _save(books: Books, body: tn.TenancyIn, user: str, tenancy_id: str | None) -> tn.Tenancy:
    try:
        return await tn.save(books, body, user, tenancy_id)
    except KeyError as exc:
        raise HTTPException(404, "No such tenancy") from exc
    except tn.TenancyError as exc:
        raise HTTPException(409, str(exc)) from exc


@router.post("", response_model=tn.Tenancy, status_code=201)
async def add(body: tn.TenancyIn, books: Books = Depends(get_books), user: str = Depends(require_user)) -> tn.Tenancy:
    return await _save(books, body, user, None)


@router.put("/{tenancy_id}", response_model=tn.Tenancy)
async def replace(
    tenancy_id: str, body: tn.TenancyIn, books: Books = Depends(get_books), user: str = Depends(require_user)
) -> tn.Tenancy:
    return await _save(books, body, user, tenancy_id)


@router.delete("/{tenancy_id}", status_code=204)
async def remove(tenancy_id: str, books: Books = Depends(get_books), user: str = Depends(require_user)) -> None:
    try:
        await tn.delete(books, tenancy_id, user)
    except KeyError as exc:
        raise HTTPException(404, "No such tenancy") from exc


class RentOut(BaseModel):
    event_id: str


@router.post("/{tenancy_id}/rent", response_model=RentOut, status_code=201)
async def rent_in(
    tenancy_id: str, body: tn.RentIn, books: Books = Depends(get_books), user: str = Depends(require_user)
) -> RentOut:
    try:
        return RentOut(event_id=await tn.receive(books, tenancy_id, body, user))
    except KeyError as exc:
        raise HTTPException(404, "No such tenancy") from exc
    except (tn.TenancyError, pr.PropertyError) as exc:
        raise HTTPException(409, str(exc)) from exc


@router.put("/{tenancy_id}/rent/{event_id}", status_code=204)
async def assign(
    tenancy_id: str, event_id: str, books: Books = Depends(get_books), user: str = Depends(require_user)
) -> None:
    try:
        await tn.assign(books, event_id, tenancy_id, user)
    except (KeyError, FileNotFoundError) as exc:
        raise HTTPException(404, "No such tenancy or entry") from exc
    except tn.TenancyError as exc:
        raise HTTPException(409, str(exc)) from exc
