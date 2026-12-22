"""Failover across the server's AI providers (app/ai/providers.py), a circuit breaker per provider, and a record
of who served every AI call.

`run(cfg, task, attempt)` calls `attempt(provider_cfg)` for each provider in `cfg.chain()` until one answers:

* fail over on a timeout, a connection error, HTTP 5xx, 402/429 (billing, rate limit) and 401/403/404/408 (that
  provider's own auth, model or gateway trouble: the next provider has different credentials and models);
* on a hosted provider's 400 that is about the account, not the request: Anthropic says "credit balance is too low" and
  "not scoped to a workspace", and Google says "API key not valid", with 400;
* never on another 4xx (400, 413, 422 ...): that is our own bad request, and the next provider would refuse it too;
* never on a reply that came back but does not parse: that is the model's answer, not an outage.

A provider that fails BREAKER_FAILURES times in a row is skipped for BREAKER_COOLDOWN_S, so a dead one adds no
latency to every call; after the cool-down one call tries it again. When every provider is skipped they are all
tried anyway, in order, rather than failing without a try.

A provider with `max_sessions` (our own server) that already has that many calls running is busy: the call goes to
the next providers first and comes back to it only when none of them answers. Being busy is not a failure.

A backend the user chose (their own local agent or Meta key) is a chain of one with no breaker: it behaves as before.

`limits(call_s=..., deadline=...)` caps every attempt made inside it, whoever serves it: no attempt runs longer than
`call_s`, nor past `deadline` (a `time.monotonic()` value, the document's time budget in app/scan_jobs.py). A cap that
is reached reads as a timeout, so the chain fails over (or the caller falls back) exactly as for a slow provider.

Every call is recorded (provider, model, task, latency, fell back from) in memory only, the last RECENT_MAX of them,
for the /models page; nothing about the request's content is kept.
"""

from __future__ import annotations

import asyncio
import logging
import os
import re
import time
from collections import Counter, deque
from collections.abc import AsyncIterator, Awaitable, Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import UTC, datetime
from typing import Any

import httpx
from pydantic import BaseModel

from app.ai.config import AiConfig
from app.schemas import ServedBy

log = logging.getLogger("accnomos.ai")

FAILOVER_STATUS = frozenset({401, 402, 403, 404, 408, 429})
#: Words of a 400 that is about the provider account (matched in the provider's own error message only).
ACCOUNT_TROUBLE = re.compile(r"api[ _-]?key|workspace|credit balance|billing", re.IGNORECASE)
RECENT_MAX = 50


def _env_number(name: str, default: float) -> float:
    try:
        return float(os.getenv(name) or default)
    except ValueError:
        return default


BREAKER_FAILURES = int(_env_number("AI_BREAKER_FAILURES", 3))
BREAKER_COOLDOWN_S = _env_number("AI_BREAKER_COOLDOWN_S", 120)


class OutOfTime(httpx.ReadTimeout):
    """The caller's deadline (`limits`) ran out: not the provider's fault, so no breaker failure and no failover."""


class ProviderDown(RuntimeError):
    """A provider that failed in a way the next one may not (see `fails_over`)."""


def fails_over(exc: BaseException) -> bool:
    """True for trouble with the provider (move to the next), False for trouble with our request or the reply."""
    from app.ai.ask import AiStalled  # late: ask imports this module

    if isinstance(exc, (TimeoutError, AiStalled, ProviderDown)):
        return True
    if isinstance(exc, httpx.HTTPStatusError):
        code = exc.response.status_code
        return code >= 500 or code in FAILOVER_STATUS or (code == 400 and _account_trouble(exc.response))
    return isinstance(exc, httpx.TransportError)  # connect/read/write timeouts, refused, reset, DNS


def _account_trouble(r: httpx.Response) -> bool:
    try:
        data = r.json()
        if isinstance(data, list):  # Google's OpenAI-compatible endpoint wraps its error in a list
            data = data[0]
        message = data["error"]["message"]
    except (ValueError, KeyError, IndexError, TypeError, httpx.StreamError):
        return False
    return isinstance(message, str) and ACCOUNT_TROUBLE.search(message) is not None


