from __future__ import annotations

import cv2
import numpy as np

from app.amber.base import ask
from app.amber.offline import OfflineProvider
from app.services import find


def test_find_exact_code(site):
    e = find.find_material("BV2401")
    assert e.data.get("matches") or e.data.get("carton")


def test_find_never_seen_needs_human(site):
    e = find.find_material("where is BV2401")
    assert e.status in ("needs_human", "ok")
    if e.status == "ok":
        assert e.sources


def test_find_nonsense_is_unmatched(site):
    e = find.find_material("purple elephant gearbox")
    assert e.status in ("unmatched", "needs_human")
    assert e.status != "ok"


def test_where_does_this_go(site):
    e = find.where_does_this_go("BV2401")
    assert "L2-B2" in e.answer and e.sources


def test_offline_amber_intents(site):
    p = OfflineProvider()
    assert p.route("what is arriving at gate 1?")[0][0] == "expected_arrivals"
    assert p.route("has DEL-2211 arrived?")[0][0] == "vehicle_status"
    assert p.route("where does BV2401 go?")[0][0] == "where_does_this_go"
    assert p.route("light up BV2401")[0][0] == "locate"
    assert p.route("verify serial CH2-SN-77801")[0][0] == "verify_equipment"
    e = ask("what is arriving?", provider=p)
    assert e.status == "ok" and "DEL-2211" in e.answer


def test_label_roundtrip_qr_and_aruco(tmp_path):
    from app import labels
    from app.vision import markers, qr

    lab = labels.carton_label("KYC1:BV2401", "Ball valve", "L2-B2")
    frame = cv2.copyMakeBorder(lab, 60, 60, 60, 60, cv2.BORDER_CONSTANT, value=(255, 255, 255))
    codes = [r.text for r in qr.decode(frame)]
    assert any("KYC1:BV2401" in c for c in codes)
    m = labels.aruco_image(30)
    if m.ndim == 2:
        m = cv2.cvtColor(m, cv2.COLOR_GRAY2BGR)
    found = markers.detect(m)
    ids = [x.id for x in found]
    assert 30 in ids


def test_label_pdf_roundtrip(tmp_path):
    """make_labels -> PDF -> rasterise with PyMuPDF -> decode the QR again."""
    import fitz

    from scripts.make_labels import build
    from app.vision import qr

    out = build(tmp_path)
    pdf = out["cartons_4x6"]
    doc = fitz.open(pdf)
    pix = doc[0].get_pixmap(dpi=150)
    img = np.frombuffer(pix.samples, np.uint8).reshape(pix.h, pix.w, pix.n)[:, :, :3].copy()
    codes = [r.text for r in qr.decode(img)]
    assert any(c.startswith("KYC1:") for c in codes)
