"""Private hire drivers (app/driver.py, /driver/*): statements into the ledger, the hold on emailed statements, the
reader, the year's figures; and the renewal dates drivers and landlords share (app/renewals.py)."""

from __future__ import annotations

import json
from datetime import date

import httpx
import pytest
from fastapi.testclient import TestClient

from accnomos_connectors import FakeStorageProvider
from accnomos_ledger import LedgerEvent, Line
from app import driver as dr
from app import inbox
from app.ai.config import AiConfig
from app.books import Books, now
from app.paths import DRIVER_STATEMENTS, INBOX

USER = "dee@example.co.uk"
H = {"X-Graph-Token": "tok", "X-User": USER}
TODAY = date(2026, 10, 28)
ADDLEE = "2026-10-21_addisonlee.com_driver-invoice.pdf"

WEEK = {
    "platform": "uber",
    "period_start": "2026-10-12",
    "period_end": "2026-10-18",
    "paid_on": "2026-10-20",
    "fares": 90_000,
    "tips": 2_500,
    "bonuses": 1_500,
    "commission": 22_500,
    "tolls": 1_200,
    "pension": 1_800,
    "paid": 68_500,
}


@pytest.fixture
def fake() -> FakeStorageProvider:
    return FakeStorageProvider()


@pytest.fixture
async def books(fake: FakeStorageProvider) -> Books:
    return Books(fake)


@pytest.fixture
def client(books: Books, monkeypatch: pytest.MonkeyPatch):
    from app import routes_driver, routes_renewals
    from app.main import app
    from app.routes_books import get_books

    async def override() -> Books:
        return books

    monkeypatch.setattr(routes_driver, "current_date", lambda: TODAY)
    monkeypatch.setattr(routes_renewals, "current_date", lambda: TODAY)
    app.dependency_overrides[get_books] = override
    c = TestClient(app)
    r = c.put("/profile", headers=H, json={"kind": "sole_trader", "name": "Dee Driver"})
    assert r.status_code == 200, r.text
    yield c
    app.dependency_overrides.clear()


def _balances(events: list[LedgerEvent]) -> dict[str, int]:
    out: dict[str, int] = {}
    for e in events:
        for ln in e.lines:
            out[ln.account] = out.get(ln.account, 0) + ln.debit - ln.credit
    return {k: v for k, v in out.items() if v}


async def test_a_statement_posts_the_fares_and_the_commission_not_just_the_payout(
    client: TestClient, books: Books
) -> None:
    r = client.post("/driver/statements", headers=H, json=WEEK)
    assert r.status_code == 201, r.text
    got = r.json()
    assert got["gross_pence"] == 94_000 and got["date"] == "2026-10-20" and got["undone"] is False
    events = await books.list_events()
    assert len(events) == 1 and events[0].date == date(2026, 10, 20) and events[0].counterparty == "Uber"
    assert _balances(events) == {
        "4000 Sales": -94_000,
        "5410 Platform commission": 22_500,
        "7400 Travel": 1_200,
        "3000 Drawings": 1_800,
        "1200 Bank": 68_500,
    }


async def test_cash_fares_are_their_own_entry_so_the_payout_still_matches_the_bank(
    client: TestClient, books: Books
) -> None:
    body = {**WEEK, "cash": 10_000, "paid": 58_500}
    assert client.post("/driver/statements", headers=H, json=body).status_code == 201
    events = await books.list_events()
    assert len(events) == 2
    payout = next(e for e in events if any(ln.account == "1200 Bank" for ln in e.lines))
    assert not any(ln.account == "1210 Cash" for ln in payout.lines)
    total = _balances(events)
    assert total["1210 Cash"] == 10_000 and total["1200 Bank"] == 58_500 and total["4000 Sales"] == -94_000


def test_a_statement_that_does_not_add_up_is_refused_with_the_difference(client: TestClient) -> None:
    r = client.post("/driver/statements", headers=H, json={**WEEK, "paid": 68_400})
    assert r.status_code == 422 and "£1.00" in r.text
    assert client.post("/driver/statements", headers=H, json={**WEEK, "period_end": "2026-12-30"}).status_code == 422
    other = client.post("/driver/statements", headers=H, json={**WEEK, "platform": "other"})
    assert other.status_code == 422 and "which operator" in other.text