def why(exc: BaseException) -> str:
    """A short, secret-free reason for the record."""
    from app.ai.ask import AiStalled

    if isinstance(exc, ProviderDown) and exc.__cause__ is not None:
        return why(exc.__cause__)
    if isinstance(exc, httpx.HTTPStatusError):
        return f"HTTP {exc.response.status_code}"
    if isinstance(exc, (TimeoutError, httpx.TimeoutException, AiStalled)):
        return "timeout"
    if isinstance(exc, httpx.ConnectError):
        return "connection refused"
    if isinstance(exc, httpx.TransportError):
        return "connection error"
    return type(exc).__name__


def trouble(cfg: AiConfig, what: str) -> str:
    """The plain reason shown when no model answered. For the server's chain it says how many were tried, never their
    names (the screen names no AI vendor or model) or addresses; for a backend the user chose it reads as before
    ("Your AI (local) could not be reached at ...")."""
    if cfg.in_chain:
        n = len(cfg.chain())
        return f"None of the server's AI providers answered ({n} tried)."
    return f"Your AI ({cfg.mode}) {what}."


# --------------------------------------------------------------------------- #
# Circuit breaker
# --------------------------------------------------------------------------- #


class Breaker:
    def __init__(self) -> None:
        self.failures: dict[str, int] = {}
        self.open_until: dict[str, float] = {}
        self.last_ok: dict[str, float] = {}
        self.last_error: dict[str, str] = {}

    def is_open(self, name: str, now: float | None = None) -> bool:
        return (now if now is not None else time.monotonic()) < self.open_until.get(name, 0.0)

    def success(self, name: str) -> None:
        self.failures[name] = 0
        self.open_until.pop(name, None)
        self.last_ok[name] = time.monotonic()
        self.last_error.pop(name, None)

    def failure(self, name: str, reason: str) -> None:
        self.failures[name] = self.failures.get(name, 0) + 1
        self.last_error[name] = reason
        if self.failures[name] >= BREAKER_FAILURES:
            self.open_until[name] = time.monotonic() + BREAKER_COOLDOWN_S

    def state(self, name: str) -> dict[str, Any]:
        now = time.monotonic()
        ok_at = self.last_ok.get(name)
        return {
            "circuit": "open" if self.is_open(name, now) else "closed",
            "failures_in_a_row": self.failures.get(name, 0),
            "retry_in_s": max(0, round(self.open_until[name] - now)) if self.is_open(name, now) else None,
            "last_ok_s_ago": round(now - ok_at) if ok_at is not None else None,
            "last_error": self.last_error.get(name),
        }

    def reset(self) -> None:
        self.__init__()


BREAKER = Breaker()


# --------------------------------------------------------------------------- #
# The record: the last RECENT_MAX calls, and who served the last call in this context
# --------------------------------------------------------------------------- #


class CallRecord(BaseModel):
    at: datetime
    task: str
    provider: str
    model: str
    latency_ms: int
    ok: bool
    fell_back_from: list[str] = []
    error: str | None = None


RECENT: deque[CallRecord] = deque(maxlen=RECENT_MAX)
_SERVED: ContextVar[ServedBy | None] = ContextVar("accnomos_served_by", default=None)


def recent() -> list[CallRecord]:
    """Newest first."""
    return list(reversed(RECENT))


def clear_served() -> None:
    _SERVED.set(None)


def take_served() -> ServedBy | None:
    """Who served the last AI call made in this task (and forget it), or None when no call answered."""
    served = _SERVED.get()
    _SERVED.set(None)
    return served


def _record(task: str, cfg: AiConfig, t0: float, ok: bool, fell: list[str], error: str | None = None) -> ServedBy:
    latency = int((time.perf_counter() - t0) * 1000)
    RECENT.append(
        CallRecord(
            at=datetime.now(UTC),
            task=task,
            provider=cfg.provider or cfg.mode,
            model=cfg.model,
            latency_ms=latency,
            ok=ok,
            fell_back_from=list(fell),
            error=error,
        )
    )
    return ServedBy(provider=cfg.provider or cfg.mode, model=cfg.model, latency_ms=latency, fell_back_from=list(fell))


