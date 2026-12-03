"""Shelf-light command queue + virtual grid events (§12)."""
from __future__ import annotations

import hashlib
from typing import Any

from sqlmodel import select

from app import clock
from app.alerts import sse
from app.db import session, write_lock
from app.models import DeviceCommand, Shelf, ShelfLight

COLORS = {"blink": "blue", "blink_red": "red", "ack": "green", "off": None}


def queue_for_shelf(shelf_id: str | None, cmd: str, seconds: int = 20, color: str | None = None,
                    reason: str = "") -> dict[str, Any]:
    """Queue a command for the light on `shelf_id` (if any) and always pulse the virtual grid."""
    if not shelf_id:
        return {"queued": False, "device_id": None, "shelf_id": None}
    color = color or COLORS.get(cmd)
    with write_lock, session() as s:
        shelf = s.get(Shelf, shelf_id)
        device = shelf.light_device_id if shelf else None
        cmd_id = None
        if device:
            c = DeviceCommand(device_id=device, cmd=cmd, seconds=seconds, color=color, created_at=clock.now())
            s.add(c)
            s.commit()
            s.refresh(c)
            cmd_id = c.id
    sse.publish("shelf_light", {"shelf_id": shelf_id, "cmd": cmd, "color": color, "seconds": seconds,
                                "device_id": device, "reason": reason})
    return {"queued": bool(device), "device_id": device, "shelf_id": shelf_id, "command_id": cmd_id,
            "cmd": cmd, "color": color, "seconds": seconds}


def check_key(device_id: str, key: str | None) -> bool:
    with session() as s:
        light = s.exec(select(ShelfLight).where(ShelfLight.device_id == device_id)).first()
        return bool(light and key and hashlib.sha256(key.encode()).hexdigest() == light.key_hash)


def heartbeat(device_id: str, battery: float | None = None, rssi: int | None = None) -> None:
    with write_lock, session() as s:
        light = s.exec(select(ShelfLight).where(ShelfLight.device_id == device_id)).first()
        if light:
            light.last_seen = clock.now()
            if battery is not None:
                light.battery = battery
            if rssi is not None:
                light.rssi = rssi
            s.add(light)
            s.commit()


def take_pending(device_id: str) -> list[dict[str, Any]]:
    with write_lock, session() as s:
        rows = list(s.exec(select(DeviceCommand).where(DeviceCommand.device_id == device_id,
                                                       DeviceCommand.delivered_at.is_(None))
                           .order_by(DeviceCommand.id)).all())
        out = []
        for r in rows:
            r.delivered_at = clock.now()
            s.add(r)
            out.append({"id": r.id, "cmd": r.cmd, "seconds": r.seconds, "color": r.color})
        s.commit()
    return out
