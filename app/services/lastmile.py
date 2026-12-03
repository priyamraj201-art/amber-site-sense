"""Write-back to the MOCK Last Mile calendar (data/kaya_mock/last_mile_calendar.json).

Kaya's real API is not public. The function signature is shaped so it can be swapped for a real client."""
from __future__ import annotations

import json
import threading
from typing import Any

from app import clock
from app.seed import mock_dir

_lock = threading.Lock()


def _path():
    return mock_dir() / "last_mile_calendar.json"


def read() -> dict[str, Any]:
    p = _path()
    if not p.exists():
        return {"_MOCK": "MOCK Last Mile calendar", "bookings": []}
    return json.loads(p.read_text(encoding="utf-8"))


def update_booking(booking_id: str, *, status: str | None = None, actual_arrival: str | None = None,
                   actual_gate: str | None = None, exception: str | None = None,
                   dwell_minutes: float | None = None) -> bool:
    with _lock:
        cal = read()
        for b in cal.get("bookings", []):
            if b["booking_id"] != booking_id:
                continue
            if status:
                b["status"] = status
            if actual_arrival:
                b["actual_arrival"] = actual_arrival
            if actual_gate:
                b["actual_gate"] = actual_gate
            if dwell_minutes is not None:
                b["gate_dwell_minutes"] = round(dwell_minutes, 1)
            if exception:
                b.setdefault("exceptions", []).append({"at": clock.iso(clock.now()), "note": exception})
            b["updated_by"] = "amber-site-sense"
            b["updated_at"] = clock.iso(clock.now())
            _path().write_text(json.dumps(cal, indent=2), encoding="utf-8")
            return True
    return False