#: Calls running now, per provider. Only this process's own: the runtime is one process with one event loop.
IN_USE: Counter[str] = Counter()


@contextmanager
def _session(c: AiConfig) -> Iterator[None]:
    name = c.provider or c.mode
    IN_USE[name] += 1
    try:
        yield
    finally:
        IN_USE[name] -= 1


def busy(c: AiConfig) -> bool:
    return c.in_chain and c.max_sessions is not None and IN_USE[c.provider] >= c.max_sessions


def candidates(cfg: AiConfig, *, vision: bool = False) -> list[AiConfig]:
    """The providers to try, in order: those that can do the job, minus those whose circuit is open (unless that
    leaves none). A user's own backend is always just itself."""
    chain = cfg.chain()
    if vision:
        chain = [c for c in chain if c.vision] or chain
    if not any(c.in_chain for c in chain):
        return chain
    closed = [c for c in chain if not BREAKER.is_open(c.provider)]
    closed = closed or chain
    return [c for c in closed if not busy(c)] + [c for c in closed if busy(c)]


def _skipped(tried: list[AiConfig]) -> list[str]:
    """The busy providers the first candidate stands in for: the record says the call fell back from them."""
    return [c.provider for c in tried[1:] if busy(c)] if not busy(tried[0]) else []


_CALL_S: ContextVar[float | None] = ContextVar("accnomos_ai_call_s", default=None)
_DEADLINE: ContextVar[float | None] = ContextVar("accnomos_ai_deadline", default=None)


@contextmanager
def limits(*, call_s: float | None = None, deadline: float | None = None) -> Iterator[None]:
    """Cap every AI attempt made inside: at most `call_s` each, and none past `deadline` (time.monotonic())."""
    t1, t2 = _CALL_S.set(call_s), _DEADLINE.set(deadline)
    try:
        yield
    finally:
        _CALL_S.reset(t1)
        _DEADLINE.reset(t2)


def attempt_limit(c: AiConfig, now: float | None = None) -> float | None:
    """The longest the next attempt on `c` may take: the provider's request_s, the caller's per-call cap and what is
    left of the deadline, whichever is least (None: no limit beyond the HTTP client's own)."""
    caps = [x for x in (c.request_s, _CALL_S.get()) if x]
    if (deadline := _DEADLINE.get()) is not None:
        caps.append(deadline - (now if now is not None else time.monotonic()))
    return min(caps) if caps else None


async def _within[T](coro: Awaitable[T], c: AiConfig) -> T:
    """`coro`, cut off at `attempt_limit`. A timeout is raised as httpx's, which every caller handles."""
    limit = attempt_limit(c)
    if limit is None:
        return await coro
    who = c.provider or c.mode
    deadline = _DEADLINE.get()
    by_deadline = deadline is not None and limit >= deadline - time.monotonic() - 0.01
    if limit <= 0:
        if asyncio.iscoroutine(coro):
            coro.close()  # never started: no "was never awaited" warning
        raise OutOfTime(f"no time left in this document's budget to ask {who}")
    try:
        return await asyncio.wait_for(coro, limit)
    except TimeoutError:
        log.warning("AI call to %s cut off after %.0f s", who, limit)
        error = OutOfTime if by_deadline else httpx.ReadTimeout
        raise error(f"{who} took longer than {limit:.0f} s") from None


def escalates(c: AiConfig, has_next: bool) -> bool:
    """True when an unclear reply from `c` goes on to the next provider: the user chose "local model first, Meta API
    when unsure" (X-AI-Route: local_first), `c` is a local model and there is a Meta provider after it."""
    return has_next and c.local and c.route == "local_first"


