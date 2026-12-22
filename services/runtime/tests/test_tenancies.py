"""Tenants, rent due and rent received (app/tenancies.py, /property/tenancies)."""

from __future__ import annotations

from datetime import date

import pytest
from fastapi.testclient import TestClient

from accnomos_connectors import FakeStorageProvider
from app import tenancies as tn
from app.books import Books

H = {"X-Graph-Token": "tok", "X-User": "lee@example.co.uk"}
TODAY = date(2026, 10, 28)


@pytest.fixture
def books() -> Books:
    return Books(FakeStorageProvider())


@pytest.fixture
def client(books: Books, monkeypatch: pytest.MonkeyPatch):
    from app import routes_tenancies
    from app.main import app
    from app.routes_books import get_books

    async def override() -> Books:
        return books

    monkeypatch.setattr(routes_tenancies, "current_date", lambda: TODAY)
    app.dependency_overrides[get_books] = override
    yield TestClient(app)
    app.dependency_overrides.clear()


def _prop(client: TestClient, name: str = "Flat 1") -> str:
    return client.post("/property/properties", headers=H, json={"name": name}).json()["id"]


def _tenancy(client: TestClient, pid: str, **kw) -> dict:
    body = {"property_id": pid, "tenant": "Ana Reis", "rent_pence": 95_000, "track_from": "2026-08-01", **kw}
    r = client.post("/property/tenancies", headers=H, json=body)
    assert r.status_code == 201, r.text
    return r.json()


def _book(client: TestClient) -> dict:
    return client.get("/property/tenancies", headers=H).json()


def _rent(client: TestClient, tid: str, day: str, pence: int = 95_000) -> str:
    r = client.post(f"/property/tenancies/{tid}/rent", headers=H, json={"date": day, "amount_pence": pence})
    assert r.status_code == 201, r.text
    return r.json()["event_id"]


def _days(**kw) -> list[str]:
    t = tn.TenancyIn.model_validate({"property_id": "p", "tenant": "A", "rent_pence": 1, **kw}, strict=False)
    return [str(d) for d in tn.due_dates(t, date(2027, 3, 31))]


def test_rent_days() -> None:
    assert _days(track_from="2026-12-31") == ["2026-12-31", "2027-01-31", "2027-02-28", "2027-03-31"]
    assert _days(track_from="2027-03-01", frequency="four_weekly") == ["2027-03-01", "2027-03-29"]
    assert _days(track_from="2027-03-10", frequency="weekly", end="2027-03-20") == ["2027-03-10", "2027-03-17"]
    assert _days(track_from="2026-11-15", frequency="quarterly") == ["2026-11-15", "2027-02-15"]
    assert _days(track_from="2027-04-01") == []


def test_arrears_follow_the_rent_in_the_books(client: TestClient) -> None:
    t = _tenancy(client, _prop(client), owed_before_pence=5_000)
    _rent(client, t["id"], "2026-07-30")  # two days early
    event = _rent(client, t["id"], "2026-09-02")
    got = _book(client)["tenancies"][0]
    assert got["due_pence"] == 5_000 + 3 * 95_000 and got["received_pence"] == 190_000
    assert got["balance_pence"] == 100_000 and _book(client)["arrears_pence"] == 100_000
    assert (got["last_due"], got["next_due"], got["property_name"]) == ("2026-10-01", "2026-11-01", "Flat 1")
    # Rent typed as an ordinary property entry counts for the only tenant.
    entry = {"property_id": t["property_id"], "date": "2026-10-03", "category": "rents", "description": "October"}
    client.post("/property/entries", headers=H, json={**entry, "amount_pence": 95_000})
    assert _book(client)["arrears_pence"] == 5_000
    # A bill on the property does not, and an undo takes the rent off again.
    client.post("/property/entries", headers=H, json={**entry, "category": "repairs", "amount_pence": 5_000})
    assert client.post(f"/books/undo/{event}", headers=H).status_code == 200
    assert _book(client)["arrears_pence"] == 100_000


def test_two_tenants_share_a_property(client: TestClient) -> None:
    pid = _prop(client)
    a, b = _tenancy(client, pid), _tenancy(client, pid, tenant="Ben Cole", rent_pence=60_000)
    _rent(client, a["id"], "2026-08-01")
    entry = {"property_id": pid, "date": "2026-08-03", "category": "rents", "description": "Rent"}
    event = client.post("/property/entries", headers=H, json={**entry, "amount_pence": 60_000}).json()["event_id"]
    book = _book(client)
    assert [u["event_id"] for u in book["unassigned"]] == [event]
    assert {t["tenant"]: t["received_pence"] for t in book["tenancies"]} == {"Ana Reis": 95_000, "Ben Cole": 0}
    assert client.put(f"/property/tenancies/{b['id']}/rent/{event}", headers=H).status_code == 204
    book = _book(client)
    assert book["unassigned"] == [] and {t["received_pence"] for t in book["tenancies"]} == {95_000, 60_000}
    other = _tenancy(client, _prop(client, "House"), tenant="Cy")
    assert client.put(f"/property/tenancies/{other['id']}/rent/{event}", headers=H).status_code == 409
    assert client.put(f"/property/tenancies/{b['id']}/rent/nope", headers=H).status_code == 404


def test_deposit_reminder_and_ended_tenancy(client: TestClient) -> None:
    pid = _prop(client)
    t = _tenancy(client, pid, deposit_pence=109_600, deposit_received="2026-08-01", end="2026-09-30")
    got = _book(client)["tenancies"][0]
    assert "31 August 2026" in got["deposit_warning"] and "ended" in got["deposit_warning"]
    assert got["current"] is False and got["next_due"] is None and got["due_pence"] == 190_000
    body = {k: t[k] for k in ("property_id", "tenant", "rent_pence", "track_from", "deposit_pence")}
    r = client.put(f"/property/tenancies/{t['id']}", headers=H, json={**body, "deposit_scheme": "DPS 1234"})
    assert r.status_code == 200
    assert _book(client)["tenancies"][0]["deposit_warning"] is None
    assert client.put("/property/tenancies/nope", headers=H, json=body).status_code == 404
    assert client.delete(f"/property/tenancies/{t['id']}", headers=H).status_code == 204
    assert client.delete(f"/property/tenancies/{t['id']}", headers=H).status_code == 404
    assert client.post("/property/tenancies", headers=H, json={**body, "property_id": "x"}).status_code == 409