async def test_the_same_week_cannot_go_in_twice_until_it_is_undone(client: TestClient, books: Books) -> None:
    first = client.post("/driver/statements", headers=H, json={**WEEK, "cash": 10_000, "paid": 58_500}).json()
    overlap = {**WEEK, "period_start": "2026-10-18", "period_end": "2026-10-24"}
    again = client.post("/driver/statements", headers=H, json=overlap)
    assert again.status_code == 409 and "already recorded" in again.json()["detail"]
    assert client.post("/driver/statements", headers=H, json={**WEEK, "platform": "bolt"}).status_code == 201
    r = client.post(f"/driver/statements/{first['id']}/undo", headers=H)
    assert r.status_code == 200 and r.json()["undone"] is True, r.text
    assert client.post(f"/driver/statements/{first['id']}/undo", headers=H).status_code == 409
    assert client.post("/driver/statements/nope/undo", headers=H).status_code == 404
    assert client.post("/driver/statements", headers=H, json=WEEK).status_code == 201
    assert _balances(await books.list_events())["4000 Sales"] == -94_000 * 2  # Bolt's and the second Uber one
    rows = client.get("/driver/statements?tax_year=2026-27", headers=H).json()
    assert [r["undone"] for r in rows].count(True) == 1 and len(rows) == 3


def test_a_vat_registered_profile_is_refused(client: TestClient) -> None:
    client.put("/profile", headers=H, json={"kind": "company", "name": "Dee Ltd", "settings": {"vat_registered": True}})
    r = client.post("/driver/statements", headers=H, json=WEEK)
    assert r.status_code == 409 and "VAT" in r.json()["detail"]


@pytest.mark.parametrize(
    ("name", "platform"),
    [
        (ADDLEE, "addison_lee"),
        ("2026-10-20_mail.uber.com_Your weekly earnings statement.eml.txt", "uber"),
        ("2026-11-02_bolt.eu_monthly-report.pdf", "bolt"),
        ("Addison Lee week 42.pdf", "addison_lee"),
        ("Driver statement week 42.pdf", "other"),
        ("Driver statement uber oct.pdf", "uber"),
        ("2026-10-20_uber.com_Your Tuesday evening trip with Uber.eml.txt", None),
        ("2026-10-20_uber.com_Your Uber Eats order.eml.txt", None),
        ("Screwfix nuts and bolts.pdf", None),
        ("2026-10-20_screwfix.com_invoice.pdf", None),
    ],
)
def test_platform_of_a_file(name: str, platform: str | None) -> None:
    assert dr.platform_of(name) == platform


async def test_emailed_statements_wait_on_the_driving_page_only_when_it_is_on(
    client: TestClient, books: Books, fake: FakeStorageProvider
) -> None:
    await fake.write(f"{INBOX}/{ADDLEE}", b"%PDF-1.4 x")
    await fake.write(f"{INBOX}/2026-10-20_screwfix.com_invoice.pdf", b"%PDF-1.4 y")
    names = {posix.rsplit("/", 1)[-1] for posix in await _waiting(books)}
    assert ADDLEE in names and client.get("/driver/inbox", headers=H).json() == []  # off: nothing changes
    assert client.put("/driver/settings", headers=H, json={"driver_mode": True}).json() == {"driver_mode": True}
    assert [f["name"] for f in client.get("/driver/inbox", headers=H).json()] == [ADDLEE]
    assert {p.rsplit("/", 1)[-1] for p in await _waiting(books)} == {"2026-10-20_screwfix.com_invoice.pdf"}
    # "Not my earnings": it goes back to the ordinary reader
    assert client.post("/driver/inbox/release", headers=H, json={"name": ADDLEE}).status_code == 204
    assert client.get("/driver/inbox", headers=H).json() == []
    assert len(await _waiting(books)) == 2


async def _waiting(books: Books) -> list[str]:
    return [f.path for f in await inbox.waiting(books)]


