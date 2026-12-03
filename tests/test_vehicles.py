from __future__ import annotations

import numpy as np

from app import clock
from app.rules import vehicles as V
from tests.conftest import alerts_of, booking


def obs(gate="GATE-1", plate=None, pass_code=None, ocr=0.95, frames=6, direction="in", cam="CAM-GATE-1"):
    return V.VehicleObservation(camera_id=cam, gate_id=gate, plate_text=plate, ocr_mean=ocr, frames=frames,
                                pass_code=pass_code, direction=direction)


def test_arrived_two_factor(site):
    e = V.handle_observation(obs(plate="KY01AB1234", pass_code="KYV1:P2211A"))
    assert e.status == "ok" and e.confidence == 1.0
    assert booking("DEL-2211").status == "arrived"
    a = alerts_of("vehicle_arrived")
    assert len(a) == 1 and "SUP-GATE" in a[0].routed_to
    assert e.sources and any(s.type == "booking" for s in e.sources)


def test_wrong_gate(site):
    V.handle_observation(obs(gate="GATE-1", plate="KY02CD5678", pass_code="KYV1:P2190B"))
    assert booking("DEL-2190").status == "wrong_gate"
    assert len(alerts_of("vehicle_wrong_gate")) == 1


def test_early(site):
    clock.advance(minutes=-20)  # slot starts +2 min after seed; early threshold is 10 min
    V.handle_observation(obs(plate="KY01AB1234", pass_code="KYV1:P2211A"))
    assert booking("DEL-2211").status == "early"


def test_plate_only_misread_needs_human(site):
    e = V.handle_observation(obs(plate="KYO1AB1234", pass_code=None, ocr=0.85, frames=4))
    assert e.status == "needs_human" and e.needs_human and e.human_action
    assert booking("DEL-2211").status == "pending_confirm"
    a = alerts_of("vehicle_needs_confirm")
    assert len(a) == 1
    # supervisor confirms -> arrived and the confirm alert resolves
    e2 = V.confirm_match(e.data["read_id"], "DEL-2211", True, "SUP-GATE")
    assert e2.status == "ok"
    assert booking("DEL-2211").status == "arrived"
    assert alerts_of("vehicle_needs_confirm")[0].status == "resolved"


def test_unexpected_vehicle_stores_hash_only(site):
    from sqlmodel import select

    from app.db import session
    from app.models import VehicleRead

    e = V.handle_observation(obs(plate="KY99ZZ0000"))
    assert e.status == "unmatched"
    assert len(alerts_of("unexpected_vehicle")) == 1
    with session() as s:
        reads = list(s.exec(select(VehicleRead)).all())
    assert reads and all(r.plate_text is None for r in reads if r.booking_id is None)
    assert all(r.plate_hash for r in reads)
    assert "KY99ZZ0000" not in alerts_of("unexpected_vehicle")[0].message
    clock.advance(hours=25)
    assert V.expire_unmatched_reads() >= 1


def test_not_arrived(site):
    clock.advance(minutes=2)
    out = V.check_not_arrived()
    assert any(e.data["delivery_id"] == "DEL-2230" for e in out)
    assert booking("DEL-2230").status == "not_arrived"
    assert len(alerts_of("vehicle_not_arrived")) == 1


def test_cannot_determine_when_camera_down(tmp_path, monkeypatch):
    from datetime import datetime

    from app import db
    from app.seed import seed

    monkeypatch.setenv("AMBER_MOCK_DIR", str(tmp_path / "mock"))
    monkeypatch.setenv("AMBER_DISABLE_CAMERAS", "CAM-GATE-2")
    db.use_db(tmp_path / "t.db")
    clock.freeze(datetime(2026, 12, 3, 14, 0, 0))
    try:
        seed()
        clock.advance(minutes=2)
        out = V.check_not_arrived()
        e = next(e for e in out if e.data["delivery_id"] == "DEL-2230")
        assert e.status == "needs_human"
        assert booking("DEL-2230").status == "cannot_determine"
        assert len(alerts_of("vehicle_cannot_determine")) == 1
        assert not alerts_of("vehicle_not_arrived")
    finally:
        clock.unfreeze()


def test_left_without_unloading(site):
    V.handle_observation(obs(plate="KY01AB1234", pass_code="KYV1:P2211A"))
    clock.advance(minutes=5)
    e = V.handle_observation(obs(plate="KY01AB1234", pass_code="KYV1:P2211A", direction="out"))
    assert booking("DEL-2211").status == "left_without_unloading"
    assert e.data["gate_dwell_minutes"] == 5.0
    assert len(alerts_of("left_without_unloading")) == 1


def test_duplicate_sighting_no_new_alert(site):
    V.handle_observation(obs(plate="KY01AB1234", pass_code="KYV1:P2211A"))
    e = V.handle_observation(obs(plate="KY01AB1234", pass_code="KYV1:P2211A"))
    assert e.data.get("duplicate")
    assert len(alerts_of("vehicle_arrived")) == 1


def test_slot_conflict(site):
    out = V.check_slot_conflicts()
    assert any(e.data["booking_id"] == "BK-2190" for e in out)
    V.check_slot_conflicts()
    assert len(alerts_of("slot_conflict")) == 1  # deduped


def test_plate_crop_never_full_frame(site, tmp_path):
    from app.vision import crops

    frame = np.zeros((720, 1280, 3), np.uint8)
    assert crops.save_crop(frame, [0, 0, 1280, 720], "t") is None
    p = crops.save_crop(frame, [100, 100, 300, 160], "t")
    assert p is not None
