"""SQLModel tables (Â§5). Shaped like Kaya's tables so the logic can be ported."""
from __future__ import annotations

from pydantic import NaiveDatetime as datetime  # site-local naive times (see app/clock.py)
from typing import Any, Optional

from sqlalchemy import JSON, Column
from sqlmodel import Field, SQLModel


def J(default: Any = None) -> Any:
    return Field(default_factory=(lambda: [] if default is None else default), sa_column=Column(JSON))


def JD() -> Any:
    return Field(default_factory=dict, sa_column=Column(JSON))


# ---- mock Kaya-shaped ----------------------------------------------------
class Project(SQLModel, table=True):
    id: str = Field(primary_key=True)
    name: str


class StorageFacility(SQLModel, table=True):
    id: str = Field(primary_key=True)
    project_id: str
    name: str
    level: int


class PurchaseOrder(SQLModel, table=True):
    id: str = Field(primary_key=True)
    po_number: str = Field(index=True)
    supplier: str
    lines: list = J()


class Delivery(SQLModel, table=True):
    id: str = Field(primary_key=True)
    event_name: str
    po_ids: list = J()
    storage_facility_id: Optional[str] = None
    date: Optional[datetime] = None
    status: str = "scheduled"


class DeliveryIssue(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    delivery_id: str = Field(index=True)
    missing_items: list = J()
    wrong_items: list = J()
    damaged_items: list = J()
    evidence: list = J()
    created_at: datetime
    source: str = "system"


# ---- new -----------------------------------------------------------------
class Gate(SQLModel, table=True):
    id: str = Field(primary_key=True)
    name: str
    camera_id: str
    zone_id: str
    allowed_vehicle_classes: list = J()
    display_name: Optional[str] = None  # plain words for supervisors, e.g. "Gate 1 (North)" (app/display.py)


class DeliveryBooking(SQLModel, table=True):
    id: str = Field(primary_key=True)
    delivery_id: str = Field(index=True)
    carrier: str
    expected_plate: str
    plate_hash: str
    driver_id: str
    pass_code: str = Field(unique=True)
    expected_gate_id: str
    slot_start: datetime
    slot_end: datetime
    cargo_summary: str
    needs_hoist: bool = False
    needs_crane: bool = False
    status: str = "scheduled"
    arrived_at: Optional[datetime] = None
    arrived_gate_id: Optional[str] = None
    exited_at: Optional[datetime] = None
    match_confidence: Optional[float] = None
    last_mile_synced_at: Optional[datetime] = None
    plate_crop_path: Optional[str] = None
    received_at: Optional[datetime] = None


class VehicleRead(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    camera_id: str
    gate_id: str
    plate_text: Optional[str] = None
    plate_hash: Optional[str] = None
    pass_code: Optional[str] = None
    ocr_conf: float = 0.0
    frames: int = 0
    direction: str = "in"
    booking_id: Optional[str] = None
    match_confidence: float = 0.0
    match_status: str = "unmatched"
    seen_at: datetime
    plate_crop_path: Optional[str] = None
    expires_at: Optional[datetime] = None
    video_offset_s: Optional[float] = None


class Shelf(SQLModel, table=True):
    id: str = Field(primary_key=True)
    facility_id: str
    level: int
    code: str
    marker_id: int
    light_device_id: Optional[str] = None
    display_name: Optional[str] = None  # e.g. "Level 2, Shelf B2"


class Room(SQLModel, table=True):
    id: str = Field(primary_key=True)
    level: int
    code: str
    marker_id: int
    name: str
    display_name: Optional[str] = None  # e.g. "Level 3 plant room"


class Carton(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    label_code: str = Field(unique=True, index=True)
    delivery_id: str
    po_number: str
    po_line: int
    part_number: str
    item_name: str
    qty_in_carton: int
    dest_facility_id: str
    dest_level: int
    dest_shelf_id: Optional[str] = None
    status: str = "expected"
    received_at: Optional[datetime] = None
    last_seen_at: Optional[datetime] = None
    last_seen_level: Optional[int] = None
    last_seen_shelf_id: Optional[str] = None
    last_seen_camera_id: Optional[str] = None
    last_snapshot: Optional[str] = None
    last_read_quality: Optional[float] = None
    location_confidence: Optional[float] = None


class Equipment(SQLModel, table=True):
    id: str = Field(primary_key=True)
    tag: str = Field(unique=True)
    label_code: str = Field(unique=True)
    ofci: bool = True
    po_number: str
    po_line: int
    delivery_id: Optional[str] = None
    description: str
    expected_model: str
    expected_serial: str
    install_room_id: str
    status: str = "expected"
    received_serial: Optional[str] = None
    received_model: Optional[str] = None
    installed_room_id: Optional[str] = None
    evidence: list = J()


class Camera(SQLModel, table=True):
    id: str = Field(primary_key=True)
    name: str
    kind: str
    level: Optional[int] = None
    facility_id: Optional[str] = None
    gate_id: Optional[str] = None
    zone_id: Optional[str] = None
    source: Optional[str] = None
    enabled: bool = True
    in_direction: Optional[str] = None
    line: list = J()


class CameraUptime(SQLModel, table=True):
    """One row per camera per minute it delivered frames (for cannot_determine)."""
    id: Optional[int] = Field(default=None, primary_key=True)
    camera_id: str = Field(index=True)
    minute: datetime = Field(index=True)


class Sighting(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    carton_id: int = Field(index=True)
    camera_id: str
    source: str = "cctv"
    level: Optional[int] = None
    shelf_id: Optional[str] = None
    direction: Optional[str] = None
    seen_at: datetime
    snapshot_path: Optional[str] = None
    video_offset_s: Optional[float] = None
    bbox: list = J()
    track_id: Optional[int] = None
    read_count: int = 1
    resting: bool = False


class Zone(SQLModel, table=True):
    id: str = Field(primary_key=True)
    name: str
    kind: str
    level: Optional[int] = None
    display_name: Optional[str] = None  # e.g. "Level 3"


class Supervisor(SQLModel, table=True):
    id: str = Field(primary_key=True)
    role_name: str
    zone_ids: list = J()
    backup_id: Optional[str] = None
    on_shift: bool = True
    device_id: str
    escalation_level: str = "supervisor"


class Alert(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    type: str = Field(index=True)
    severity: str = "info"
    carton_id: Optional[int] = None
    booking_id: Optional[str] = None
    equipment_id: Optional[str] = None
    camera_id: Optional[str] = None
    zone_id: Optional[str] = None
    dedup_key: Optional[str] = Field(default=None, index=True)
    message: str
    envelope: dict = JD()
    snapshot_path: Optional[str] = None
    status: str = "open"
    origin: str = "rule"
    created_by: Optional[str] = None
    routed_to: list = J()
    digest: bool = False
    count: int = 1
    acked_by: Optional[str] = None
    acked_at: Optional[datetime] = None
    escalated_to: list = J()
    escalation_step: int = 0
    last_escalated_at: Optional[datetime] = None
    resolved_note: Optional[str] = None
    resolved_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


class AlertEvent(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    alert_id: int = Field(index=True)
    kind: str
    actor: str
    at: datetime
    note: Optional[str] = None


class ShelfLight(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    device_id: str = Field(unique=True)
    shelf_id: str
    key_hash: str = ""
    last_seen: Optional[datetime] = None
    battery: Optional[float] = None
    rssi: Optional[int] = None


class DeviceCommand(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    device_id: str = Field(index=True)
    cmd: str
    seconds: int = 0
    color: Optional[str] = None
    created_at: datetime
    delivered_at: Optional[datetime] = None


class LiftBooking(SQLModel, table=True):
    """Mock crane/hoist calendar (P2 slot conflicts)."""
    id: str = Field(primary_key=True)
    resource: str  # crane | hoist
    purpose: str
    slot_start: datetime
    slot_end: datetime


class ProofClip(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    delivery_id: str = Field(index=True)
    path: Optional[str] = None
    source: str = "phone"
    codes: list = J()
    created_at: datetime


class UnknownCode(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    code: str = Field(index=True)
    camera_id: Optional[str] = None
    count: int = 1
    first_seen: datetime
    last_seen: datetime
