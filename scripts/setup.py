"""One-shot setup: fix OpenCV packages, download model files (with fallbacks), seed the DB, make labels + videos.

Run:  python scripts/setup.py [--skip-videos]
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

WECHAT = "https://raw.githubusercontent.com/WeChatCV/opencv_3rdparty/wechat_qrcode/"
WECHAT_FILES = ["detect.prototxt", "detect.caffemodel", "sr.prototxt", "sr.caffemodel"]


def pip(*args: str) -> None:
    subprocess.run([sys.executable, "-m", "pip", *args], check=False)


def fix_opencv() -> None:
    """Never keep opencv-python next to opencv-contrib-python-headless (rapidocr pulls it in)."""
    out = subprocess.run([sys.executable, "-m", "pip", "list"], capture_output=True, text=True).stdout
    bad = [p for p in ("opencv-python ", "opencv-python-headless ", "opencv-contrib-python ") if p in out]
    if bad:
        print("[setup] removing", [b.strip() for b in bad])
        pip("uninstall", "-y", *[b.strip() for b in bad])
        pip("install", "--force-reinstall", "--no-deps", "opencv-contrib-python-headless==4.10.0.84")


def wechat_models() -> list[str]:
    d = ROOT / "models" / "wechat"
    d.mkdir(parents=True, exist_ok=True)
    notes = []
    for f in WECHAT_FILES:
        p = d / f
        if p.exists() and p.stat().st_size > 0:
            continue
        try:
            print(f"[setup] downloading {f}")
            urllib.request.urlretrieve(WECHAT + f, p)
        except Exception as e:  # noqa: BLE001
            notes.append(f"WeChat model {f} download failed ({e}); QR uses the no-arg WeChat decoder.")
    return notes


def alpr_models() -> list[str]:
    try:
        from app.vision import anpr

        ok = anpr.warmup()
        return [] if ok else ["fast-alpr could not load; ANPR falls back to RapidOCR, then gate-pass QR only."]
    except Exception as e:  # noqa: BLE001
        return [f"ANPR warm-up failed ({e})."]


def torch_check() -> list[str]:
    r = subprocess.run([sys.executable, "-c", "import torch"], capture_output=True, text=True)
    if r.returncode != 0:
        return ["PyTorch cannot load on this machine -> detector 'yoloworld' unavailable; using 'classic' ONNX-free detector."]
    return []


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-videos", action="store_true")
    a = ap.parse_args()
    fix_opencv()
    notes = wechat_models() + alpr_models() + torch_check()
    from app.seed import seed

    print("[setup] seed:", seed())
    subprocess.run([sys.executable, str(ROOT / "scripts" / "make_labels.py")], check=False)
    if not a.skip_videos:
        subprocess.run([sys.executable, str(ROOT / "scripts" / "make_synthetic_video.py")], check=False)
    print("\n[setup] done.")
    for n in notes:
        print("  NOTE:", n)


if __name__ == "__main__":
    main()
