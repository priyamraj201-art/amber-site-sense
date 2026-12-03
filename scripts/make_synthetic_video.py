"""Renders the synthetic demo scenarios into videos/ (no people anywhere; synthetic plates only).

01_gate_pov       POV along 5 cartons of DEL-2211 (DM0402 missing), one crushed box
02_wrong_floor    CAM-HOIST-3: BV2401 in (wrong floor), CH0201 in (correct), BV2402 out (no alert)
03_shelf          CAM-AISLE-2: DM0401 rests on L2-B3 then moves to L2-B2; an unlabelled box rests on L2-B1
04_gate_vehicles  CAM-GATE-1: misread KYO1AB1234 (no pass) -> KY01AB1234 + pass -> KY02CD5678 + pass (wrong gate)
                  -> KY99ZZ0000 (not booked)
05_install_room   CAM-ROOM-L3PR: room marker 31 + CH-2 equipment tag (booked for L4-PR-01) -> wrong_room
gate2             CAM-GATE-2: empty gate (keeps the tile live)
Also writes data/samples/nameplate_ok.jpg / nameplate_wrong.jpg / damaged_box.jpg.

Run: python scripts/make_synthetic_video.py [--only 04]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import labels  # noqa: E402

W, H, FPS = 1280, 720, 15
VID = ROOT / "videos"
SAMPLES = ROOT / "data" / "samples"
KRAFT = (62, 122, 178)
RNG = np.random.default_rng(7)


def writer(name: str) -> cv2.VideoWriter:
    VID.mkdir(exist_ok=True)
    return cv2.VideoWriter(str(VID / f"{name}.mp4"), cv2.VideoWriter_fourcc(*"mp4v"), FPS, (W, H))


def paste(img: np.ndarray, patch: np.ndarray, x: int, y: int) -> None:
    h, w = patch.shape[:2]
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(img.shape[1], x + w), min(img.shape[0], y + h)
    if x1 <= x0 or y1 <= y0:
        return
    img[y0:y1, x0:x1] = patch[y0 - y:y1 - y, x0 - x:x1 - x]


def warp(patch: np.ndarray, amt: float = 0.06) -> np.ndarray:
    h, w = patch.shape[:2]
    src = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
    j = RNG.uniform(-amt, amt, (4, 2)) * [w, h]
    dst = np.float32(src + j)
    dst -= dst.min(axis=0)
    ow, oh = int(dst[:, 0].max()) + 1, int(dst[:, 1].max()) + 1
    M = cv2.getPerspectiveTransform(src, dst)
    return cv2.warpPerspective(patch, M, (ow, oh), borderMode=cv2.BORDER_REPLICATE)


def finish(img: np.ndarray, blur: float = 0.0, noise: float = 4.0) -> np.ndarray:
    if blur > 0:
        k = int(blur) * 2 + 1
        img = cv2.GaussianBlur(img, (k, k), 0)
    n = RNG.normal(0, noise, img.shape)
    return np.clip(img.astype(np.float32) + n, 0, 255).astype(np.uint8)


def qr_label(code: str, size: int = 150) -> np.ndarray:
    q = labels.qr_image(code, box_size=10, border=2)
    q = cv2.resize(q, (size, size), interpolation=cv2.INTER_NEAREST)
    lab = np.full((size + 34, size + 16, 3), 255, np.uint8)
    lab[8:8 + size, 8:8 + size] = q
    cv2.putText(lab, code.split(":")[-1], (10, size + 28), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 2)
    return lab


def carton(code: str | None, w: int = 260, h: int = 230, crushed: bool = False, label: int = 150) -> np.ndarray:
    b = np.full((h, w, 3), KRAFT, np.uint8)
    cv2.line(b, (0, 18), (w, 18), (40, 95, 140), 3)
    cv2.rectangle(b, (0, 0), (w - 1, h - 1), (35, 80, 125), 3)
    if code:
        lab = qr_label(code, label)
        lab = warp(lab, 0.03)
        paste(b, lab, (w - lab.shape[1]) // 2, (h - lab.shape[0]) // 2 + 8)
    if crushed:
        pts = np.array([[0, 0], [w * 0.55, 0], [w * 0.7, h * 0.25], [w, h * 0.18], [w, h], [0, h]], np.int32)
        mask = np.zeros((h, w), np.uint8)
        cv2.fillPoly(mask, [pts], 255)
        b[mask == 0] = (110, 110, 110)
        cv2.line(b, (int(w * 0.55), 0), (int(w * 0.45), int(h * 0.6)), (30, 60, 90), 4)
    return b


# ---- 01 POV ---------------------------------------------------------------------------------------
def s01() -> None:
    vw = writer("01_gate_pov")
    codes = ["BV2401", "BV2402", "BF1201", "YS0601", "DM0401"]  # DM0402 missing
    seq = []
    for i, c in enumerate(codes):
        seq.append((c, i == 2))  # BF1201 crushed
    per = int(2.6 * FPS)
    for i, (code, crushed) in enumerate(seq):
        box = carton(f"KYC1:{code}", 320, 280, crushed=crushed, label=190)
        for f in range(per):
            img = np.full((H, W, 3), (120, 125, 118), np.uint8)
            cv2.rectangle(img, (0, 470), (W, H), (85, 90, 92), -1)  # ground / trolley deck
            p = f / per
            x = int(W - (W + 400) * p) + 40
            sc = 0.9 + 0.2 * np.sin(p * np.pi)
            bb = cv2.resize(box, None, fx=sc, fy=sc)
            paste(img, bb, x, 470 - bb.shape[0] + 40)
            vw.write(finish(img, blur=1 if f % 5 == 0 else 0))
    for _ in range(FPS):
        vw.write(finish(np.full((H, W, 3), (120, 125, 118), np.uint8)))
    vw.release()


# ---- 02 hoist -----------------------------------------------------------------------------------------
def s02() -> None:
    vw = writer("02_wrong_floor")
    moves = [("BV2401", +1), ("CH0201", +1), ("BV2402", -1)]
    per = int(4.0 * FPS)
    for code, d in moves:
        box = carton(f"KYC1:{code}", 280, 240, label=170)
        for f in range(per):
            img = np.full((H, W, 3), (135, 130, 125), np.uint8)
            cv2.rectangle(img, (0, 520), (W, H), (90, 95, 100), -1)
            cv2.putText(img, "HOIST LANDING L3", (40, 60), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (30, 30, 30), 2)
            p = f / (per - 1)
            x = int(-300 + (W + 300) * p) if d > 0 else int(W - (W + 300) * p)
            paste(img, box, x, 300)
            vw.write(finish(img))
        for _ in range(int(1.2 * FPS)):
            vw.write(finish(np.full((H, W, 3), (135, 130, 125), np.uint8)))
    # BV2401 stays on L3 (seen again 35 s later is not needed: direction 'in' is enough)
    vw.release()


# ---- 03 shelf ---------------------------------------------------------------------------------------------
BAYS = {1: 210, 2: 640, 3: 1070}  # marker id -> bay centre x


def shelf_bg() -> np.ndarray:
    img = np.full((H, W, 3), (150, 145, 140), np.uint8)
    cv2.rectangle(img, (40, 500), (W - 40, 540), (110, 95, 80), -1)       # plank
    for mid, cx in BAYS.items():
        m = labels.aruco_image(mid, 90, 14)
        paste(img, m, cx - m.shape[1] // 2, 548)
        cv2.putText(img, f"L2-B{mid}", (cx - 40, 700), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (20, 20, 20), 2)
    for x in (40, 425, 855, W - 50):
        cv2.rectangle(img, (x, 120), (x + 10, 680), (70, 70, 75), -1)  # uprights
    return img


def s03() -> None:
    vw = writer("03_shelf")
    bg = shelf_bg()
    dm = carton("KYC1:DM0401", 250, 220, label=160)
    blank = carton(None, 230, 200)
    total = int(30 * FPS)
    for f in range(total):
        t = f / FPS
        img = bg.copy()
        paste(img, blank, BAYS[1] - 115, 500 - 200)  # unlabelled box resting on L2-B1 all along
        # DM0401: enters 0-2 s, rests on L2-B3 2-13 s, moves 13-16 s, rests on L2-B2 16-30 s
        if t < 2:
            x = int(W + 50 - (W + 50 - (BAYS[3] - 125)) * (t / 2))
            y = 500 - 220 - 120
        elif t < 13:
            x, y = BAYS[3] - 125, 500 - 220
        elif t < 16:
            p = (t - 13) / 3
            x = int(BAYS[3] - 125 + (BAYS[2] - BAYS[3]) * p)
            y = 500 - 220 - int(110 * np.sin(p * np.pi))
        else:
            x, y = BAYS[2] - 125, 500 - 220
        paste(img, dm, x, y)
        vw.write(finish(img))
    vw.release()


# ---- 04 gate ----------------------------------------------------------------------------------------------
def truck(plate: str, pass_code: str | None, delivery: str, scale: float = 1.0) -> np.ndarray:
    tw, th = 760, 560
    t = np.full((th, tw, 3), (118, 122, 120), np.uint8)
    cv2.rectangle(t, (40, 20), (720, 470), (150, 90, 40), -1)            # cab body (blue-ish)
    cv2.rectangle(t, (90, 50), (670, 250), (60, 60, 62), -1)             # windscreen
    cv2.rectangle(t, (20, 420), (740, 520), (30, 30, 30), -1)            # bumper
    cv2.circle(t, (110, 360), 42, (200, 225, 245), -1)
    cv2.circle(t, (650, 360), 42, (200, 225, 245), -1)                   # headlights
    cv2.rectangle(t, (260, 300), (500, 380), (90, 90, 95), -1)           # grille
    p = labels.plate_image(plate, 300, 68)
    paste(t, p, 380 - 150, 470 - 34)
    if pass_code:
        g = labels.gate_pass(pass_code, delivery, 150, 185)
        paste(t, g, 120, 62)
    if scale != 1.0:
        t = cv2.resize(t, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    return t


def gate_bg() -> np.ndarray:
    img = np.full((H, W, 3), (128, 132, 128), np.uint8)
    cv2.rectangle(img, (0, 560), (W, H), (70, 72, 75), -1)
    for x in range(0, W, 160):
        cv2.rectangle(img, (x, 630), (x + 80, 640), (200, 200, 200), -1)
    cv2.putText(img, "GATE 1 NORTH", (30, 50), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (20, 20, 20), 2)
    return img


def drive(vw: cv2.VideoWriter, tr: np.ndarray, blur: float, low_res: int = 1, stop_s: float = 3.0) -> None:
    bg = gate_bg()
    y = H - tr.shape[0] - 30
    enter, leave = int(1.2 * FPS), int(1.2 * FPS)
    stop_x = (W - tr.shape[1]) // 2
    frames = []
    for f in range(enter):
        frames.append(int(W - (W - stop_x) * (f / enter)))
    frames += [stop_x] * int(stop_s * FPS)
    for f in range(leave):
        frames.append(int(stop_x - (stop_x + tr.shape[1]) * (f / leave)))
    for x in frames:
        img = bg.copy()
        paste(img, tr, x, y)
        out = finish(img, blur=blur)
        if low_res > 1:
            out = cv2.resize(cv2.resize(out, (W // low_res, H // low_res), interpolation=cv2.INTER_AREA), (W, H))
        vw.write(out)
    for _ in range(int(2.0 * FPS)):
        vw.write(finish(bg))


def s04() -> None:
    vw = writer("04_gate_vehicles")
    for _ in range(FPS):
        vw.write(finish(gate_bg()))
    drive(vw, truck("KYO1AB1234", None, "", 0.7), blur=1, low_res=3, stop_s=0.6)   # far + low-res, no pass
    drive(vw, truck("KY01AB1234", "KYV1:P2211A", "DEL-2211"), blur=0, low_res=1)
    drive(vw, truck("KY02CD5678", "KYV1:P2190B", "DEL-2190"), blur=0, low_res=1)
    drive(vw, truck("KY99ZZ0000", None, ""), blur=0, low_res=1)
    vw.release()


def s_gate2() -> None:
    vw = writer("gate2")
    bg = gate_bg()
    cv2.rectangle(bg, (0, 25), (400, 60), (128, 132, 128), -1)
    cv2.putText(bg, "GATE 2 SOUTH", (30, 50), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (20, 20, 20), 2)
    for _ in range(10 * FPS):
        vw.write(finish(bg))
    vw.release()


# ---- 05 install room ----------------------------------------------------------------------------------------
def s05() -> None:
    vw = writer("05_install_room")
    img0 = np.full((H, W, 3), (160, 165, 160), np.uint8)
    cv2.rectangle(img0, (0, 560), (W, H), (100, 100, 100), -1)
    m = labels.aruco_image(31, 140, 20)
    paste(img0, m, 80, 80)
    cv2.putText(img0, "L3-PR-01 PLANT ROOM", (60, 290), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (20, 20, 20), 2)
    cv2.rectangle(img0, (420, 200), (1180, 620), (95, 100, 105), -1)       # chiller body
    cv2.rectangle(img0, (440, 220), (1160, 300), (70, 75, 80), -1)
    for x in range(460, 1160, 40):
        cv2.line(img0, (x, 320), (x, 600), (80, 85, 90), 2)
    tag = labels.equipment_tag("KYE1:CH2EQP", "CH-2", 210, 260)
    paste(img0, tag, 500, 330)
    for f in range(int(10 * FPS)):
        dx, dy = int(4 * np.sin(f / 7)), int(3 * np.cos(f / 9))
        M = np.float32([[1, 0, dx], [0, 1, dy]])
        img = cv2.warpAffine(img0, M, (W, H), borderMode=cv2.BORDER_REPLICATE)
        vw.write(finish(img))
    vw.release()


def samples() -> None:
    SAMPLES.mkdir(parents=True, exist_ok=True)
    ok = labels.nameplate("Trane (sample)", "CVHF-0500", "CH2-SN-77801")
    bad = labels.nameplate("Trane (sample)", "CVHF-0500", "CH2-SN-77810")
    cv2.imwrite(str(SAMPLES / "nameplate_ok.jpg"), finish(warp(ok, 0.03), noise=3))
    cv2.imwrite(str(SAMPLES / "nameplate_wrong.jpg"), finish(warp(bad, 0.03), noise=3))
    dmg = carton("KYC1:BF1201", 420, 360, crushed=True, label=200)
    cv2.imwrite(str(SAMPLES / "damaged_box.jpg"), finish(dmg, noise=3))


ALL = {"01": s01, "02": s02, "03": s03, "04": s04, "05": s05, "gate2": s_gate2, "samples": samples}

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*")
    a = ap.parse_args()
    for k, fn in ALL.items():
        if a.only and k not in a.only:
            continue
        print(f"[videos] rendering {k}")
        fn()
    print(f"[videos] done -> {VID}")
