"""The closed waiting list's owner tools (app/early_access.py)."""

from __future__ import annotations

import csv
import io
import json
import stat
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import early_access as ea
from app.main import app


@pytest.fixture
def file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "data" / "early-access.jsonl"
    monkeypatch.setenv("EARLY_ACCESS_FILE", str(path))
    return path


def test_the_list_is_closed() -> None:
    client = TestClient(app)
    for url in ("/public/early-access", "/public/sign-up"):
        assert client.post(url, json={"email": "a@example.co.uk"}).status_code == 404


def test_default_file_is_on_the_data_volume(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("EARLY_ACCESS_FILE", raising=False)
    assert ea.data_file() == Path("/data/early-access.jsonl")


def test_torn_last_line_is_skipped(file: Path) -> None:
    file.parent.mkdir(parents=True)
    file.write_text(
        json.dumps({"email": "a@example.co.uk", "at": "2026-10-01T00:00:00+00:00"}) + '\n{"email": "b@', "utf-8"
    )
    assert [r["email"] for r in ea.records(file)] == ["a@example.co.uk"]


# --- owner CLI -------------------------------------------------------------------------------------------------


CONSENT = "Email me when my place on the Accnomos waiting list comes up. I can unsubscribe any time."


@pytest.fixture
def three(file: Path) -> Path:
    file.parent.mkdir(parents=True)
    people = [("a", "=HYPERLINK(1)"), ("b", "Bea"), ("a", "Al"), ("c", "=cmd")]
    file.write_text(
        "".join(
            json.dumps(
                {
                    "email": f"{who}@example.co.uk",
                    "name": name,
                    "business_type": "company",
                    "consent": True,
                    "consent_text": CONSENT,
                    "at": f"2026-11-01T00:00:0{i}+00:00",
                }
            )
            + "\n"
            for i, (who, name) in enumerate(people)
        ),
        encoding="utf-8",
    )
    return file


def test_cli_count(three: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert ea.main(["count"]) == 0
    assert capsys.readouterr().out.strip() == "3"


def test_cli_export_csv(three: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    out = tmp_path / "out.csv"
    assert ea.main(["export", "--csv", str(out)]) == 0
    assert "exported 3 record(s)" in capsys.readouterr().err
    rows = list(csv.DictReader(out.open(encoding="utf-8")))
    assert [r["email"] for r in rows] == ["a@example.co.uk", "b@example.co.uk", "c@example.co.uk"]
    assert rows[0]["name"] == "Al" and rows[2]["name"] == "'=cmd"  # formula cells defused
    assert rows[0]["consent_text"] == CONSENT and rows[0]["first_at"]
    if sys.platform != "win32":  # Windows has no Unix permission bits; the file stays 0o666 there
        assert stat.S_IMODE(out.stat().st_mode) == 0o600


def test_cli_export_to_stdout(three: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert ea.main(["export", "--csv", "-"]) == 0
    rows = list(csv.DictReader(io.StringIO(capsys.readouterr().out)))
    assert len(rows) == 3


def test_cli_delete_erases_every_line_for_that_email(three: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert ea.main(["delete", "--email", " A@Example.co.uk "]) == 0
    assert "deleted 2 line(s)" in capsys.readouterr().out
    assert "a@example.co.uk" not in three.read_text(encoding="utf-8")
    assert [r["email"] for r in ea.records(three)] == ["b@example.co.uk", "c@example.co.uk"]
    if sys.platform != "win32":  # Windows has no Unix permission bits; the file stays 0o666 there
        assert stat.S_IMODE(three.stat().st_mode) == 0o600
    assert ea.main(["delete", "--email", "a@example.co.uk"]) == 0
    assert "no record" in capsys.readouterr().out
    assert not [p for p in three.parent.iterdir() if p.name.startswith(".early-access-")]  # no temp file left


def test_cli_file_option_and_missing_file(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    missing = tmp_path / "none.jsonl"
    assert ea.main(["--file", str(missing), "count"]) == 0
    assert capsys.readouterr().out.strip() == "0"
    assert ea.main(["--file", str(missing), "delete", "--email", "x@example.co.uk"]) == 0
    assert not missing.exists()


def test_cli_module_entry_point(three: Path) -> None:
    import os
    import subprocess
    import sys

    runtime = Path(__file__).resolve().parents[1]
    env = {**os.environ, "PYTHONPATH": os.pathsep.join([str(runtime), *sys.path])}
    r = subprocess.run(
        [sys.executable, "-m", "app.early_access", "count"], cwd=runtime, env=env, capture_output=True, text=True
    )
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "3"
