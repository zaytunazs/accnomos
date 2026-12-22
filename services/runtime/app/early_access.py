"""The waiting list people joined before Accnomos opened. It is closed: nothing adds to it any more, and new customers
start a free trial instead. These are the owner's tools for the addresses already on it.

It is the operator's marketing list (controller: Zaytuna Business Services Ltd), not anyone's books, kept as the
privacy page says and deleted by the end of November 2027 (docs/PRODUCTION.md).

Storage: JSON lines in EARLY_ACCESS_FILE (default /data/early-access.jsonl, the runtime's data volume), one line per
sign-up. The newest line for an email wins and the first sign-up time is kept. Erasure rewrites the file without that
address.

Owner tools (no web admin):
    python -m app.early_access count
    python -m app.early_access export --csv out.csv     (`--csv -` writes to stdout)
    python -m app.early_access delete --email someone@example.co.uk
"""

from __future__ import annotations

import argparse
import contextlib
import csv
import json
import os
import sys
import tempfile
import threading
from collections.abc import Iterator
from pathlib import Path
from typing import Any, TextIO

try:  # one `delete` at a time (POSIX only; the server runs in Linux Docker)
    import fcntl
except ImportError:  # pragma: no cover  Windows dev box: the in-process lock still covers the server itself
    fcntl = None

DEFAULT_FILE = "/data/early-access.jsonl"
FIELDS = ("email", "name", "business_type", "heard", "source", "consent", "consent_text", "first_at", "at")

_lock = threading.Lock()


def data_file() -> Path:
    return Path(os.getenv("EARLY_ACCESS_FILE", "").strip() or DEFAULT_FILE)


@contextlib.contextmanager
def _locked(path: Path) -> Iterator[None]:
    with _lock:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path.with_name(path.name + ".lock"), "a") as lock:
            if fcntl:
                fcntl.flock(lock, fcntl.LOCK_EX)
            yield


def _lines(path: Path) -> Iterator[dict[str, Any]]:
    if not path.exists():
        return
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                with contextlib.suppress(json.JSONDecodeError):  # a torn last line (power cut) must not lose the rest
                    yield json.loads(line)


def records(path: Path | None = None) -> list[dict[str, Any]]:
    """The current list: one record per email, the newest line's details with the first sign-up time."""
    out: dict[str, dict[str, Any]] = {}
    for line in _lines(path or data_file()):
        email = line.get("email")
        if not isinstance(email, str):
            continue
        first = out.get(email, {}).get("first_at", line.get("at"))
        out[email] = {**line, "first_at": first}
    return sorted(out.values(), key=lambda r: str(r.get("first_at")))


def delete(email: str, path: Path | None = None) -> int:
    """Right to erasure: rewrite the file without any line for `email`. Returns how many lines were removed."""
    path = path or data_file()
    target = email.strip().lower()
    with _locked(path):
        if not path.exists():
            return 0
        with open(path, encoding="utf-8") as f:
            lines = f.readlines()
        keep = [ln for ln in lines if _line_email(ln) != target]
        removed = len(lines) - len(keep)
        if removed:
            fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".early-access-")
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.writelines(keep)
                f.flush()
                os.fsync(f.fileno())
            os.chmod(tmp, 0o600)
            os.replace(tmp, path)
        return removed


def _line_email(line: str) -> str | None:
    try:
        value = json.loads(line).get("email")
    except (json.JSONDecodeError, AttributeError):
        return None
    return value if isinstance(value, str) else None


def export_csv(out: TextIO, path: Path | None = None) -> int:
    rows = records(path)
    writer = csv.DictWriter(out, fieldnames=FIELDS, extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        # A leading = + - @ makes spreadsheets run the cell as a formula: quote it as text.
        writer.writerow({k: _cell(row.get(k)) for k in FIELDS})
    return len(rows)


def _cell(value: Any) -> Any:
    if isinstance(value, str) and value[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + value
    return value


# --------------------------------------------------------------------------- #
# Owner CLI
# --------------------------------------------------------------------------- #


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.early_access", description="Waiting list owner tools")
    parser.add_argument("--file", type=Path, help="list file (default: EARLY_ACCESS_FILE, else " + DEFAULT_FILE + ")")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("count", help="how many people are on the list")
    exp = sub.add_parser("export", help="write the current list as CSV")
    exp.add_argument("--csv", required=True, help="output file, or - for stdout")
    rm = sub.add_parser("delete", help="erase every record for one email (right to erasure, unsubscribe)")
    rm.add_argument("--email", required=True)
    args = parser.parse_args(argv)
    path: Path = args.file or data_file()

    if args.cmd == "count":
        print(len(records(path)))
    elif args.cmd == "export":
        if args.csv == "-":
            n = export_csv(sys.stdout, path)
        else:
            fd = os.open(args.csv, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)  # personal data: owner-only
            with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
                n = export_csv(f, path)
        print(f"exported {n} record(s)", file=sys.stderr)
    else:
        n = delete(args.email, path)
        print(f"deleted {n} line(s) for {args.email.strip().lower()}" if n else "no record for that email")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
