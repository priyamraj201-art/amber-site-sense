"""Background checks run every few seconds (server) or every few video-seconds (offline harness)."""
from __future__ import annotations

import logging
import threading
from typing import Any

from app.alerts import service as alerts
from app.rules import cartons, vehicles

log = logging.getLogger("jobs")


def run_all() -> dict[str, Any]:
    out: dict[str, Any] = {}
    for name, fn in (("escalated", alerts.escalate_due), ("vehicles_not_arrived", vehicles.check_not_arrived),
                     ("cartons_not_arrived", cartons.check_not_arrived), ("slot_conflicts", vehicles.check_slot_conflicts),
                     ("expired_reads", vehicles.expire_unmatched_reads)):
        try:
            r = fn()
            out[name] = len(r) if isinstance(r, list) else r
        except Exception as e:  # noqa: BLE001
            log.exception("job %s failed: %s", name, e)
    return out


class JobLoop(threading.Thread):
    def __init__(self, every_s: float = 5.0) -> None:
        super().__init__(daemon=True, name="jobs")
        self.every = every_s
        self.stop = threading.Event()

    def run(self) -> None:
        while not self.stop.wait(self.every):
            run_all()
