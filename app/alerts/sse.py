"""In-process pub/sub for Server-Sent Events. Thread-safe publish from camera workers."""
from __future__ import annotations

import asyncio
import json
import threading
from typing import Any

_lock = threading.Lock()
_subs: list[tuple[asyncio.AbstractEventLoop, asyncio.Queue, str | None]] = []


def subscribe(role: str | None = None) -> asyncio.Queue:
    q: asyncio.Queue = asyncio.Queue(maxsize=500)
    with _lock:
        _subs.append((asyncio.get_running_loop(), q, role))
    return q


def unsubscribe(q: asyncio.Queue) -> None:
    with _lock:
        _subs[:] = [x for x in _subs if x[1] is not q]


def publish(event: str, payload: dict[str, Any], roles: list[str] | None = None) -> None:
    msg = {"event": event, "data": json.dumps(payload, default=str)}
    with _lock:
        subs = list(_subs)
    for loop, q, role in subs:
        if role is not None and roles is not None and role not in roles:
            continue
        try:
            loop.call_soon_threadsafe(_put, q, msg)
        except RuntimeError:
            pass


def _put(q: asyncio.Queue, msg: dict) -> None:
    if q.full():
        try:
            q.get_nowait()
        except asyncio.QueueEmpty:
            pass
    q.put_nowait(msg)
