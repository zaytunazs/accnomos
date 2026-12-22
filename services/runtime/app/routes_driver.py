"""/driver/*: private hire drivers' earnings (app/driver.py). Same headers as /books/*; writes need `X-User`.

GET    /settings  PUT /settings        driver pages on or off
GET    /inbox                          statements waiting in 00 Inbox (from email intake, or dropped there)
POST   /inbox/release                  "Not my earnings": leave the file to Review
POST   /read                           read one with the user's AI into a draft for the form; nothing is posted
GET    /statements?tax_year=           recorded statements, newest first
POST   /statements                     record one: posts it to the books and files the document
POST   /statements/{id}/undo           reverse its entries
GET    /summary?tax_year=              the year by platform, miles, and the VAT and Making Tax Digital thresholds
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import Field

from app import driver as dr
from app.ai.config import ai_config_from_request
from app.ai.extract import ExtractionError
from app.books import Books
from app.books import today as current_date
from app.formats import FormatError
from app.mileage import MileageError, tax_year_bounds, tax_year_of
from app.paths import INBOX
from app.routes_books import get_books, require_uk, require_user
from app.validation import StrictBody, UnsafeName

router = APIRouter(prefix="/driver", tags=["driver"], dependencies=[require_uk()])

TaxYearQ = Annotated[str | None, Query(pattern=r"^20\d{2}-\d{2}$", max_length=7)]


def _year(tax_year: str | None) -> str:
    year = tax_year or tax_year_of(current_date())
    try:
        tax_year_bounds(year)
    except MileageError as exc:
        raise HTTPException(422, str(exc)) from exc
    return year


class SettingsIn(StrictBody):
    driver_mode: bool


class SettingsOut(StrictBody):
    driver_mode: bool


@router.get("/settings", response_model=SettingsOut)
async def get_settings(books: Books = Depends(get_books)) -> SettingsOut:
    return SettingsOut(driver_mode=(await dr.load_settings(books)).driver_mode)


@router.put("/settings", response_model=SettingsOut)
async def put_settings(
    body: SettingsIn, books: Books = Depends(get_books), user: str = Depends(require_user)
) -> SettingsOut:
    return SettingsOut(driver_mode=(await dr.set_mode(books, body.driver_mode, user)).driver_mode)


@router.get("/inbox", response_model=list[dr.InboxFile])
async def inbox(books: Books = Depends(get_books)) -> list[dr.InboxFile]:
    return await dr.waiting(books)


class FileBody(StrictBody):
    name: str = Field(min_length=1, max_length=200)  # a file in 00 Inbox


@router.post("/inbox/release", status_code=204)
async def release(body: FileBody, books: Books = Depends(get_books), user: str = Depends(require_user)) -> None:
    try:
        await dr.release(books, body.name, user)
    except UnsafeName as exc:
        raise HTTPException(404, f"No such file in {INBOX}") from exc


@router.post("/read", response_model=dr.Draft)
async def read(
    body: FileBody, request: Request, books: Books = Depends(get_books), user: str = Depends(require_user)
) -> dr.Draft:
    try:
        return await dr.read_document(books, body.name, ai_config_from_request(request), user)
    except (UnsafeName, FileNotFoundError) as exc:
        raise HTTPException(404, f"No such file in {INBOX}") from exc
    except FormatError as exc:
        raise HTTPException(415, str(exc)) from exc
    except ExtractionError as exc:
        raise HTTPException(502, f"Your AI could not read it: {exc}") from exc
    except dr.DriverError as exc:
        raise HTTPException(409, str(exc)) from exc


@router.get("/statements", response_model=list[dr.StatementOut])
async def statements(tax_year: TaxYearQ = None, books: Books = Depends(get_books)) -> list[dr.StatementOut]:
    start, end = tax_year_bounds(_year(tax_year))
    reversed_ids = await dr._reversed_ids(books, start)
    rows = [dr.out(s, reversed_ids) for s in await dr.load_statements(books)]
    return sorted((r for r in rows if start <= r.date <= end), key=lambda r: (r.date, r.id), reverse=True)


@router.post("/statements", response_model=dr.StatementOut, status_code=201)
async def post_statement(
    body: dr.StatementIn, books: Books = Depends(get_books), user: str = Depends(require_user)
) -> dr.StatementOut:
    try:
        return await dr.record(books, body, user)
    except UnsafeName as exc:
        raise HTTPException(422, str(exc)) from exc
    except dr.DriverError as exc:
        raise HTTPException(409, str(exc)) from exc


@router.post("/statements/{statement_id}/undo", response_model=dr.StatementOut)
async def undo_statement(
    statement_id: str, books: Books = Depends(get_books), user: str = Depends(require_user)
) -> dr.StatementOut:
    try:
        return await dr.undo(books, statement_id, user)
    except KeyError as exc:
        raise HTTPException(404, "No such statement") from exc
    except dr.DriverError as exc:
        raise HTTPException(409, str(exc)) from exc


@router.get("/summary", response_model=dr.DriverSummary)
async def summary(tax_year: TaxYearQ = None, books: Books = Depends(get_books)) -> dr.DriverSummary:
    return await dr.summary(books, _year(tax_year), current_date())
