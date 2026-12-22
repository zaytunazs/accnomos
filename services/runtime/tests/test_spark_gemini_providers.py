"""Our own server's OpenAI-style model (SPARK_LLM_BASE), the Gemini backup and the "busy" rule, on fake transports only:
no request here reaches the Spark, Anthropic or Google."""

from __future__ import annotations

import asyncio
import base64
import json
from typing import Any

import httpx
import pytest

from app import routes_ai
from app.ai import chain, providers
from app.ai.ask import call_json_model, stream_json_model
from app.ai.cis_read import read_cis_document
from app.ai.config import AiConfig
from app.ai.crop import sam_config
from app.ai.extract import ExtractionError, extract_document
from app.ai.verify import backend_for, read_independently

SPARK = "http://spark.invalid:8795/llm/v1"
CLAUDE = "https://anthropic.invalid/v1"
GEMINI = "https://gemini.invalid/v1beta/openai"
SCHEMA = {
    "type": "object",
    "title": "Out",
    "properties": {"n": {"type": "number", "minimum": 0}},
    "required": ["n"],
    "additionalProperties": False,
}
MSGS = [{"role": "system", "content": "s"}, {"role": "user", "content": "u"}]


@pytest.fixture(autouse=True)
def _env(monkeypatch: pytest.MonkeyPatch) -> None:
    for k in ("ACCNOMOS_TEST_MODE", "AI_MODE", "VERIFIER", "SPARK_MAX_SESSIONS", "SPARK_LLM_MODEL", "GEMINI_MODEL"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("AI_PROVIDERS", "spark,anthropic,gemini")
    monkeypatch.setenv("SPARK_LLM_BASE", SPARK)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "claude-key")
    monkeypatch.setenv("ANTHROPIC_BASE", CLAUDE)
    monkeypatch.setenv("GEMINI_API_KEY", "gemini-key")
    monkeypatch.setenv("GEMINI_BASE", GEMINI)
    routes_ai.reset()
    chain.IN_USE.clear()


def _ok(request: httpx.Request, text: str = '{"n": 1}') -> httpx.Response:
    if str(request.url).startswith(CLAUDE):
        return httpx.Response(200, json={"content": [{"type": "text", "text": text}], "stop_reason": "end_turn"})
    if json.loads(request.content).get("stream"):
        events = [{"choices": [{"delta": {"content": part}}]} for part in (text[:3], text[3:])]
        return httpx.Response(200, text="".join(f"data: {json.dumps(e)}\n\n" for e in events) + "data: [DONE]\n\n")
    return httpx.Response(200, json={"choices": [{"message": {"content": text}}]})


