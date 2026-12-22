"""Second look (app/ai/second_look.py): a backup provider reads a document our own server read badly. No model calls."""

from __future__ import annotations

import io

import pytest
from PIL import Image

from app import pipeline
from app.ai import chain, second_look
from app.ai.config import AiConfig
from app.ai.extract import ExtractionError
from app.ai.verify import compare
from app.schemas import ExtractedDoc, ExtractedLine, Proposal, ServedBy, Verification


def _cfg(name: str, **kw) -> AiConfig:
    return AiConfig(mode="key", base_url=f"https://{name}.invalid", model=name, provider=name, in_chain=True, **kw)


CHAIN = _cfg("spark", local=True, fallbacks=[_cfg("anthropic"), _cfg("gemini")])


def _doc(net: float = 10.0, vat: float = 2.0, gross: float = 12.0, **kw) -> ExtractedDoc:
    line = ExtractedLine(description="Screws", qty=1, unit_price=net, net=net, vat_rate=20, vat=vat)
    base = {
        "doc_type": "receipt",
        "supplier_name": "Wickes",
        "supplier_vat_number": "GB123456789",
        "customer_name": None,
        "invoice_number": None,
        "date": "2026-10-26",
        "currency": "GBP",
        "lines": [line],
        "net_total": net,
        "vat_total": vat,
        "gross_total": gross,
        "payment_method": "card",
        "card_last4": None,
        "category_guess": "Materials",
        "confidence": 0.9,
    }
    return ExtractedDoc(**{**base, **kw})


BAD = _doc(gross=21.0)  # 10 + 2 is not 21


class Ai:
    """Queued answers per provider, what each was asked, and the Verifier's own reading."""

    def __init__(self) -> None:
        self.answers: dict[str, list[object]] = {"spark": [], "anthropic": [], "gemini": []}
        self.asked: list[str] = []
        self.verifier: ExtractedDoc | None = None


@pytest.fixture
def ai(monkeypatch: pytest.MonkeyPatch) -> Ai:
    a = Ai()

    async def extract(image_bytes, mime, cfg, **_):
        a.asked.append(cfg.provider)
        nxt = a.answers[cfg.provider].pop(0)
        if isinstance(nxt, Exception):
            raise nxt
        served = ServedBy(provider=cfg.provider, model=cfg.model, latency_ms=1)
        return nxt, {"backend": cfg.provider, "model": cfg.model, "served": served}

    async def verify(image_bytes, doc, cfg, **_) -> Verification | None:
        return compare(doc, pipeline._as_reading(a.verifier), "spark:spark") if a.verifier else None

    monkeypatch.setattr(pipeline, "extract_document", extract)
    monkeypatch.setattr(pipeline, "verify", verify)
    monkeypatch.setenv("CROP_MODE", "off")
    monkeypatch.setenv("AI_SECOND_LOOK", "anthropic")
    monkeypatch.delenv("AI_SECOND_LOOK_PER_DAY", raising=False)
    second_look.reset()
    chain.BREAKER.reset()
    return a


async def _run(cfg: AiConfig = CHAIN, **kw) -> Proposal:
    buf = io.BytesIO()
    Image.new("RGB", (400, 300), (200, 200, 190)).save(buf, format="PNG")
    return await pipeline.process_image(buf.getvalue(), "image/png", cfg, **kw)


def _notes(p: Proposal) -> str:
    return " | ".join(c.message for c in p.checks if c.code == "SECOND_READ")


async def test_a_good_reading_never_leaves_our_server(ai: Ai):
    ai.answers["spark"], ai.verifier = [_doc()], _doc()
    p = await _run()
    assert (p.status, ai.asked, second_look.used_today()) == ("proposed", ["spark"], 0)


async def test_totals_that_do_not_add_up_are_read_again_and_pass_when_our_server_agrees(ai: Ai):
    ai.answers.update(spark=[BAD, BAD], anthropic=[_doc()])
    ai.verifier = _doc()
    p = await _run()
    assert ai.asked == ["spark", "spark", "anthropic"]  # our own retry first
    assert (p.status, p.extracted.gross_total) == ("proposed", 12.0)
    assert p.served_by and p.served_by.provider == "anthropic"
    assert "do not add up; its reading is used" in _notes(p)


