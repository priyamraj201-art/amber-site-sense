"""Access control for the MCP HTTP endpoint (/mcp) that Kaya's Amber connects to.

- AMBER_MCP_TOKEN set   -> every request must send `Authorization: Bearer <token>` (constant-time compare).
- AMBER_MCP_TOKEN unset -> only loopback clients (this machine) are allowed; anything else gets 401.
Tokens are never accepted in the URL (they would end up in logs and browser history).
"""
from __future__ import annotations

import hmac
import json
import os
from typing import Any, Awaitable, Callable

LOOPBACK = {"127.0.0.1", "::1", "localhost"}

Scope = dict[str, Any]
ASGIApp = Callable[[Scope, Callable, Callable], Awaitable[None]]


def token() -> str | None:
    t = os.getenv("AMBER_MCP_TOKEN", "").strip()
    return t or None


def allowed(headers: dict[bytes, bytes], client_host: str | None) -> tuple[bool, str]:
    tok = token()
    if tok:
        auth = headers.get(b"authorization", b"").decode("latin-1")
        scheme, _, given = auth.partition(" ")
        if scheme.lower() == "bearer" and hmac.compare_digest(given.strip().encode(), tok.encode()):
            return True, ""
        return False, "missing or wrong bearer token"
    if client_host in LOOPBACK:
        return True, ""
    return False, "remote MCP access needs AMBER_MCP_TOKEN to be set on the server"


class MCPAuth:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Callable, send: Callable) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = dict(scope.get("headers") or [])
        host = (scope.get("client") or (None, None))[0]
        ok, why = allowed(headers, host)
        if ok:
            await self.app(scope, receive, send)
            return
        body = json.dumps({"error": "unauthorized", "detail": why}).encode()
        await send({"type": "http.response.start", "status": 401,
                    "headers": [(b"content-type", b"application/json"), (b"www-authenticate", b'Bearer realm="amber-site-sense"'),
                                (b"content-length", str(len(body)).encode())]})
        await send({"type": "http.response.body", "body": body})
