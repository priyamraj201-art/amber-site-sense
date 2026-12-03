"""Overlay drawing for the live MJPEG previews (never stored)."""
from __future__ import annotations

from typing import Sequence

import cv2
import numpy as np

GREEN, RED, GREY, AMBER, BLUE = (60, 200, 60), (40, 40, 230), (160, 160, 160), (0, 180, 255), (230, 140, 40)


def box(img: np.ndarray, bb: Sequence[float], color: tuple[int, int, int], label: str = "") -> None:
    x1, y1, x2, y2 = (int(v) for v in bb)
    cv2.rectangle(img, (x1, y1), (x2, y2), color, 3)
    if label:
        (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)
        cv2.rectangle(img, (x1, max(0, y1 - th - 10)), (x1 + tw + 8, y1), color, -1)
        cv2.putText(img, label, (x1 + 4, y1 - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 2, cv2.LINE_AA)


def line(img: np.ndarray, ln: Sequence[float]) -> None:
    if not ln:
        return
    h, w = img.shape[:2]
    cv2.line(img, (int(ln[0] * w), int(ln[1] * h)), (int(ln[2] * w), int(ln[3] * h)), BLUE, 2)


def header(img: np.ndarray, text: str) -> None:
    cv2.rectangle(img, (0, 0), (img.shape[1], 30), (20, 20, 20), -1)
    cv2.putText(img, text, (8, 21), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (240, 240, 240), 1, cv2.LINE_AA)


def no_signal(w: int = 640, h: int = 360, name: str = "") -> np.ndarray:
    img = np.full((h, w, 3), 25, np.uint8)
    cv2.putText(img, "NO SIGNAL", (w // 2 - 110, h // 2), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (80, 80, 230), 3)
    cv2.putText(img, name, (20, h - 20), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (200, 200, 200), 1)
    return img
