"""Test connections (PayPal's and Stripe's sandboxes, TrueLayer's test bank, eBay's sandbox) are for the demo, not for
customers.

A server can hold sandbox credentials so the demo has something to connect to (app/demo.py). A signed-in customer
offered the same button would put test payments and made-up bank lines in their real books. With
`TEST_CONNECTIONS=demo` (what deploy/docker-compose.yml sets) a request for someone's own books is told the connection
is not available, while demo sessions and the providers' callbacks carry on. Unset, or `all`: everyone may use them,
for developing against a sandbox. Live credentials are never affected.
"""

from __future__ import annotations

import os
from contextvars import ContextVar

from starlette.types import ASGIApp, Receive, Scope, Send

_own_books: ContextVar[bool] = ContextVar("own_books", default=False)

NOT_AVAILABLE = {
    "paypal": "Connecting PayPal is not available at the moment. You can add your PayPal.me name instead.",
    "stripe": "Stripe payment links are not available at the moment.",
    "bank": "Connecting a bank is not available at the moment. Upload your bank statement (CSV or PDF) instead.",
    "ebay": "Connecting eBay is not available at the moment.",
}


def refusal(service: str) -> str | None:
    """Why this request may not use `service` on the server's sandbox credentials; None when it may."""
    if os.getenv("TEST_CONNECTIONS", "").strip().lower() != "demo" or not _own_books.get():
        return None
    return NOT_AVAILABLE[service]


class SandboxServicesMiddleware:
    """Marks requests for someone's own books: a storage token and no demo session."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        names = {k.lower() for k, _ in scope["headers"]}
        token = _own_books.set(b"x-graph-token" in names and b"x-demo-session" not in names)
        try:
            await self.app(scope, receive, send)
        finally:
            _own_books.reset(token)
