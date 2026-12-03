"""Who is asking and what they are looking at, plus a short per-conversation memory.

`/api/amber/chat` receives `{text, role, screen: {tab, selected_alert_id?, selected_camera?}, history_id?}`.
The chat sets a context for the request so tools can resolve "here" (the role's level) and "this" (the current
selection). The model also gets the same facts as a short context block.

History: the last 10 turns per `history_id`, in memory only, dropped after `TTL_S` of silence. It holds what was
asked, what Amber answered, which tools ran and the choices it offered (so "and the other one?" works). It is
never written to disk.
"""
from __future__ import annotations

import re
import threading
import time
from collections import deque
from contextvars import ContextVar
from typing import Any

from app import clock

TTL_S = 30 * 60
MAX_TURNS = 10

_CTX: ContextVar[dict[str, Any] | None] = ContextVar("amber_ctx", default=None)
_HIST: dict[str, dict[str, Any]] = {}
_LOCK = threading.Lock()


# ------------------------------------------------------------------------------------------------ roles
def role_info(role: str | None) -> dict[str, Any]:
    """Role id -> {role, name, zone, level}. Level is None for site-wide roles (lead, PM, dashboard)."""
    from app import display as dsp
    from app.settings import zones_cfg

    role = (role or "").strip().upper() or None
    z = zones_cfg()
    sup = next((s for s in z.get("supervisors", []) if s["id"] == role), None)
    zone = (sup.get("zones") or [None])[0] if sup else None
    level = (z.get("zones", {}).get(zone) or {}).get("level") if zone else None
    return {"role": role, "name": dsp.role(role) if role else "someone", "zone": zone, "level": level}


def shift(now: Any = None) -> str:
    now = now or clock.now()
    return "day shift (6 am to 6 pm)" if 6 <= now.hour < 18 else "night shift (6 pm to 6 am)"


# ------------------------------------------------------------------------------------------------ request context
def make(role: str | None = None, screen: dict[str, Any] | None = None, history_id: str | None = None) -> dict[str, Any]:
    info = role_info(role)
    sc = dict(screen or {})
    return {**info, "screen": sc, "history_id": history_id, "tab": sc.get("tab"),
            "selected_alert_id": sc.get("selected_alert_id"), "selected_camera": sc.get("selected_camera")}


def set_current(ctx: dict[str, Any] | None) -> Any:
    return _CTX.set(ctx)


def reset(token: Any) -> None:
    _CTX.reset(token)


def current() -> dict[str, Any]:
    return _CTX.get() or {}


def actor() -> str:
    return current().get("role") or "amber"


def block(ctx: dict[str, Any] | None = None) -> str:
    """The context block the model reads before the question."""
    from app import display as dsp

    c = ctx or current()
    now = clock.now()
    lines = [f"Site time: {dsp.time12(now)} on {now:%A %d %B %Y}, {shift(now)}."]
    if c.get("role"):
        here = (f"{dsp.level(c['level'])} (zone {c['zone']})" if c.get("level") is not None
                else "the whole site (no single level)")
        lines.append(f"Asking: {c['name']} (role {c['role']}). \"Here\" / \"my level\" means {here}.")
    else:
        lines.append("Asking: dashboard user, whole site.")
    if c.get("tab"):
        lines.append(f"Screen: {c['tab']} tab.")
    sel = []
    if c.get("selected_alert_id"):
        sel.append(f"alert #{c['selected_alert_id']}")
    if c.get("selected_camera"):
        sel.append(f"camera {c['selected_camera']}")
    lines.append(f"Selected (\"this\" means it): {', '.join(sel)}." if sel else "Nothing is selected.")
    return "\n".join(lines)


# ------------------------------------------------------------------------------------------------ history
def _gc(now: float) -> None:
    for k in [k for k, v in _HIST.items() if now - v["at"] > TTL_S]:
        _HIST.pop(k, None)


def history(history_id: str | None) -> list[dict[str, Any]]:
    if not history_id:
        return []
    with _LOCK:
        now = time.monotonic()
        _gc(now)
        h = _HIST.get(history_id)
        return list(h["turns"]) if h else []


def remember(history_id: str | None, turn: dict[str, Any]) -> None:
    if not history_id:
        return
    with _LOCK:
        now = time.monotonic()
        _gc(now)
        h = _HIST.setdefault(history_id, {"at": now, "turns": deque(maxlen=MAX_TURNS)})
        h["at"] = now
        h["turns"].append(turn)


def forget(history_id: str | None = None) -> None:
    with _LOCK:
        if history_id:
            _HIST.pop(history_id, None)
        else:
            _HIST.clear()


def last_choices(history_id: str | None) -> tuple[list[dict[str, Any]], list[str]]:
    """(choices offered most recently, user texts asked since then) for "the other one" follow-ups."""
    turns = history(history_id)
    asked: list[str] = []
    for t in reversed(turns):
        if t.get("choices"):
            return t["choices"], asked
        asked.append(t.get("user", ""))
    return [], asked


OTHER = re.compile(r"\b(the )?other (one|ones|thing|box|item)\b|\band the other\b|\bwhat about the other\b", re.I)


def resolve_other(text: str, history_id: str | None) -> dict[str, Any] | None:
    """'and the other one?' right after Amber offered choices -> the choice not picked yet (None if unclear).
    Done before any provider sees the question, so Gemini and the offline rules read it the same way."""
    if not OTHER.search(text or ""):
        return None
    choices, asked = last_choices(history_id)
    if not choices:
        return None
    said = " ".join(asked).lower()

    def used(x: dict[str, Any]) -> bool:
        core = re.sub(r"\s*\(.*?\)", "", x["label"]).lower().strip()
        return x["say"].lower() in said or core in said or (core.endswith("s") and core[:-1] in said)

    left = [x for x in choices if not used(x)]
    if len(left) == 1 or (left and len(choices) == 2):
        return left[0]
    return None
