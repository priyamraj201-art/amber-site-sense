from __future__ import annotations

from app import clock, devices
from app.alerts import routing, service
from app.rules import cartons as C
from tests.conftest import alerts_of


def o(code, cam, **kw):
    return C.CartonObservation(code=f"KYC1:{code}", camera_id=cam, **kw)


def test_wrong_floor_inbound(site):
    e = C.handle(o("BV2401", "CAM-HOIST-3", direction="in"))
    assert e.data["rule"] == "wrong_floor"
    a = alerts_of("wrong_floor")
    assert len(a) == 1 and "SUP-L3" in a[0].routed_to and "SUP-L2" in a[0].routed_to


def test_outbound_never_alerts(site):
    C.handle(o("BV2402", "CAM-HOIST-3", direction="out"))
    assert not alerts_of("wrong_floor")


def test_right_floor_no_alert(site):
    C.handle(o("CH0201", "CAM-HOIST-3", direction="in"))
    assert not alerts_of("wrong_floor")


def test_unknown_direction_needs_two_sightings(site):
    C.handle(o("BV2401", "CAM-HOIST-3"))
    assert not alerts_of("wrong_floor")
    clock.advance(seconds=31)
    C.handle(o("BV2401", "CAM-HOIST-3"))
    assert len(alerts_of("wrong_floor")) == 1


def test_wrong_floor_dedup(site):
    C.handle(o("BV2401", "CAM-HOIST-3", direction="in"))
    C.handle(o("BV2401", "CAM-HOIST-3", direction="in"))
    a = alerts_of("wrong_floor")
    assert len(a) == 1 and a[0].count == 2


def test_wrong_shelf_then_put_away(site):
    e = C.handle(o("BV2401", "CAM-AISLE-2", shelf_id="L2-B1", resting=True, read_count=2))
    assert e.data["rule"] == "wrong_shelf"
    cmds = devices.take_pending("shelf-light-01")  # L2-B2 is the right shelf -> blink
    assert cmds and cmds[0]["cmd"] == "blink"
    e = C.handle(o("BV2401", "CAM-AISLE-2", shelf_id="L2-B2", resting=True, read_count=2))
    assert e.data["rule"] == "put_away_confirmed"
    assert alerts_of("wrong_shelf")[0].status == "resolved"


def test_unknown_code_is_unmatched_no_alert(site):
    e = C.handle(o("ZZ9999", "CAM-AISLE-2"))
    assert e.status == "unmatched" and e.needs_human
    assert not alerts_of("wrong_floor") and not alerts_of("wrong_shelf")


def test_routing_backup_and_escalation(site):
    r = routing.route("wrong_floor", zone_ids=["Z-L3", "Z-L2"])
    assert r[:2] == ["SUP-L3", "SUP-L2"]
    a = service.raise_alert("wrong_floor", "test", zone_ids=["Z-L2"], dedup_key="t1")
    assert service.escalate_due() == []
    clock.advance(minutes=1, seconds=1)
    assert service.escalate_due() == [a.id]
    clock.advance(minutes=1, seconds=1)
    service.escalate_due()
    got, _ = service.get(a.id)
    assert got.escalated_to == ["LEAD-LOG", "PM-01"]
    # acked alerts stop escalating
    b = service.raise_alert("wrong_shelf", "t2", zone_ids=["Z-L2"], dedup_key="t2")
    service.ack(b.id, "SUP-L2")
    clock.advance(minutes=5)
    assert b.id not in service.escalate_due()


def test_info_alerts_are_digest_and_not_escalated(site):
    a = service.raise_alert("vehicle_arrived", "x", zone_ids=["Z-GATE"], dedup_key="t3")
    assert a.digest
    clock.advance(minutes=10)
    assert a.id not in service.escalate_due()


def test_device_key_and_queue(site):
    assert devices.check_key("shelf-light-01", "dev-key-01")
    assert not devices.check_key("shelf-light-01", "wrong")
    r = devices.queue_for_shelf("L2-B3", "blink", 5)
    assert r["queued"] and r["device_id"] == "shelf-light-02"
    assert devices.take_pending("shelf-light-02")[0]["cmd"] == "blink"
    assert devices.take_pending("shelf-light-02") == []
    assert not devices.queue_for_shelf("L2-B1", "blink")["queued"]  # no light on that shelf
