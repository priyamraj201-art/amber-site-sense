"""Image generators shared by the label PDFs and the synthetic videos: QR codes, gate passes,
number plates (synthetic KY series only) and ArUco markers."""
from __future__ import annotations

import cv2
import numpy as np
import qrcode
from qrcode.constants import ERROR_CORRECT_M

ARUCO_DICT = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)


def qr_image(payload: str, box_size: int = 10, border: int = 4) -> np.ndarray:
    """Black/white QR as a BGR numpy image (error correction M)."""
    q = qrcode.QRCode(error_correction=ERROR_CORRECT_M, box_size=box_size, border=border)
    q.add_data(payload)
    q.make(fit=True)
    img = np.array(q.make_image(fill_color="black", back_color="white").convert("RGB"))
    return cv2.cvtColor(img, cv2.COLOR_RGB2BGR)


def aruco_image(marker_id: int, side_px: int = 300, quiet_px: int = 60) -> np.ndarray:
    m = cv2.aruco.generateImageMarker(ARUCO_DICT, marker_id, side_px)
    m = cv2.copyMakeBorder(m, quiet_px, quiet_px, quiet_px, quiet_px, cv2.BORDER_CONSTANT, value=255)
    return cv2.cvtColor(m, cv2.COLOR_GRAY2BGR)


def _text(img: np.ndarray, text: str, org: tuple[int, int], scale: float, thick: int = 2,
          color: tuple[int, int, int] = (0, 0, 0)) -> None:
    cv2.putText(img, text, org, cv2.FONT_HERSHEY_SIMPLEX, scale, color, thick, cv2.LINE_AA)


def carton_label(code: str, item: str, dest: str, w: int = 600, h: int = 400) -> np.ndarray:
    """White carton label: big QR on the left, human-readable text on the right."""
    img = np.full((h, w, 3), 255, np.uint8)
    q = qr_image(code, box_size=12, border=2)
    s = h - 40
    img[20:20 + s, 20:20 + s] = cv2.resize(q, (s, s), interpolation=cv2.INTER_NEAREST)
    x = s + 40
    _text(img, code.split(":")[-1], (x, 80), 1.3, 3)
    for i, line in enumerate(_wrap(item, 14)[:3]):
        _text(img, line, (x, 140 + i * 40), 0.8, 2)
    _text(img, dest, (x, h - 40), 1.0, 3)
    cv2.rectangle(img, (2, 2), (w - 3, h - 3), (0, 0, 0), 3)
    return img


def gate_pass(code: str, delivery_id: str, w: int = 420, h: int = 520) -> np.ndarray:
    img = np.full((h, w, 3), 255, np.uint8)
    q = qr_image(code, box_size=12, border=2)
    s = w - 60
    img[30:30 + s, 30:30 + s] = cv2.resize(q, (s, s), interpolation=cv2.INTER_NEAREST)
    _text(img, "GATE PASS", (30, s + 75), 1.0, 2)
    _text(img, delivery_id, (30, s + 115), 0.9, 2)
    cv2.rectangle(img, (2, 2), (w - 3, h - 3), (0, 0, 0), 3)
    return img


_PLATE_FONTS = [r"C:\Windows\Fonts\arialnb.ttf", r"C:\Windows\Fonts\bahnschrift.ttf", r"C:\Windows\Fonts\arialbd.ttf",
                "/System/Library/Fonts/Supplemental/Arial Narrow Bold.ttf", "/Library/Fonts/Arial Bold.ttf",
                "/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf"]


def plate_image(text: str, w: int = 520, h: int = 120) -> np.ndarray:
    """Synthetic number plate (white, thick black border, bold condensed text). Only KY-series demo plates."""
    import os

    from PIL import Image, ImageDraw, ImageFont

    font = next((f for f in _PLATE_FONTS if os.path.exists(f)), None)
    if font:
        im = Image.new("RGB", (w, h), (255, 255, 255))
        d = ImageDraw.Draw(im)
        bw = max(4, h // 14)
        d.rectangle([1, 1, w - 2, h - 2], outline=(0, 0, 0), width=bw)
        size = int(h * 0.72)
        f = ImageFont.truetype(font, size)
        while d.textlength(text, font=f) > w * 0.88 and size > 8:
            size -= 1
            f = ImageFont.truetype(font, size)
        bb = d.textbbox((0, 0), text, font=f)
        d.text(((w - (bb[2] - bb[0])) / 2 - bb[0], (h - (bb[3] - bb[1])) / 2 - bb[1]), text, font=f, fill=(0, 0, 0))
        return cv2.cvtColor(np.array(im), cv2.COLOR_RGB2BGR)
    img = np.full((h, w, 3), 255, np.uint8)
    cv2.rectangle(img, (3, 3), (w - 4, h - 4), (0, 0, 0), 5)
    scale = 2.2
    (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_DUPLEX, scale, 6)
    while tw > w - 30 and scale > 0.5:
        scale -= 0.1
        (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_DUPLEX, scale, 6)
    cv2.putText(img, text, ((w - tw) // 2, (h + th) // 2), cv2.FONT_HERSHEY_DUPLEX, scale, (0, 0, 0), 6, cv2.LINE_AA)
    return img


def equipment_tag(code: str, tag: str, w: int = 420, h: int = 520) -> np.ndarray:
    img = gate_pass(code, tag, w, h)
    cv2.rectangle(img, (0, 0), (w - 1, 20), (0, 140, 255), -1)
    return img


def nameplate(manufacturer: str, model: str, serial: str, w: int = 760, h: int = 420) -> np.ndarray:
    img = np.full((h, w, 3), (200, 200, 205), np.uint8)
    cv2.rectangle(img, (6, 6), (w - 7, h - 7), (40, 40, 40), 4)
    _text(img, manufacturer.upper(), (30, 70), 1.4, 3)
    _text(img, f"MODEL: {model}", (30, 170), 1.3, 3)
    _text(img, f"SERIAL: {serial}", (30, 260), 1.3, 3)
    _text(img, "460V 3PH 60HZ   REFRIGERANT R-1233zd", (30, 350), 0.8, 2)
    return img


def _wrap(s: str, n: int) -> list[str]:
    words, lines, cur = s.split(), [], ""
    for w in words:
        if len(cur) + len(w) + 1 > n and cur:
            lines.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    if cur:
        lines.append(cur)
    return lines
