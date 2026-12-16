"""A live camera (webcam, phone, network) is shown as it is now, and a camera that stops sending is noticed."""
from __future__ import annotations

import time

import numpy as np

from app.vision import worker


class Cam:
    """Sends numbered pictures at its own pace, then stops."""

    def __init__(self, n: int, gap: float) -> None:
        self.n, self.gap, self.i = n, gap, 0

    def read(self):  # type: ignore[no-untyped-def]
        time.sleep(self.gap)
        if self.i >= self.n:
            return False, None
        self.i += 1
        return True, np.full((2, 2), self.i, np.uint16)


def test_slow_reader_gets_the_newest_picture():
    cam = Cam(60, 0.01)
    r = worker.NewestFrame(cam)  # type: ignore[arg-type]
    seen = []
    for _ in range(4):
        time.sleep(0.1)  # much slower than the camera
        ok, f = r.read()
        assert ok and cam.i - int(f[0, 0]) <= 2
        seen.append(int(f[0, 0]))
    assert seen == sorted(set(seen)) and seen[-1] > 15
    r.close()


def test_no_picture_is_handed_out_twice_and_the_end_is_noticed():
    r = worker.NewestFrame(Cam(3, 0.02))  # type: ignore[arg-type]
    got = []
    while True:
        ok, f = r.read(1)
        if not ok:
            break
        got.append(int(f[0, 0]))
    assert got == sorted(set(got)) and got[-1] == 3
    assert r.read(1) == (False, None)
    r.close()


def test_silent_camera_does_not_hang():
    r = worker.NewestFrame(Cam(1, 0.8))  # type: ignore[arg-type]
    t = time.monotonic()
    assert r.read(0.1) == (False, None) and time.monotonic() - t < 0.5
    r.close()
