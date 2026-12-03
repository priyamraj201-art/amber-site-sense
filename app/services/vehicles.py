"""vehicle_status (by delivery id or plate) for Amber/MCP."""
from __future__ import annotations

import time

from sqlmodel import select

from app import clock
from app.db import session
from app.envelope import Envelope, env
from app.models import DeliveryBooking, VehicleRead
from app.plates import best_match, normalise, plate_hash


def vehicle_status(key: str) -> Envelope:
    t0 = time.perf_counter()
    k = key.strip().upper()
    with session() as s:
        books = list(s.exec(select(DeliveryBooking)).all())
    b = next((x for x in books if x.delivery_id == k or x.id == k), None)
    if b is None and normalise(k):
        bid, dist, margin = best_match(normalise(k), {x.id: x.expected_plate for x in books})
        b = next((x for x in books if x.id == bid), None)
        if b is None:
            with session() as s:
                hits = s.exec(select(VehicleRead).where(VehicleRead.plate_hash == plate_hash(k))).all()
            return env("unmatched", f"{key} is not a booked delivery or expected plate"
                                    f"{' (an unmatched vehicle with that plate was seen; plate not stored)' if hits else ''}.",
                       confidence=0.0, human_action="Check the delivery id or plate with the gate supervisor.",
                       data={"key": key}, started=t0)
    if b is None:
        return env("unmatched", f"No booking for {key}.", confidence=0.0, human_action="Check the id.", started=t0)
    with session() as s:
        reads = list(s.exec(select(VehicleRead).where(VehicleRead.booking_id == b.id)).all())
    data = {"delivery_id": b.delivery_id, "booking_id": b.id, "status": b.status, "expected_gate": b.expected_gate_id,
            "slot": f"{clock.hhmm(b.slot_start)}-{clock.hhmm(b.slot_end)}", "arrived_at": clock.iso(b.arrived_at),
            "arrived_gate": b.arrived_gate_id, "exited_at": clock.iso(b.exited_at), "match_confidence": b.match_confidence,
            "plate_crop_url": f"/snapshots/{b.plate_crop_path}" if b.plate_crop_path else None,
            "reads": [{"id": r.id, "camera": r.camera_id, "plate": r.plate_text, "pass": r.pass_code,
                       "ocr": r.ocr_conf, "frames": r.frames, "match": r.match_status, "at": clock.iso(r.seen_at)}
                      for r in reads]}
    srcs = [{"type": "booking", "id": b.delivery_id,
             "ref": f"Last Mile calendar (mock) slot {data['slot']} {b.expected_gate_id}"}]
    srcs += [{"type": "camera_frame", "id": r.camera_id, "timestamp": clock.iso(r.seen_at),
              "snapshot_url": f"/snapshots/{r.plate_crop_path}" if r.plate_crop_path else None} for r in reads]
    st = b.status
    if st in ("arrived", "early", "unloading", "completed", "wrong_gate", "left_without_unloading"):
        ans = f"{b.delivery_id} arrived at {b.arrived_gate_id} at {clock.hhmm(b.arrived_at)} ({st.replace('_', ' ')})."
        return env("ok", ans, data=data, confidence=b.match_confidence or 0.9, sources=srcs, started=t0)
    if st == "not_arrived":
        return env("ok", f"No. {b.delivery_id} has not arrived; its {data['slot']} slot at {b.expected_gate_id} has passed.",
                   data=data, confidence=0.95, sources=srcs, started=t0)
    if st == "cannot_determine":
        return env("needs_human", f"Cannot tell if {b.delivery_id} arrived: the {b.expected_gate_id} camera was offline.",
                   data=data, confidence=0.3, sources=srcs, started=t0,
                   human_action=f"Receiver: check with the {b.expected_gate_id} gate.")
    if st == "pending_confirm":
        return env("needs_human", f"A vehicle that may be {b.delivery_id} is at the gate awaiting confirmation.",
                   data=data, confidence=0.7, sources=srcs, started=t0,
                   human_action="Gate supervisor: confirm the plate match on the supervisor app.")
    return env("ok", f"{b.delivery_id} not arrived yet; slot {data['slot']} at {b.expected_gate_id}.", data=data,
               confidence=1.0, sources=srcs, started=t0)
