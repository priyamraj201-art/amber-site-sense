"""Saves crops only — never full frames (Track 02 privacy rule)."""
from __future__ import annotations

import uuid
from typing import Sequence

import cv2
import numpy as np

from app.settings import SNAPSHOTS


def pad_box(bbox: Sequence[float], shape: tuple[int, ...], pad: float = 0.15) -> tuple[int, int, int, int]:
    h, w = shape[:2]
    x1, y1, x2, y2 = bbox
    pw, ph = (x2 - x1) * pad, (y2 - y1) * pad
    return (max(0, int(x1 - pw)), max(0, int(y1 - ph)), min(w, int(x2 + pw)), min(h, int(y2 + ph)))


def crop(frame: np.ndarray, bbox: Sequence[float], pad: float = 0.15) -> np.ndarray:
    x1, y1, x2, y2 = pad_box(bbox, frame.shape, pad)
    return frame[y1:y2, x1:x2].copy()


def save_crop(frame: np.ndarray, bbox: Sequence[float], prefix: str, pad: float = 0.15) -> str | None:
    """Crop `bbox` (+pad) out of `frame` and save it. Refuses anything that is (nearly) the full frame."""
    c = crop(frame, bbox, pad)
    if c.size == 0:
        return None
    fh, fw = frame.shape[:2]
    if c.shape[0] * c.shape[1] > 0.6 * fh * fw:
        # A crop this large is effectively a full frame: shrink to the bbox itself.
        x1, y1, x2, y2 = (int(v) for v in bbox)
        c = frame[max(0, y1):y2, max(0, x1):x2].copy()
        if c.size == 0 or c.shape[0] * c.shape[1] > 0.6 * fh * fw:
            return None
    name = f"{prefix}_{uuid.uuid4().hex[:8]}.jpg"
    cv2.imwrite(str(SNAPSHOTS / name), c, [cv2.IMWRITE_JPEG_QUALITY, 85])
    return name


def save_image(img: np.ndarray, prefix: str) -> str:
    """Save an already-cropped image (e.g. a phone damage photo of a box)."""
    name = f"{prefix}_{uuid.uuid4().hex[:8]}.jpg"
    cv2.imwrite(str(SNAPSHOTS / name), img, [cv2.IMWRITE_JPEG_QUALITY, 85])
    return name


def url(name: str | None) -> str | None:
    return f"/snapshots/{name}" if name else None