READ = {
    "is_statement": True,
    "platform": "addison_lee",
    "platform_name": "Addison Lee",
    "period_start": "2026-10-12",
    "period_end": "2026-10-18",
    "paid_on": "2026-10-23",
    "reference": "DI-4471",
    "fares": 812.4,
    "tips": 10,
    "bonuses": 0,
    "commission": 0,
    "tolls": 0,
    "vehicle_rent": 220,
    "other_costs": 5.4,
    "pension": 0,
    "cash": 0,
    "paid": 597,
    "confidence": 0.93,
}


async def test_reading_an_emailed_invoice_fills_the_form_and_saving_files_it(
    client: TestClient, books: Books, fake: FakeStorageProvider, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[dict] = []

    async def fake_post(messages, cfg, name="", schema=None) -> str:
        calls.append({"messages": messages, "name": name, "schema": schema})
        return json.dumps(READ)

    monkeypatch.setattr("app.ai.driver_read._post", fake_post)
    monkeypatch.setattr(
        "app.routes_driver.ai_config_from_request",
        lambda _r: AiConfig(base_url="http://ai.test/v1", model="m", mode="key"),
    )
    name = ADDLEE.replace(".pdf", ".eml.txt")
    await fake.write(f"{INBOX}/{name}", b"Driver invoice DI-4471 week 12/10/2026 to 18/10/2026 jobs 812.40")
    assert client.post("/driver/read", headers=H, json={"name": name}).status_code == 409  # the pages are off
    client.put("/driver/settings", headers=H, json={"driver_mode": True})
    r = client.post("/driver/read", headers=H, json={"name": name})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["platform"] == "addison_lee" and d["period_end"] == "2026-10-18" and d["amounts"]["fares"] == 81_240
    assert d["difference_pence"] == 0 and d["problems"] == []
    assert client.post("/driver/read", headers=H, json={"name": name}).json() == d and len(calls) == 1  # once only
    assert await books.list_events() == []  # reading posts nothing
    body = {k: d[k] for k in ("platform", "period_start", "period_end", "paid_on", "reference")}
    r = client.post("/driver/statements", headers=H, json={**body, **d["amounts"], "file": name})
    assert r.status_code == 201, r.text
    assert r.json()["filed_path"] == f"{DRIVER_STATEMENTS}/{name}"
    assert client.get("/driver/inbox", headers=H).json() == []
    assert _balances(await books.list_events())["7300 Motor expenses"] == 22_000
    assert client.post("/driver/read", headers=H, json={"name": "../x.pdf"}).status_code == 404


def test_a_reading_that_does_not_add_up_says_so() -> None:
    from app.ai.driver_read import DriverReading

    d = dr.to_draft(DriverReading.model_validate({**READ, "paid": 500, "period_start": None}), "x.pdf")
    assert d.difference_pence == 9_700
    assert any("£97.00" in p for p in d.problems) and any("dates" in p for p in d.problems)
    d = dr.to_draft(DriverReading.model_validate({**READ, "is_statement": False}), "x.pdf")
    assert any("does not look like" in p for p in d.problems)


async def test_the_reader_sends_its_own_schema(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.ai import property_read
    from app.ai.driver_read import read_driver_statement

    sent: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(json.loads(request.content))
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(READ)}}]})

    real = httpx.AsyncClient
    monkeypatch.setattr(property_read.httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(handler)))
    cfg = AiConfig(base_url="http://ai.test/v1", model="m", mode="key")
    got = await read_driver_statement(None, None, cfg, text="week 42")
    assert got.platform == "addison_lee" and got.fares == 812.4
    schema = sent[0]["response_format"]["json_schema"]
    assert schema["name"] == "driver_statement" and "commission" in schema["schema"]["properties"]


