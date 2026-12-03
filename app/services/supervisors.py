"""Supervisor network operations shared by the API, MCP and Amber."""
from __future__ import annotations

import statistics
import time
from typing import Any

from sqlmodel import select

from app import clock
from app.alerts import routing, service as alerts
from app.db import session
from app.envelope import Envelope, env
from app.models import Alert, AlertEvent, Carton, Supervisor, Zone

REPORT_TYPES = ["blocked access", "material missing", "damaged", "wrong delivery", "logistics issue", "other"]


def list_open(zone_id: str | None = None, type: str | None = None, role: str | None = None) -> Envelope:
    t0 = time.perf_counter()
    rows = alerts.open_alerts(zone_id=zone_id, type=type, role=role)
    data = {"alerts": [alerts.to_dict(a) for a in rows]}
    srcs = [{"type": "alert", "id": f"ALERT-{a.id}", "ref": f"{a.type} ({a.origin}) -> {', '.join(a.routed_to)}"}
            for a in rows]
    if not rows:
        return env("ok", f"No open alerts{' for ' + zone_id if zone_id else ''}.", data=data, confidence=1.0,
                   sources=[{"type": "alert_table", "id": "alerts", "ref": "queried just now"}], started=t0)
    by: dict[str, int] = {}
    for a in rows:
        by[a.type] = by.get(a.type, 0) + 1
    ans = f"{len(rows)} open alert(s): " + ", ".join(f"{k.replace('_', ' ')} x{v}" for k, v in by.items()) + "."
    return env("ok", ans, data=data, confidence=1.0, sources=srcs, started=t0)


def post(role_id: str, zone_id: str, type: str, note: str, carton_code: str | None = None,
         photo_path: str | None = None, confirm: bool = True, via: str = "supervisor") -> Envelope:
    with session() as s:
        sup = s.get(Supervisor, role_id)
        zone = s.get(Zone, zone_id)
        c = s.exec(select(Carton).where(Carton.label_code == (carton_code if (carton_code or "").startswith("KYC1:")
                                                               else f"KYC1:{carton_code}"))).first() if carton_code else None
    if not sup or not zone:
        return env("unmatched", f"Unknown {'role ' + role_id if not sup else 'zone ' + zone_id}.", confidence=0.0,
                   human_action="Pick a valid role and zone.")
    msg = f"[human-reported by {role_id}] {type}: {note}"
    srcs = [{"type": "supervisor_post", "id": role_id, "ref": f"zone {zone_id}"}]
    if c:
        srcs.append({"type": "carton_label", "id": c.label_code, "ref": c.item_name})
    if not confirm:
        return env("needs_human", f"Post to {zone_id}: '{msg}'? Call again with confirm=true.", confidence=1.0,
                   data={"needs_confirmation": True}, sources=srcs, human_action="Confirm posting this alert.")
    a = alerts.raise_alert("supervisor_report", msg, zone_ids=[zone_id], carton_id=c.id if c else None,
                           origin="supervisor", created_by=role_id, snapshot_path=None,
                           dedup_key=f"supervisor_report:{role_id}:{int(time.time() * 1000)}")
    if photo_path:
        alerts.comment(a.id, role_id, f"photo: /proof/{photo_path}")
    srcs.append({"type": "alert", "id": f"ALERT-{a.id}", "ref": "supervisor_report (human-reported)"})
    e = env("ok", f"Posted to {zone_id} supervisors ({', '.join(a.routed_to)}), marked human-reported.",
            confidence=1.0, data={"alert_id": a.id, "routed_to": a.routed_to, "human_reported": True}, sources=srcs)
    with session() as s:
        aa = s.get(Alert, a.id)
        aa.envelope = e.model_dump()
        s.add(aa)
        s.commit()
    return e


def network() -> dict[str, Any]:
    with session() as s:
        sups = list(s.exec(select(Supervisor)).all())
        all_alerts = list(s.exec(select(Alert)).all())
        acks = list(s.exec(select(AlertEvent).where(AlertEvent.kind == "acked")).all())
    first_ack: dict[int, Any] = {}
    for e in acks:
        first_ack.setdefault(e.alert_id, e.at)
    out = []
    for sp in sups:
        mine = [a for a in all_alerts if sp.id in (a.routed_to or []) or sp.id in (a.escalated_to or [])]
        tta = [(first_ack[a.id] - a.created_at).total_seconds() for a in mine if a.id in first_ack]
        out.append({"id": sp.id, "zones": sp.zone_ids, "on_shift": sp.on_shift, "backup": sp.backup_id,
                    "level": sp.escalation_level, "device_id": sp.device_id,
                    "open": sum(1 for a in mine if a.status == "open"),
                    "acked": sum(1 for a in mine if a.status == "acknowledged"),
                    "escalations": sum(1 for a in mine if sp.id in (a.escalated_to or [])),
                    "median_tta_s": round(statistics.median(tta), 1) if tta else None})
    return {"supervisors": out, "report_types": REPORT_TYPES,
            "zones": [{"id": z, "primary": routing.primary_for_zone(z)} for z in
                      ("Z-GATE", "Z-L1", "Z-L2", "Z-L3", "Z-L4")], "now": clock.iso(clock.now())}
