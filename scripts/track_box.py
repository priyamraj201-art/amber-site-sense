"""Track one box through a clip and print keyframes for a `*.script.json` track.

The scripted demo mode draws bounding boxes from hand-made keyframes. This tool makes those keyframes
for a moving object: give it one frame where the box is clearly visible and its pixel box, and it runs
OpenCV's CSRT tracker forwards and backwards from there.

    python -m scripts.track_box videos/raw/forklift_warehouse.mp4 --frame 36 --box 505 472 770 655 \
        --start 12 --end 222 --every 3

Prints JSON `[[t, x1, y1, x2, y2], ...]` (seconds, normalised 0..1) to paste into a track's "keys".
`--preview out.mp4` also writes the clip with the tracked box drawn, to check it by eye.
"""
from __future__ import annotations

import argparse
import json
import sys

import cv2
import numpy as np


def _read_all(path: str) -> tuple[list[np.ndarray], float]:
    cap = cv2.VideoCapture(path)
    if not cap.isOpened():
        sys.exit(f"cannot open {path}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    frames = []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        frames.append(f)
    return frames, fps


def _run(frames: list[np.ndarray], start: int, stop: int, box: tuple[int, int, int, int], scale: float) -> dict[int, tuple]:
    """Track from frame `start` towards `stop` (either direction). Returns {frame: (x1,y1,x2,y2)} in full-res px."""
    step = 1 if stop >= start else -1
    small = lambda f: cv2.resize(f, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)  # noqa: E731
    x1, y1, x2, y2 = box
    tr = cv2.TrackerCSRT_create()
    tr.init(small(frames[start]), tuple(int(v * scale) for v in (x1, y1, x2 - x1, y2 - y1)))
    out = {start: box}
    for i in range(start + step, stop + step, step):
        ok, (x, y, w, h) = tr.update(small(frames[i]))
        if not ok:
            print(f"tracker lost the box at frame {i}", file=sys.stderr)
            break
        out[i] = (x / scale, y / scale, (x + w) / scale, (y + h) / scale)
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video")
    ap.add_argument("--frame", type=int, required=True, help="frame index where --box is correct")
    ap.add_argument("--box", type=int, nargs=4, required=True, metavar=("X1", "Y1", "X2", "Y2"))
    ap.add_argument("--start", type=int, default=0, help="first frame to track back to")
    ap.add_argument("--end", type=int, default=-1, help="last frame to track to (-1 = clip end)")
    ap.add_argument("--every", type=int, default=3, help="emit a keyframe every N frames")
    ap.add_argument("--scale", type=float, default=0.5, help="downscale for tracking speed")
    ap.add_argument("--preview", help="write an mp4 with the tracked box drawn")
    a = ap.parse_args()

    frames, fps = _read_all(a.video)
    end = len(frames) - 1 if a.end < 0 else min(a.end, len(frames) - 1)
    boxes = {**_run(frames, a.frame, a.start, tuple(a.box), a.scale), **_run(frames, a.frame, end, tuple(a.box), a.scale)}
    h, w = frames[0].shape[:2]
    idx = sorted(boxes)
    keys = [i for i in idx if (i - idx[0]) % a.every == 0]
    if keys[-1] != idx[-1]:
        keys.append(idx[-1])
    out = [[round(i / fps, 3), *(round(v, 4) for v in (boxes[i][0] / w, boxes[i][1] / h, boxes[i][2] / w, boxes[i][3] / h))]
           for i in keys]
    print(json.dumps(out))
    if a.preview:
        vw = cv2.VideoWriter(a.preview, cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))
        for i, f in enumerate(frames):
            f = f.copy()
            if i in boxes:
                b = [int(v) for v in boxes[i]]
                cv2.rectangle(f, (b[0], b[1]), (b[2], b[3]), (0, 200, 255), 3)
            vw.write(f)
        vw.release()


if __name__ == "__main__":
    main()
