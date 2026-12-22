"""Read a private hire driver's earnings statement with the user's AI: an Uber weekly statement, a Bolt monthly
summary or invoice, an Addison Lee driver invoice, or another operator's.

Same transport as property documents (app/ai/property_read.py): one strict JSON schema, the document's own text passed
as data. The model only copies figures as printed. app/driver.py turns them into pence and checks that what came in
equals what was taken off plus what was paid out; the user checks and saves (AI proposes, user approves, code
calculates).
"""

from __future__ import annotations

import base64
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.ai.config import AiConfig
from app.ai.extract import ExtractionError, image_mime, parse_model_json, user_message
from app.ai.property_read import RETRY_PROMPT, _post

PLATFORMS = ("uber", "bolt", "addison_lee", "freenow", "other")

SYSTEM_PROMPT = (
    "You read earnings statements that ride apps and private hire operators send to UK drivers, for a bookkeeper. "
    "Return only the JSON. is_statement: true only when the document says what a driver earned or was paid for a "
    "period; false for a passenger's trip receipt, a bill to pay, marketing or anything else. "
    "platform: uber, bolt, addison_lee, freenow, or other; platform_name: the company as printed. "
    "period_start and period_end: the period covered (YYYY-MM-DD; UK documents print day first), paid_on: the date "
    "the money was or will be paid, reference: the statement or invoice number; null when not printed. "
    "Amounts in pounds to 2 dp, always positive, 0 when the document has no such line: "
    "fares: the driver's fares or earnings before the platform's commission is taken off (when no commission is "
    "shown, the earnings figure itself, without tips and bonuses); tips; bonuses: bonuses, incentives, guarantees, "
    "holiday pay and refunded tolls added to the driver's money; "
    "commission: the platform's commission or service fee taken from the driver; "
    "tolls: tolls, airport and congestion charges taken off; vehicle_rent: vehicle hire or rental taken off; "
    "other_costs: any other charge taken off (data, equipment, admin); pension: pension contributions taken off; "
    "cash: cash fares the driver already collected and kept; paid: the amount paid or payable to the driver's bank. "
    "Never put what the rider paid in fares when the statement also gives the driver's own earnings. "
    "Each amount goes in one field only. Do not correct arithmetic and never invent a figure. "
    "confidence: your 0-1 estimate that every field is right."
)
USER_PROMPT = "Read this statement."

AMOUNTS = (
    "fares",
    "tips",
    "bonuses",
    "commission",
    "tolls",
    "vehicle_rent",
    "other_costs",
    "pension",
    "cash",
    "paid",
)


class DriverReading(BaseModel):
    """What the model read, as printed (pounds)."""

    is_statement: bool = False
    platform: Literal["uber", "bolt", "addison_lee", "freenow", "other"] = "other"
    platform_name: str | None = None
    period_start: str | None = None
    period_end: str | None = None
    paid_on: str | None = None
    reference: str | None = None
    fares: float = 0
    tips: float = 0
    bonuses: float = 0
    commission: float = 0
    tolls: float = 0
    vehicle_rent: float = 0
    other_costs: float = 0
    pension: float = 0
    cash: float = 0
    paid: float = 0
    confidence: float = Field(0, ge=0, le=1)


def reading_json_schema() -> dict[str, Any]:
    text = {"type": ["string", "null"]}
    props: dict[str, Any] = {
        "is_statement": {"type": "boolean"},
        "platform": {"type": "string", "enum": list(PLATFORMS)},
        **{k: text for k in ("platform_name", "period_start", "period_end", "paid_on", "reference")},
        **{k: {"type": "number"} for k in AMOUNTS},
        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
    }
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


def _validate(raw: str) -> DriverReading:
    obj = parse_model_json(raw)
    try:
        return DriverReading.model_validate(obj)
    except ValueError as exc:
        raise ExtractionError(f"Model JSON failed validation: {exc}", raw=raw) from exc


async def read_driver_statement(
    image_bytes: bytes | None, mime: str | None, cfg: AiConfig, *, text: str | None = None
) -> DriverReading:
    """One call, asked once more when the first reply is not valid JSON. Raises ExtractionError."""
    if image_bytes is None and not text:
        raise ExtractionError("Nothing to read: no image and no text")
    b64 = None
    if image_bytes is not None:
        mime = image_mime(mime)
        b64 = base64.b64encode(image_bytes).decode("ascii")
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        user_message(USER_PROMPT, b64, mime, text, cfg.mode == "local"),
    ]
    schema = reading_json_schema()
    raw = await _post(messages, cfg, "driver_statement", schema)
    try:
        return _validate(raw)
    except ExtractionError:
        messages = [*messages, {"role": "assistant", "content": raw}, {"role": "user", "content": RETRY_PROMPT}]
        return _validate(await _post(messages, cfg, "driver_statement", schema))
