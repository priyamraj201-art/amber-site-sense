"""Create, merge, route, acknowledge, resolve alerts. Every change writes an AlertEvent (audit trail)."""
from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any

from sqlmodel import select

from app import clock
from app.alerts import routing, sse
from app.db import session, write_lock
from app.envelope import Envelope
from app.models import Alert, AlertEvent
from app.settings import S

log = logging.getLogger("alerts")


def _event(s: Any, alert_id: int, kind: str, actor: str, note: str | None = None) -> None:
    s.add(AlertEvent(alert_id=alert_id, kind=kind, actor=actor, at=clock.now(), note=note))


def to_dict(a: Alert, events: list[AlertEvent] | None = None, display: bool = False) -> dict[str, Any]:
    """Alert as JSON. `display=True` (web UI and SSE only, never MCP) adds `display_message` in plain words."""
    d = a.model_dump()
    for k in ("created_at", "updated_at", "acked_at", "resolved_at", "last_escalated_at"):
        d[k] = clock.iso(d.get(k))
    d["human_reported"] = a.origin == "supervisor"
    d["snapshot_url"] = f"/snapshots/{a.snapshot_path}" if a.snapshot_path else None
    if events is not None:
        d["trail"] = [{"kind": e.kind, "actor": e.actor, "at": clock.iso(e.at), "note": e.note} for e in events]
    if display:
        from app import display as dsp

        try:
            d.update(dsp.alert_dict_extra(a))
        except Exception:  # noqa: BLE001  (wording must never break alerting)
            log.exception("display_message failed for alert %s", a.id)
            d["display_message"] = a.message
    return d


def raise_alert(
    type: str,
    message: str,
    *,
    envelope: Envelope | None = None,
    dedup_key: str | None = None,
    zone_ids: list[str | None] = (),
    extra_roles: list[str] = (),
    carton_id: int | None = None,
    booking_id: str | None = None,
    equipment_id: str | None = None,
    camera_id: str | None = None,
    snapshot_path: str | None = None,
    origin: str = "rule",
    created_by: str = "system",
    severity: str | None = None,
) -> Alert:
    sev = severity or routing.SEVERITY.get(type, "info")
    now = clock.now()
    key = dedup_key or (f"{type}:carton:{carton_id}" if carton_id else f"{type}:booking:{booking_id}" if booking_id
                        else f"{type}:equipment:{equipment_id}" if equipment_id else None)
    merge_window = timedelta(seconds=float(S("alerts.merge_window_s", 60)))
    with write_lock, session() as s:
        if key:
            existing = s.exec(select(Alert).where(Alert.dedup_key == key).order_by(Alert.id.desc())).first()
            # one open alert per key; a resolved one is only re-used if it was *auto*-resolved in the merge window
            # (prevents flapping), otherwise a fresh alert is raised.
            if existing and (existing.status != "resolved"
                             or (existing.resolved_at and now - existing.resolved_at <= merge_window
                                 and type in ("vehicle_arrived",))):
                existing.count += 1
                existing.updated_at = now
                if envelope is not None:
                    existing.envelope = envelope.model_dump()
                s.add(existing)
                _event(s, existing.id, "commented", "system", f"duplicate merged (x{existing.count})")
                s.commit()
                s.refresh(existing)
                sse.publish("alert_update", to_dict(existing, display=True), None)
                return existing
        routed = routing.route(type, zone_ids=list(zone_ids), extra_roles=list(extra_roles))
        primary_zone = next((z for z in zone_ids if z), None)
        a = Alert(type=type, severity=sev, carton_id=carton_id, booking_id=booking_id, equipment_id=equipment_id,
                  camera_id=camera_id, zone_id=primary_zone, dedup_key=key, message=message,
                  envelope=envelope.model_dump() if envelope else {}, snapshot_path=snapshot_path,
                  origin=origin, created_by=created_by, routed_to=routed, digest=(sev == "info"),
                  created_at=now, updated_at=now)
        s.add(a)
        s.commit()
        s.refresh(a)
        _event(s, a.id, "created", created_by, message)
        _event(s, a.id, "routed", "router", ", ".join(routed) + (" (digest)" if a.digest else " (push)"))
        s.commit()
    log.info("ALERT %s [%s] -> %s: %s", type, sev, routed, message)
    sse.publish("alert", to_dict(a, display=True), None)
    return a