async def test_a_better_reading_that_nobody_confirms_still_needs_a_look(ai: Ai):
    ai.answers.update(spark=[BAD, BAD], anthropic=[_doc()])
    ai.verifier = _doc(net=20.0, vat=4.0, gross=24.0)
    p = await _run()
    assert p.status == "needs_a_look"
    assert any(r.startswith("VERIFIER_AGREES") for r in p.reasons)


async def test_when_two_readings_differ_the_backup_settles_it_either_way(ai: Ai):
    other = _doc(net=20.0, vat=4.0, gross=24.0)
    ai.answers.update(spark=[_doc()], anthropic=[_doc()])
    ai.verifier = other
    p = await _run()
    assert (p.status, p.extracted.gross_total) == ("proposed", 12.0)
    assert p.verification and p.verification.served_by and p.verification.served_by.provider == "anthropic"
    assert sum(c.code == "VERIFIER_AGREES" for c in p.checks) == 1

    ai.answers.update(spark=[_doc()], anthropic=[other])
    p = await _run()
    assert (p.status, p.extracted.gross_total) == ("proposed", 24.0)


async def test_three_different_readings_need_a_look(ai: Ai):
    ai.answers.update(spark=[_doc()], anthropic=[_doc(net=30.0, vat=6.0, gross=36.0)])
    ai.verifier = _doc(net=20.0, vat=4.0, gross=24.0)
    assert (await _run()).status == "needs_a_look"


async def test_a_reply_that_cannot_be_used_is_read_by_the_backup(ai: Ai):
    broken = ExtractionError("no JSON", served=ServedBy(provider="spark", model="m", latency_ms=1))
    ai.answers.update(spark=[broken], anthropic=[_doc()])
    p = await _run()
    assert p.status == "proposed" and "could not be used" in _notes(p)
    ai.answers["spark"] = [ExtractionError("unreachable")]  # nobody answered: failover has already tried them all
    with pytest.raises(ExtractionError):
        await _run()


async def test_the_first_reading_stays_when_the_backup_fails_or_does_no_better(ai: Ai):
    ai.answers.update(spark=[BAD, BAD], anthropic=[ExtractionError("down")])
    p = await _run()
    assert p.status == "needs_a_look" and "could not read this either" in _notes(p)
    ai.answers.update(spark=[BAD, BAD], anthropic=[_doc(gross=31.0)])
    p = await _run()
    assert p.extracted.gross_total == 21.0 and "first reading is kept" in _notes(p)


@pytest.mark.parametrize(
    "doc",
    [_doc(supplier_vat_number=None), _doc(currency="EUR")],
    ids=["VAT number not printed", "foreign currency"],
)
async def test_facts_about_the_document_are_not_looked_at_again(ai: Ai, doc: ExtractedDoc):
    ai.answers["spark"] = [doc]
    p = await _run()
    assert p.status == "needs_a_look" and "anthropic" not in ai.asked


async def test_a_duplicate_is_not_looked_at_again(ai: Ai, monkeypatch: pytest.MonkeyPatch):
    ai.answers["spark"] = [BAD, BAD]
    await _run(known_hashes={"d"}, digest="d")
    assert "anthropic" not in ai.asked


async def test_off_by_default_and_never_for_an_ai_the_user_chose(ai: Ai, monkeypatch: pytest.MonkeyPatch):
    ai.answers["spark"] = [BAD, BAD]
    await _run(CHAIN.model_copy(update={"in_chain": False}))
    ai.answers["spark"] = [BAD, BAD]
    await _run(CHAIN.model_copy(update={"fallbacks": []}))  # e.g. the local-only route
    monkeypatch.delenv("AI_SECOND_LOOK")
    ai.answers["spark"] = [BAD, BAD]
    await _run()
    assert set(ai.asked) == {"spark"}


async def test_the_daily_limit(ai: Ai, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("AI_SECOND_LOOK_PER_DAY", "1")
    ai.answers.update(spark=[BAD] * 4, anthropic=[_doc(), _doc()])
    ai.verifier = _doc()
    assert (await _run()).status == "proposed"
    assert (await _run()).status == "needs_a_look"
    assert second_look.describe() == {"provider": "anthropic", "per_day": 1, "used_today": 1}