async def test_the_year(client: TestClient, books: Books) -> None:
    client.post("/driver/statements", headers=H, json=WEEK)
    client.post(
        "/driver/statements",
        headers=H,
        json={
            "platform": "addison_lee",
            "period_start": "2026-10-12",
            "period_end": "2026-10-18",
            "fares": 60_000,
            "vehicle_rent": 20_000,
            "paid": 40_000,
        },
    )
    s = client.get("/driver/summary", headers=H).json()
    assert s["tax_year"] == "2026-27" and s["gross_pence"] == 154_000 and s["commission_pence"] == 22_500
    assert [p["name"] for p in s["platforms"]] == ["Uber", "Addison Lee"]
    assert s["platforms"][0]["commission_percent"] == 23.9
    assert s["other_costs_pence"] == 21_200 and s["after_costs_pence"] == 154_000 - 22_500 - 21_200
    assert s["vat"]["so_far_pence"] == 154_000 and s["vat"]["over"] is False
    assert s["mtd"]["limit_pence"] == 2_000_000 and "6 April 2028" in s["mtd"]["note"]
    assert any("No business miles" in w for w in s["warnings"])
    # Fares booked another way count towards the VAT limit too; rent does not.
    await books.post_event(
        LedgerEvent(
            kind="sale",
            date=date(2026, 9, 1),
            lines=[
                Line(account="1200 Bank", debit=9_500_000),
                Line(account="4000 Sales", credit=9_000_000),
                Line(account="4700 Property: rents", credit=500_000),
            ],
            approved_by=USER,
            approved_at=now(),
        )
    )
    s = client.get("/driver/summary?tax_year=2026-27", headers=H).json()
    assert s["vat"]["so_far_pence"] == 9_154_000 and s["vat"]["over"] is True and s["mtd"]["over"] is True
    assert client.get("/driver/summary?tax_year=2026-29", headers=H).status_code == 422


def test_renewal_dates(client: TestClient) -> None:
    def add(**kw) -> dict:
        r = client.post("/renewals", headers=H, json={"area": "driver", **kw})
        assert r.status_code == 201, r.text
        return r.json()

    late = add(kind="mot", due="2026-10-20")
    soon = add(kind="phv_driver_licence", due="2026-11-27")
    ok = add(kind="insurance", due="2027-03-01", label="Zego policy")
    assert (late["state"], late["days_left"], late["label"]) == ("overdue", -8, "MOT")
    assert soon["state"] == "soon" and ok["state"] == "ok" and ok["label"] == "Zego policy"
    rows = client.get("/renewals?area=driver", headers=H).json()
    assert [r["id"] for r in rows] == [late["id"], soon["id"], ok["id"]]
    assert client.get("/renewals?area=property", headers=H).json() == []
    r = client.put(f"/renewals/{late['id']}", headers=H, json={"area": "driver", "kind": "mot", "due": "2027-10-19"})
    assert r.status_code == 200 and r.json()["state"] == "ok"
    bad = {"area": "driver", "kind": "gas_safety", "due": "2027-01-01"}
    assert client.post("/renewals", headers=H, json=bad).status_code == 422
    gone = {"area": "property", "kind": "gas_safety", "due": "2027-01-01", "property_id": "nope"}
    assert client.post("/renewals", headers=H, json=gone).status_code == 409
    assert client.delete(f"/renewals/{ok['id']}", headers=H).status_code == 204
    assert client.delete(f"/renewals/{ok['id']}", headers=H).status_code == 404
    assert {k["area"] for k in client.get("/renewals/kinds", headers=H).json()} == {"driver", "property"}


async def test_renewals_reach_the_calendar(client: TestClient, books: Books) -> None:
    from app.routes_calendar import wanted_deadlines
    from app.vat_cycle import VatCycle

    r = client.post("/renewals", headers=H, json={"area": "driver", "kind": "mot", "due": "2026-11-20"})
    client.post("/renewals", headers=H, json={"area": "driver", "kind": "dbs", "due": "2026-10-01"})  # past
    wanted = await wanted_deadlines(books, TODAY, VatCycle(start_month=1, months=3, assumed=True))
    ours = [w for w in wanted if w.key.startswith("deadline:renewal:")]
    assert [(w.key, w.title, w.day) for w in ours] == [
        (f"deadline:renewal:{r.json()['id']}", "MOT runs out", date(2026, 11, 20))
    ]
