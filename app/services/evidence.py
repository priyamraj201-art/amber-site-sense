"""Evidence pack (§14): ZIP with a one-page PDF + JSON + crops/photos/clip for supplier disputes."""
from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path
from typing import Any

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from sqlmodel import select

from app import clock
from app.db import session
from app.envelope import Envelope, env
from app.models import Alert, AlertEvent, DeliveryIssue, ProofClip, VehicleRead
from app.services import deliveries
from app.settings import OUTPUT, PROOF, SNAPSHOTS


def build(delivery_id: str) -> tuple[Path | None, dict[str, Any]]:
    d, b, cs = deliveries.get_delivery(delivery_id.upper())
    if d is None:
        return None, {}
    st = deliveries.status(d.id)
    with session() as s:
        reads = list(s.exec(select(VehicleRead).where(VehicleRead.booking_id == (b.id if b else ""))).all())
        issues = list(s.exec(select(DeliveryIssue).where(DeliveryIssue.delivery_id == d.id)).all())
        clips = list(s.exec(select(ProofClip).where(ProofClip.delivery_id == d.id)).all())
        carton_ids = [c.id for c in cs]
        al = [a for a in s.exec(select(Alert)).all()
              if (b and a.booking_id == b.id) or (a.carton_id in carton_ids)]
        trail = {a.id: [e.model_dump(mode="json") for e in
                        s.exec(select(AlertEvent).where(AlertEvent.alert_id == a.id).order_by(AlertEvent.id)).all()]
                 for a in al}
    pack = {"generated_at": clock.iso(clock.now()), "delivery": d.model_dump(mode="json"),
            "booking": b.model_dump(mode="json") if b else None, "status": st.model_dump(),
            "gate_reads": [r.model_dump(mode="json") for r in reads],
            "issues": [i.model_dump(mode="json") for i in issues],
            "proof_clips": [c.model_dump(mode="json") for c in clips],
            "alerts": [{**a.model_dump(mode="json"), "trail": trail[a.id]} for a in al],
            "_note": "Booking/PO data come from MOCK Kaya sources (data/kaya_mock)."}
    pdf = _pdf(pack)
    out = OUTPUT / f"evidence_{d.id}_{clock.now().strftime('%Y%m%d_%H%M%S')}.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("summary.pdf", pdf)
        z.writestr("evidence.json", json.dumps(pack, indent=2, default=str))
        files = {r.plate_crop_path for r in reads if r.plate_crop_path}
        for a in al:
            if a.snapshot_path:
                files.add(a.snapshot_path)
        for f in files:
            p = SNAPSHOTS / f
            if p.exists():
                z.write(p, f"crops/{f}")
        for i in issues:
            for it in i.damaged_items:
                if it.get("photo") and (PROOF / it["photo"]).exists():
                    z.write(PROOF / it["photo"], f"photos/{Path(it['photo']).name}")
        for c in clips:
            if c.path and (PROOF / c.path).exists():
                z.write(PROOF / c.path, f"pod/{Path(c.path).name}")
    return out, pack


def _pdf(p: dict[str, Any]) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    W, H = A4
    y = H - 20 * mm

    def line(txt: str, size: int = 10, bold: bool = False, gap: float = 5.5) -> None:
        nonlocal y
        c.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        for chunk in [txt[i:i + 110] for i in range(0, len(txt), 110)] or [""]:
            if y < 15 * mm:
                c.showPage()
                y = H - 20 * mm
                c.setFont("Helvetica-Bold" if bold else "Helvetica", size)
            c.drawString(15 * mm, y, chunk)
            y -= gap * mm

    d, b, st = p["delivery"], p["booking"] or {}, p["status"]["data"]
    line(f"Delivery evidence pack - {d['id']}", 16, True, 9)
    line(f"Generated {p['generated_at']} by Amber Site Sense. Booking/PO data: MOCK Kaya sources.", 8)
    line("Booking", 12, True, 7)
    line(f"{d['event_name']} | carrier {b.get('carrier')} | slot {st.get('slot')} at {b.get('expected_gate_id')}")
    line(f"Status: {b.get('status')} | arrived {b.get('arrived_at')} at {b.get('arrived_gate_id')} | "
         f"match confidence {b.get('match_confidence')}")
    line("Gate reads", 12, True, 7)
    for r in p["gate_reads"]:
        line(f"VR-{r['id']} {r['camera_id']} plate {r['plate_text']} pass {r['pass_code']} ocr {r['ocr_conf']} "
             f"frames {r['frames']} -> {r['match_status']} ({r['match_confidence']}) at {r['seen_at']}")
    line("Proof of delivery", 12, True, 7)
    line(f"Expected {', '.join(st.get('expected', []))}")
    line(f"Seen {', '.join(f'{k}@{v}s' for k, v in (st.get('seen_offsets') or {}).items())}")
    line(f"Missing {', '.join(st.get('missing', [])) or 'none'}")
    line("Issues", 12, True, 7)
    for i in p["issues"]:
        line(f"ISSUE-{i['id']} missing {[x.get('code') for x in i['missing_items']]} damaged "
             f"{[(x.get('code'), x.get('note')) for x in i['damaged_items']]} source {i['source']}")
    line("Alerts and acknowledgement trail", 12, True, 7)
    for a in p["alerts"]:
        line(f"ALERT-{a['id']} {a['type']} [{a['severity']}] {a['status']} -> {', '.join(a['routed_to'])}: {a['message']}", 8)
        for e in a["trail"]:
            line(f"    {e['at']} {e['kind']} by {e['actor']} {e.get('note') or ''}", 8, gap=4.5)
    c.showPage()
    c.save()
    return buf.getvalue()


def evidence_pack(delivery_id: str) -> Envelope:
    path, pack = build(delivery_id)
    if path is None:
        return env("unmatched", f"No delivery {delivery_id}.", confidence=0.0, human_action="Check the delivery id.")
    url = f"/output/{path.name}"
    st = pack["status"]["data"]
    return env("ok", f"Evidence pack for {delivery_id} ready: {url}", confidence=1.0,
               data={"url": url, "missing": st.get("missing"), "issues": len(pack["issues"]),
                     "alerts": len(pack["alerts"]), "gate_reads": len(pack["gate_reads"])},
               sources=[{"type": "booking", "id": delivery_id.upper(), "ref": "Last Mile calendar (mock)"},
                        {"type": "evidence_pack", "id": path.name, "ref": url}])
