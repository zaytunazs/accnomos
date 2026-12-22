"""Second look: when our own server's reading of a document does not hold together, one backup provider reads the
same document afresh (owner's rule, 22 Dec 2026). Failover (app/ai/chain.py) is for a server that does not answer;
this is for one that answered and could not work the document out. app/pipeline.py decides what to do with the reading.

* `AI_SECOND_LOOK` names the provider (`anthropic`), which must also be in AI_PROVIDERS and have its key. Unset = off:
  documents then leave our server while it is working normally, so the privacy page must say so before it is set.
* `AI_SECOND_LOOK_PER_DAY` (default 100) caps the documents sent this way in a UTC day, for the whole server. The count
  is kept in memory and starts again after a restart; the provider account's own spend limit is the hard stop.

Only a reading from our own server is looked at again, and only in the server's chain: an AI the user chose is never
second-guessed by another one."""

from __future__ import annotations

import logging
import os
from datetime import UTC, date, datetime

from app.ai import chain
from app.ai.config import AiConfig
from app.schemas import Check, ExtractedDoc

log = logging.getLogger("accnomos.ai")

DEFAULT_PER_DAY = 100
#: The model reports 0.6 when it is unsure (see pipeline.SECOND_READ_CONFIDENCE).
UNSURE = 0.6
#: Failed checks that say the reading may be wrong. The others (duplicate, currency, a VAT number that is not printed)
#: are facts about the document that another reading would not change.
READING_CODES: dict[str, str] = {
    "ARITH_TOTALS": "the totals do not add up",
    "ARITH_LINES": "the lines do not add up",
    "VAT_MATH": "the VAT does not match its rate",
    "VAT_RATE_VALID": "the VAT rate looks wrong",
    "VAT_NUMBER_FORMAT": "the VAT number looks wrong",
    "DATE_VALID": "the date could not be read",
    "VERIFIER_AGREES": "two readings differ",
}


class _Day:
    day: date | None = None
    used: int = 0


def reset() -> None:
    _Day.day, _Day.used = None, 0


def _today() -> date:
    return datetime.now(UTC).date()


def per_day() -> int:
    raw = (os.getenv("AI_SECOND_LOOK_PER_DAY") or "").strip()
    try:
        return max(0, int(raw)) if raw else DEFAULT_PER_DAY
    except ValueError:
        return DEFAULT_PER_DAY


def used_today() -> int:
    return _Day.used if _Day.day == _today() else 0


def _take_one() -> bool:
    used = used_today()
    if used >= per_day():
        return False
    _Day.day, _Day.used = _today(), used + 1
    if _Day.used == per_day():
        log.warning("second look: today's limit of %d documents is reached", _Day.used)
    return True


def reason(doc: ExtractedDoc, checks: list[Check]) -> str | None:
    """Why this reading deserves another provider's look, or None."""
    failed = [c.code for c in checks if not c.ok and c.severity == "fail"]
    if "DUPLICATE" in failed:  # the file is already in the books
        return None
    if why := next((why for code, why in READING_CODES.items() if code in failed), None):
        return why
    if not doc.supplier_name.strip():
        return "no supplier name was read"
    if doc.confidence <= UNSURE:
        return "the reading was unsure"
    return None


def provider(cfg: AiConfig, served_by: str | None) -> AiConfig | None:
    """The provider for a second look at a reading `served_by` our own server, or None (off, not in the chain, down,
    or today's limit reached). A config returned here has been counted against the limit."""
    name = (os.getenv("AI_SECOND_LOOK") or "").strip().lower()
    if not name or not cfg.in_chain or served_by != "spark" or name == served_by:
        return None
    pick = next((c for c in cfg.chain() if c.provider == name), None)
    if pick is None or not pick.vision or chain.BREAKER.is_open(name) or not _take_one():
        return None
    return pick.model_copy(update={"fallbacks": []})


def describe() -> dict[str, str | int]:
    return {"provider": os.getenv("AI_SECOND_LOOK") or "off", "per_day": per_day(), "used_today": used_today()}