def _fake(monkeypatch: pytest.MonkeyPatch, **answers: Any) -> list[tuple[str, dict[str, Any], httpx.Headers]]:
    """answers: spark / claude / gemini, each a callable(request); the default answers. Returns (who, body, headers)."""
    real = httpx._client.AsyncClient
    seen: list[tuple[str, dict[str, Any], httpx.Headers]] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        await request.aread()
        url = str(request.url)
        who = "spark" if url.startswith(SPARK) else "claude" if url.startswith(CLAUDE) else "gemini"
        seen.append((who, json.loads(request.content) if request.content else {}, request.headers))
        out = answers.get(who, _ok)(request)
        return await out if asyncio.iscoroutine(out) else out

    monkeypatch.setattr(httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
    return seen


def _status(code: int, message: str = "no", wrap: bool = False) -> Any:
    body: Any = {"error": {"message": message}}
    return lambda _r: httpx.Response(code, json=[body] if wrap else body)


def cfg() -> AiConfig:
    return AiConfig.from_headers({})


# ---- configuration ---- #


def test_the_order_is_ai_providers(monkeypatch: pytest.MonkeyPatch) -> None:
    assert [c.provider for c in cfg().chain()] == ["spark", "anthropic", "gemini"]
    monkeypatch.setenv("AI_PROVIDERS", "spark,gemini,anthropic")
    assert [c.provider for c in cfg().chain()] == ["spark", "gemini", "anthropic"]
    monkeypatch.setenv("AI_PROVIDERS", "spark,anthropic")
    assert [c.provider for c in cfg().chain()] == ["spark", "anthropic"]


def test_defaults() -> None:
    spark, _, gemini = cfg().chain()
    assert (spark.mode, spark.base_url, spark.model) == ("key", SPARK, "qwen4-35b-a3b")
    assert (spark.local, spark.max_sessions, spark.auth_headers()) == (True, 8, {})
    assert (gemini.model, gemini.local, gemini.voice) == ("gemini-3.5-flash-lite", False, False)
    assert gemini.auth_headers() == {"Authorization": "Bearer gemini-key"}
    assert "gemini-key" not in repr(cfg())


def test_without_the_new_settings_nothing_changes(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SPARK_LLM_BASE")
    monkeypatch.delenv("GEMINI_API_KEY")
    monkeypatch.setenv("OLLAMA_BASE", "http://ollama.invalid:11434")
    spark, claude = cfg().chain()
    assert (spark.mode, spark.base_url, spark.model) == ("local", "http://ollama.invalid:11434", "muse-glimmer:30b")
    assert claude.provider == "anthropic"
    row = {p.name: p for p in providers.describe()}["gemini"]
    assert (row.configured, row.why_not) == (False, "GEMINI_API_KEY is not set")


def test_routes_keep_both_backups_last() -> None:
    def order(route: str) -> list[str]:
        return [c.provider for c in AiConfig.from_headers({"X-AI-Route": route}).chain()]

    assert order("local_only") == ["spark"]
    assert order("local_first") == ["spark", "anthropic", "gemini"]
    assert order("meta_first") == ["spark", "anthropic", "gemini"]


def test_gemini_is_never_the_crop_model(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SAM_CROP", "1")
    assert sam_config(cfg()) is None


# ---- requests ---- #


async def test_spark_request(monkeypatch: pytest.MonkeyPatch) -> None:
    seen = _fake(monkeypatch)
    assert await call_json_model(MSGS, cfg(), SCHEMA, "t") == '{"n": 1}'
    ((who, body, headers),) = seen
    assert who == "spark"
    assert body["chat_template_kwargs"] == {"enable_thinking": False}
    assert (body["priority"], body["temperature"], body["max_tokens"]) == (-10, 0, 8192)
    assert body["response_format"]["json_schema"]["schema"] == SCHEMA
    assert "reasoning_effort" not in body
    assert "authorization" not in headers


async def test_streamed_spark_reply(monkeypatch: pytest.MonkeyPatch) -> None:
    seen = _fake(monkeypatch)
    text = "".join([t async for t in stream_json_model(MSGS, cfg(), SCHEMA, "t", 300)])
    assert text == '{"n": 1}'
    assert (seen[0][1]["stream"], seen[0][1]["max_tokens"]) == (True, 300)
    assert seen[0][1]["chat_template_kwargs"] == {"enable_thinking": False}
    assert chain.IN_USE["spark"] == 0


async def test_the_verifier_uses_the_same_request(monkeypatch: pytest.MonkeyPatch) -> None:
    seen = _fake(monkeypatch, spark=lambda r: _ok(r, "{}"))
    with pytest.raises(ExtractionError):  # {} is no reading; only the request matters here
        await read_independently(b"\xff\xd8x", "image/jpeg", backend_for(cfg().chain()[0]))
    assert seen[0][1]["chat_template_kwargs"] == {"enable_thinking": False}
    assert "authorization" not in seen[0][2]
    kinds = [backend_for(c).kind for c in cfg().chain()]
    assert kinds == ["spark", "anthropic", "gemini"]


async def test_the_photo_goes_as_a_data_url(monkeypatch: pytest.MonkeyPatch) -> None:
    seen = _fake(monkeypatch)
    with pytest.raises(ExtractionError):
        await extract_document(b"\xff\xd8x", "image/jpeg", cfg())
    part = seen[0][1]["messages"][1]["content"][1]
    assert part["image_url"]["url"] == "data:image/jpeg;base64," + base64.b64encode(b"\xff\xd8x").decode()


async def test_gemini_gets_a_clean_schema_then_one_try_without(monkeypatch: pytest.MonkeyPatch) -> None:
    def gemini(r: httpx.Request) -> httpx.Response:
        strict = json.loads(r.content)["response_format"]["type"] == "json_schema"
        return _status(400, "Invalid JSON schema", wrap=True)(r) if strict else _ok(r)

    monkeypatch.setenv("AI_PROVIDERS", "gemini")
    seen = _fake(monkeypatch, gemini=gemini)
    assert await call_json_model(MSGS, cfg(), SCHEMA, "t") == '{"n": 1}'
    assert "".join([t async for t in stream_json_model(MSGS, cfg(), SCHEMA, "t", None)]) == '{"n": 1}'
    first, second = seen[0][1], seen[1][1]
    sent = first["response_format"]["json_schema"]["schema"]
    assert sent["properties"]["n"] == {"type": "number"} and "title" not in sent
    assert "priority" not in first and "chat_template_kwargs" not in first
    assert first["reasoning_effort"] == "low"
    assert second["response_format"] == {"type": "json_object"} and "JSON Schema" in second["messages"][0]["content"]


# ---- failover ---- #


async def test_spark_down_then_anthropic_then_gemini(monkeypatch: pytest.MonkeyPatch) -> None:
    seen = _fake(monkeypatch, spark=_status(502))
    await call_json_model(MSGS, cfg(), SCHEMA, "t")
    assert [s[0] for s in seen] == ["spark", "claude"]
    seen = _fake(monkeypatch, spark=_status(502), claude=_status(529))
    await call_json_model(MSGS, cfg(), SCHEMA, "t")
    assert [s[0] for s in seen] == ["spark", "claude", "gemini"]
    served = chain.take_served()
    assert served is not None and (served.provider, served.fell_back_from) == ("gemini", ["spark", "anthropic"])


@pytest.mark.parametrize(
    "message",
    [
        "This API key is not scoped to a workspace, so this request must include the anthropic-workspace-id header",
        "Your credit balance is too low to access the Anthropic API.",
    ],
)
async def test_an_anthropic_account_problem_reaches_gemini(monkeypatch: pytest.MonkeyPatch, message: str) -> None:
    seen = _fake(monkeypatch, spark=_status(502), claude=_status(400, message))
    assert await call_json_model(MSGS, cfg(), {"type": "object"}, "t") == '{"n": 1}'
    assert seen[-1][0] == "gemini"


async def test_our_own_bad_request_still_stops_the_chain(monkeypatch: pytest.MonkeyPatch) -> None:
    seen = _fake(monkeypatch, spark=_status(400, "messages: text is too long"))
    with pytest.raises(httpx.HTTPStatusError):
        await call_json_model(MSGS, cfg(), SCHEMA, "t")
    assert [s[0] for s in seen] == ["spark"]


def test_googles_wrapped_key_error_is_account_trouble() -> None:
    r = httpx.Response(400, json=[{"error": {"message": "API key not valid."}}], request=httpx.Request("POST", GEMINI))
    assert chain.fails_over(httpx.HTTPStatusError("x", request=r.request, response=r))


async def test_cis_documents_fail_over_too(monkeypatch: pytest.MonkeyPatch) -> None:
    seen = _fake(monkeypatch, spark=_status(502), claude=lambda r: _ok(r, '{"kind": "other", "confidence": 1}'))
    reading, meta = await read_cis_document(None, None, cfg(), text="a statement")
    assert (reading.kind, meta["model"]) == ("other", "claude-haiku-5-5")
    assert [s[0] for s in seen] == ["spark", "claude"]
    routes_ai.reset()
    _fake(monkeypatch, spark=_status(502), claude=_status(500), gemini=_status(500))
    with pytest.raises(ExtractionError):
        await read_cis_document(None, None, cfg(), text="a statement")


# ---- busy ---- #


async def test_a_full_spark_sends_the_next_call_to_the_backup(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SPARK_MAX_SESSIONS", "2")
    release = asyncio.Event()

    async def slow(r: httpx.Request) -> httpx.Response:
        await release.wait()
        return _ok(r)

    seen = _fake(monkeypatch, spark=slow)
    running = [asyncio.create_task(call_json_model(MSGS, cfg(), SCHEMA, "t")) for _ in range(2)]
    while len(seen) < 2:
        await asyncio.sleep(0)
    await call_json_model(MSGS, cfg(), SCHEMA, "t")
    assert [s[0] for s in seen] == ["spark", "spark", "claude"]
    served = chain.take_served()
    assert served is not None and served.fell_back_from == ["spark"]
    assert chain.BREAKER.state("spark")["failures_in_a_row"] == 0  # busy is not a failure
    release.set()
    await asyncio.gather(*running)
    await call_json_model(MSGS, cfg(), SCHEMA, "t")
    assert seen[-1][0] == "spark" and chain.IN_USE["spark"] == 0


async def test_a_full_spark_still_serves_when_no_backup_answers(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SPARK_MAX_SESSIONS", "1")
    seen = _fake(monkeypatch, claude=_status(529), gemini=_status(402))
    chain.IN_USE["spark"] = 1
    await call_json_model(MSGS, cfg(), SCHEMA, "t")
    assert [s[0] for s in seen] == ["claude", "gemini", "spark"]
    served = chain.take_served()
    assert served is not None and (served.provider, served.fell_back_from) == ("spark", ["anthropic", "gemini"])


async def test_local_only_waits_for_a_full_spark(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SPARK_MAX_SESSIONS", "1")
    seen = _fake(monkeypatch)
    chain.IN_USE["spark"] = 5
    await call_json_model(MSGS, AiConfig.from_headers({"X-AI-Route": "local_only"}), SCHEMA, "t")
    assert [s[0] for s in seen] == ["spark"]


async def test_an_abandoned_stream_frees_its_session(monkeypatch: pytest.MonkeyPatch) -> None:
    _fake(monkeypatch)
    it = stream_json_model(MSGS, cfg(), SCHEMA, "t", None)
    await it.__anext__()
    assert chain.IN_USE["spark"] == 1
    await it.aclose()  # type: ignore[attr-defined]
    del it
    for _ in range(20):  # the inner generators are closed by the event loop, just after the outer one
        await asyncio.sleep(0)
    assert chain.IN_USE["spark"] == 0


# ---- health ---- #


async def test_health_reads_googles_model_names(monkeypatch: pytest.MonkeyPatch) -> None:
    ids = {"spark": "qwen4-35b-a3b", "claude": "claude-haiku-5-5", "gemini": "models/gemini-3.5-flash-lite"}
    lists = {who: (lambda _r, i=i: httpx.Response(200, json={"data": [{"id": i}]})) for who, i in ids.items()}
    _fake(monkeypatch, **lists)
    health = await routes_ai.ai_health()
    assert [(p.name, p.status) for p in health.providers] == [("spark", "up"), ("anthropic", "up"), ("gemini", "up")]


async def test_a_key_without_its_own_workspace_names_one(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AI_PROVIDERS", "anthropic")
    seen = _fake(monkeypatch)
    await call_json_model(MSGS, cfg(), SCHEMA, "t")
    assert "anthropic-workspace-id" not in seen[0][2]
    monkeypatch.setenv("ANTHROPIC_WORKSPACE_ID", "wrkspc_test")
    await call_json_model(MSGS, cfg(), SCHEMA, "t")
    assert seen[1][2]["anthropic-workspace-id"] == "wrkspc_test"
