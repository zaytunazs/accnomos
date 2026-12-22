"""What each OpenAI-style provider wants in a chat-completions request, on top of what every caller already sends.

Callers (extract, verify, ask, classify, ...) build one standard body with `response_format` and `reasoning_effort`.

* spark  -> our own model server when SPARK_LLM_BASE is set (vLLM). It reads `chat_template_kwargs` for thinking
            (off: a reading does not need it and it multiplies the time), takes a `priority` (lower goes first, so
            customers are served before batch jobs sharing the server) and has no reply cap of its own.
* gemini -> Google's OpenAI-compatible endpoint. The schema loses the keywords code checks anyway; if the API still
            refuses it (HTTP 400) the request is sent once more with the schema in the prompt.

Anything else gets the body unchanged. Anthropic has its own API: app/ai/anthropic.py.
"""

from __future__ import annotations

import json
import os
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any

import httpx

from app.ai.anthropic import clean_schema

if TYPE_CHECKING:
    from app.ai.config import AiConfig

SPARK_PRIORITY = -10  # the server's default is 0, so anything that sets none waits behind a customer
SPARK_MAX_TOKENS = 8192  # a long statement fits; a reply that never ends does not hold a session


def _int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name) or default)
    except ValueError:
        return default


def _schema(body: Mapping[str, Any]) -> dict[str, Any] | None:
    fmt = body.get("response_format")
    if not isinstance(fmt, dict) or fmt.get("type") != "json_schema":
        return None
    schema = (fmt.get("json_schema") or {}).get("schema")
    return schema if isinstance(schema, dict) else None


def request_body(cfg: AiConfig, body: Mapping[str, Any]) -> dict[str, Any]:
    """`body` as this provider wants it."""
    out = dict(body)
    if cfg.provider == "spark":
        out.pop("reasoning_effort", None)
        out.setdefault("temperature", 0)
        out.setdefault("max_tokens", _int("SPARK_MAX_TOKENS", SPARK_MAX_TOKENS))
        out["priority"] = _int("SPARK_PRIORITY", SPARK_PRIORITY)
        out["chat_template_kwargs"] = {"enable_thinking": False}
    elif cfg.provider == "gemini" and (schema := _schema(body)) is not None:
        named = {**body["response_format"]["json_schema"], "schema": clean_schema(schema)}
        out["response_format"] = {"type": "json_schema", "json_schema": named}
    return out


def without_schema(cfg: AiConfig, status: int, body: Mapping[str, Any]) -> dict[str, Any] | None:
    """The body to send once more after Gemini answered `status`: the schema in the prompt instead of enforced. None
    when the refusal has nothing to do with a schema."""
    schema = _schema(body)
    if cfg.provider != "gemini" or status != 400 or schema is None:
        return None
    ask = "Reply with one JSON object only, no other text, matching this JSON Schema:\n"
    ask += json.dumps(schema, separators=(",", ":"))
    messages = [{"role": "system", "content": ask}, *(body.get("messages") or [])]
    return {**body, "messages": messages, "response_format": {"type": "json_object"}}


async def post_chat(
    client: httpx.AsyncClient, cfg: AiConfig, body: Mapping[str, Any], headers: Mapping[str, str]
) -> httpx.Response:
    """POST a chat-completions body to an OpenAI-style provider."""
    hdrs = cfg.auth_headers() if cfg.provider == "spark" else dict(headers)  # our own server takes no key
    payload = request_body(cfg, body)
    r = await client.post(f"{cfg.base_url}/chat/completions", json=payload, headers=hdrs)
    if cfg.provider == "gemini" and (again := without_schema(cfg, r.status_code, payload)) is not None:
        r = await client.post(f"{cfg.base_url}/chat/completions", json=again, headers=hdrs)
    return r