async def run[T](
    cfg: AiConfig,
    task: str,
    attempt: Callable[[AiConfig], Awaitable[T]],
    *,
    vision: bool = False,
    accept: Callable[[T], bool] | None = None,
) -> tuple[T, ServedBy]:
    """`attempt` on each provider until one answers; returns its result and who served it. Raises the last
    provider's error when none answers, or at once on an error that is not the provider's (see module doc).

    `accept(result)` says whether a reply is usable (it parses, it fits the schema). Only with the local-first route
    does an unusable reply, or an error about the reply, from a local model move on to the Meta Model API; otherwise
    the reply is the caller's to judge, as before."""
    tried = candidates(cfg, vision=vision)
    fell = _skipped(tried)
    for i, c in enumerate(tried):
        fell = [f for f in fell if f != c.provider]  # it was busy, and gets the call after all
        t0 = time.perf_counter()
        has_next = i + 1 < len(tried)
        try:
            with _session(c):
                result = await _within(attempt(c), c)
        except OutOfTime:
            _record(task, c, t0, False, fell, "out of time")
            raise
        except Exception as exc:
            down = fails_over(exc)
            if not down and escalates(c, has_next):
                _record(task, c, t0, False, fell, "unclear reply")
                fell.append(c.provider or c.mode)
                continue
            _record(task, c, t0, False, fell, why(exc))
            if c.in_chain and down:
                BREAKER.failure(c.provider, why(exc))
            if down and i + 1 < len(tried):
                fell.append(c.provider or c.mode)
                continue
            raise
        if c.in_chain:
            BREAKER.success(c.provider)
        if accept is not None and escalates(c, has_next) and not _accepts(accept, result):
            _record(task, c, t0, False, fell, "unclear reply")
            fell.append(c.provider or c.mode)
            continue
        served = _record(task, c, t0, True, fell)
        _SERVED.set(served)
        return result, served
    raise ProviderDown("no AI provider to try")  # unreachable: chain() is never empty


async def run_reader[T](
    cfg: AiConfig, task: str, read: Callable[[AiConfig], Awaitable[T]], *, vision: bool = False
) -> T:
    """`run` for a document reader that wraps its HTTP errors in ExtractionError: the wrapped error decides whether the
    next provider is tried, and the caller still sees only ExtractionError."""
    from app.ai.extract import ExtractionError  # late: extract imports this module

    async def attempt(c: AiConfig) -> T:
        try:
            return await read(c)
        except ExtractionError as exc:
            if exc.__cause__ is not None and fails_over(exc.__cause__):
                raise ProviderDown(str(exc)) from exc.__cause__
            raise

    try:
        result, _ = await run(cfg, task, attempt, vision=vision)
    except (ProviderDown, httpx.HTTPError, TimeoutError) as exc:
        raise ExtractionError(str(exc) or "timed out") from exc
    return result


def _accepts[T](accept: Callable[[T], bool], result: T) -> bool:
    try:
        return bool(accept(result))
    except Exception:  # a judge that cannot read the reply: the reply is unclear
        return False


def parses_as_json(text: object) -> bool:
    """A reply usable as the model's JSON answer (the `accept` most callers pass)."""
    from app.ai.extract import parse_model_json  # late: extract imports this module

    if isinstance(text, tuple):
        text = text[0]
    if not isinstance(text, str) or not text.strip():
        return False
    try:
        parse_model_json(text)
    except Exception:
        return False
    return True


async def stream(cfg: AiConfig, task: str, open_stream: Callable[[AiConfig], AsyncIterator[str]]) -> AsyncIterator[str]:
    """`run` for a streamed reply: fails over only until the first chunk arrives. After that the reply belongs to
    that provider and its errors reach the caller (half an answer from one model is not continued by another)."""
    tried = candidates(cfg)
    fell = _skipped(tried)
    for i, c in enumerate(tried):
        fell = [f for f in fell if f != c.provider]  # it was busy, and gets the call after all
        t0 = time.perf_counter()
        with _session(c):
            it = open_stream(c).__aiter__()
            try:
                first = await it.__anext__()
            except StopAsyncIteration:
                first = None
            except Exception as exc:
                down = fails_over(exc)
                _record(task, c, t0, False, fell, why(exc))
                if c.in_chain and down:
                    BREAKER.failure(c.provider, why(exc))
                if down and i + 1 < len(tried):
                    fell.append(c.provider or c.mode)
                    continue
                raise
            if c.in_chain:
                BREAKER.success(c.provider)
            if first is not None:
                yield first
                try:
                    async for chunk in it:
                        yield chunk
                except Exception as exc:
                    _record(task, c, t0, False, fell, why(exc))
                    raise
            _SERVED.set(_record(task, c, t0, True, fell))
            return