def get(alert_id: int) -> tuple[Alert | None, list[AlertEvent]]:
    with session() as s:
        a = s.get(Alert, alert_id)
        ev = list(s.exec(select(AlertEvent).where(AlertEvent.alert_id == alert_id).order_by(AlertEvent.id)).all())
        return a, ev


def ack(alert_id: int, actor: str, note: str | None = None) -> Alert | None:
    with write_lock, session() as s:
        a = s.get(Alert, alert_id)
        if not a:
            return None
        if a.status == "open":
            a.status = "acknowledged"
            a.acked_by, a.acked_at = actor, clock.now()
        a.updated_at = clock.now()
        s.add(a)
        _event(s, a.id, "acked", actor, note)
        s.commit()
        s.refresh(a)
    sse.publish("alert_update", to_dict(a, display=True), None)
    return a


def resolve(alert_id: int, actor: str, note: str | None = None) -> Alert | None:
    with write_lock, session() as s:
        a = s.get(Alert, alert_id)
        if not a:
            return None
        a.status = "resolved"
        a.resolved_note = note
        a.resolved_at = a.updated_at = clock.now()
        s.add(a)
        _event(s, a.id, "resolved", actor, note)
        s.commit()
        s.refresh(a)
    sse.publish("alert_update", to_dict(a, display=True), None)
    return a


def comment(alert_id: int, actor: str, note: str) -> None:
    with write_lock, session() as s:
        _event(s, alert_id, "commented", actor, note)
        s.commit()


def auto_resolve_carton(carton_id: int, types: tuple[str, ...], note: str) -> list[int]:
    with session() as s:
        ids = [a.id for a in s.exec(select(Alert).where(Alert.carton_id == carton_id, Alert.status != "resolved")).all()
               if a.type in types]
    for i in ids:
        resolve(i, "system", note)
    return ids


def open_alerts(zone_id: str | None = None, type: str | None = None, role: str | None = None,
                include_resolved: bool = False) -> list[Alert]:
    with session() as s:
        q = select(Alert).order_by(Alert.id.desc())
        rows = list(s.exec(q).all())
    out = []
    for a in rows:
        if not include_resolved and a.status == "resolved":
            continue
        if zone_id and a.zone_id != zone_id:
            continue
        if type and a.type != type:
            continue
        if role and role not in (a.routed_to or []) and role not in (a.escalated_to or []):
            continue
        out.append(a)
    return out


def escalate_due() -> list[int]:
    """Warning/critical alerts still open after escalate_after_min go up the chain (LEAD-LOG, then PM)."""
    from app.settings import zones_cfg

    chain: list[str] = zones_cfg()["escalation_chain"]
    after = timedelta(minutes=float(S("alerts.escalate_after_min", 1)))
    now = clock.now()
    done: list[int] = []
    with write_lock, session() as s:
        for a in s.exec(select(Alert).where(Alert.status == "open")).all():
            if a.severity not in ("warning", "critical") or a.escalation_step >= len(chain):
                continue
            since = a.last_escalated_at or a.created_at
            if now - since < after:
                continue
            target = chain[a.escalation_step]
            a.escalation_step += 1
            a.escalated_to = list(dict.fromkeys([*(a.escalated_to or []), target]))
            a.last_escalated_at = now
            a.updated_at = now
            s.add(a)
            _event(s, a.id, "escalated", "escalation", f"unacknowledged {int((now - since).total_seconds())}s -> {target}")
            done.append(a.id)
        s.commit()
        rows = [s.get(Alert, i) for i in done]
    for a in rows:
        if a:
            log.info("ESCALATED alert %s -> %s", a.id, a.escalated_to)
            sse.publish("alert_update", to_dict(a, display=True), None)
    return done
