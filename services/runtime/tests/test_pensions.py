"""The user's own pensions (app/pensions.py, /pensions/*)."""

from __future__ import annotations

from datetime import date

import pytest
from fastapi.testclient import TestClient

from accnomos_connectors import FakeStorageProvider
from accnomos_ledger import BankLine
from app import pensions as pn
from app.books import Books

H = {"X-Graph-Token": "tok", "X-User": "lee@example.co.uk"}
TODAY = date(2026, 10, 28)


@pytest.fixture
def books() -> Books:
    return Books(FakeStorageProvider())


@pytest.fixture
def client(books: Books, monkeypatch: pytest.MonkeyPatch):
    from app import routes_pensions
    from app.main import app
    from app.routes_books import get_books

    async def override() -> Books:
        return books

    monkeypatch.setattr(routes_pensions, "current_date", lambda: TODAY)
    app.dependency_overrides[get_books] = override
    yield TestClient(app)
    app.dependency_overrides.clear()


def _pot(client: TestClient, name: str = "My SIPP", **kw) -> str:
    r = client.post("/pensions/pots", headers=H, json={"name": name, **kw})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _pay(client: TestClient, pot: str, pence: int, day: str = "2026-06-01", **kw):
    return client.post("/pensions/contributions", headers=H, json={"pot_id": pot, "date": day, "pence": pence, **kw})


def _year(client: TestClient, q: str = "") -> dict:
    return client.get(f"/pensions{q}", headers=H).json()


def test_relief_is_added_only_where_the_provider_adds_it() -> None:
    assert pn.relief_added(8_000, "me", "relief_at_source") == 2_000
    assert pn.relief_added(8_000, "me", "net_pay") == 0
    assert pn.relief_added(8_000, "employer", "relief_at_source") == 0


async def test_the_year_against_the_allowance(client: TestClient, books: Books) -> None:
    sipp, work = _pot(client), _pot(client, "Work", kind="workplace", relief="net_pay")
    assert _pay(client, sipp, 800_000).status_code == 201
    _pay(client, sipp, 80_000, "2026-04-05")  # last tax year
    _pay(client, work, 100_000)
    _pay(client, work, 60_000, by="employer")
    y = _year(client)
    assert y["tax_year"] == "2026-27" and y["paid_pence"] == 900_000 and y["relief_added_pence"] == 200_000
    assert y["employer_pence"] == 60_000 and y["counted_pence"] == 1_160_000
    assert y["allowance_pence"] == 6_000_000 and y["left_pence"] == 4_840_000 and y["warnings"] == []
    assert y["self_assessment_gross_pence"] == 1_000_000
    assert _year(client, "?tax_year=2025-26")["paid_pence"] == 80_000
    assert await books.list_events() == []  # records only

    r = client.put(
        "/pensions/settings", headers=H, json={"carry_forward": {"2026-27": 500_000}, "earnings": {"2026-27": 900_000}}
    )
    assert r.status_code == 200
    y = _year(client)
    assert y["allowance_pence"] == 6_500_000 and any("more than your earnings" in w for w in y["warnings"])
    client.put("/pensions/settings", headers=H, json={"flexibly_accessed": True, "carry_forward": {"2026-27": 500_000}})
    y = _year(client)
    assert y["allowance_pence"] == 1_000_000 and y["left_pence"] == -160_000
    assert any("excess" in w for w in y["warnings"])
    assert any("2026-27" in w for w in _year(client, "?tax_year=2027-28")["warnings"])
    assert client.put("/pensions/settings", headers=H, json={"earnings": {"2026": 1}}).status_code == 422


def test_defined_benefit_payments_are_left_out_of_the_allowance(client: TestClient) -> None:
    _pay(client, _pot(client, "NHS", kind="defined_benefit", relief="net_pay"), 300_000)
    y = _year(client)
    assert y["counted_pence"] == 0 and y["paid_pence"] == 300_000
    assert any("defined benefit" in w for w in y["warnings"])


def test_pots_values_and_removal(client: TestClient) -> None:
    pot = _pot(client)
    for day, pence in (("2026-09-01", 2_000_000), ("2026-03-01", 1_800_000), ("2026-09-01", 2_100_000)):
        assert client.post(f"/pensions/pots/{pot}/value", headers=H, json={"date": day, "pence": pence}).is_success
    y = _year(client)
    assert y["total_value_pence"] == 2_100_000 and len(y["pots"][0]["values"]) == 2
    paid = _pay(client, pot, 10_000).json()["id"]
    assert client.delete(f"/pensions/pots/{pot}", headers=H).status_code == 409
    r = client.put(f"/pensions/pots/{pot}", headers=H, json={"name": "Old SIPP", "closed": True})
    assert r.status_code == 200 and len(r.json()["values"]) == 2  # an edit keeps its values
    assert _year(client)["total_value_pence"] == 0
    assert client.delete(f"/pensions/contributions/{paid}", headers=H).status_code == 204
    assert client.delete(f"/pensions/contributions/{paid}", headers=H).status_code == 404
    assert client.delete(f"/pensions/pots/{pot}", headers=H).status_code == 204
    assert _pay(client, pot, 1).status_code == 404


def test_payments_on_the_bank_statement_are_suggested(
    client: TestClient, books: Books, monkeypatch: pytest.MonkeyPatch
) -> None:
    def line(i: str, pence: int, text: str, day: date = date(2026, 6, 3)) -> BankLine:
        return BankLine(id=i, date=day, amount_pence=pence, description=text, source_file="x.csv")

    async def stored() -> list[BankLine]:
        return [
            line("a", -20_000, "DD PENSIONBEE LTD"),
            line("b", 20_000, "PENSIONBEE REFUND"),
            line("c", -20_000, "TESCO"),
            line("d", -20_000, "PENSIONBEE", date(2026, 7, 3)),
        ]

    monkeypatch.setattr(books, "stored_bank_lines", stored)
    pot = _pot(client, "PensionBee", bank_text="pensionbee")
    assert [s["bank_line_id"] for s in _year(client)["suggestions"]] == ["d", "a"]
    assert _pay(client, pot, 20_000, "2026-06-03", bank_line_id="a").status_code == 201
    assert _pay(client, pot, 20_000, "2026-06-03", bank_line_id="a").status_code == 409
    _pay(client, pot, 20_000, "2026-07-03")  # the same payment typed by hand
    assert _year(client)["suggestions"] == []
