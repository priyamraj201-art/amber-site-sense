"""Offline harness (§18): run one video through the same pipeline + rules on a fresh seeded DB copy.

python scripts/run_on_video.py --video videos/04_gate_vehicles.mp4 --camera CAM-GATE-1
    [--live-db] [--disable CAM-GATE-2] [--delivery DEL-2211] [--after-min 0]

Writes output/<name>_annotated.mp4, output/<name>_events.jsonl, output/<name>_summary.json.
The site clock is driven by video time, so slot/grace/rest timers behave as on a live camera.
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--camera", required=True)
    ap.add_argument("--live-db", action="store_true", help="write into data/app.db instead of a fresh copy")
    ap.add_argument("--disable", default="", help="comma-separated camera ids to treat as offline")
    ap.add_argument("--delivery", default=None, help="for POV clips: delivery to count against (default DEL-2211)")
    ap.add_argument("--after-min", type=float, default=0.0, help="advance the clock N minutes after the clip")
    ap.add_argument("--fps", type=float, default=None, help="processing fps (default settings fps_process)")
    ap.add_argument("--no-video-out", action="store_true")
    a = ap.parse_args()

    name = Path(a.video).stem + (f"_disable-{a.disable.replace(',', '+')}" if a.disable else "")
    out_dir = ROOT / "output"
    out_dir.mkdir(exist_ok=True)
    if not a.live_db:
        db = out_dir / f"{name}.db"
        for p in (db, Path(str(db) + "-wal"), Path(str(db) + "-shm")):
            if p.exists():
                p.unlink()
        mock = out_dir / f"{name}_kaya_mock"
        shutil.rmtree(mock, ignore_errors=True)
        os.environ["AMBER_DB"] = str(db)
        os.environ["AMBER_MOCK_DIR"] = str(mock)
    if a.disable:
        os.environ["AMBER_DISABLE_CAMERAS"] = a.disable

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s", datefmt="%H:%M:%S")
    for noisy in ("httpx", "open_image_models", "fast_alpr", "fast_plate_ocr", "RapidOCR", "rapidocr_onnxruntime"):
        logging.getLogger(noisy).setLevel(logging.WARNING)

    import cv2

    from app import clock, jobs
    from app.alerts import service as alerts
    from app.seed import ensure_seeded, seed
    from app.settings import S, cameras_cfg
    from app.vision.pipeline import CameraPipeline

    if a.live_db:
        ensure_seeded()
    else:
        clock.freeze()
        seed()
    start = clock.now()
    cam = next((c for c in cameras_cfg() if c["id"] == a.camera), None)
    if cam is None:
        sys.exit(f"unknown camera {a.camera}")
    cap = cv2.VideoCapture(a.video)
    if not cap.isOpened():
        sys.exit(f"cannot open {a.video}")
    src_fps = cap.get(cv2.CAP_PROP_FPS) or 15
    w, h = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    cam = {**cam, "_w": w, "_h": h}
    proc_fps = a.fps or float(S("fps_process", 5))
    step = max(1, round(src_fps / proc_fps))
    pipe = CameraPipeline(cam)
    vw = None if a.no_video_out else cv2.VideoWriter(str(out_dir / f"{name}_annotated.mp4"),
                                                      cv2.VideoWriter_fourcc(*"mp4v"), src_fps / step, (w, h))
    ev_f = open(out_dir / f"{name}_events.jsonl", "w", encoding="utf-8")

    def log_events(evs: list[dict]) -> None:
        for e in evs:
            ev_f.write(json.dumps(e, default=str) + "\n")

    i, last_job_t, t = 0, -1e9, 0.0
    t_wall = time.perf_counter()
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        if i % step:
            i += 1
            continue
        t = i / src_fps
        if not a.live_db:
            clock.freeze(start.__class__.fromtimestamp(start.timestamp() + t))
        from app.rules.vehicles import record_uptime

        record_uptime(a.camera)
        vis, evs = pipe.process(frame, t)
        log_events(evs)
        if vw is not None:
            vw.write(vis)
        if t - last_job_t >= 5:
            last_job_t = t
            jobs.run_all()
        i += 1
    log_events(pipe.flush(t))
    wall = time.perf_counter() - t_wall

    if cam["kind"] == "pov":
        from app.services import deliveries

        codes = [{"code": c, "offset_s": o} for c, o in pipe.pov_codes.items()]
        e = deliveries.pod_from_codes(a.delivery or "DEL-2211", codes, clip_path=f"../../videos/{Path(a.video).name}",
                                      source="harness")
        log_events([{"kind": "pod", "envelope": e.model_dump()}])
    if a.after_min and not a.live_db:
        clock.advance(minutes=a.after_min)
    jobs.run_all()

    al = alerts.open_alerts(include_resolved=True)
    for x in al:
        log_events([{"kind": "alert", **alerts.to_dict(x)}])
    ev_f.close()
    if vw is not None:
        vw.release()

    summ = pipe.summary()
    vehicles = [json.loads(l) for l in open(out_dir / f"{name}_events.jsonl", encoding="utf-8")]
    vrs = [e for e in vehicles if e.get("kind") == "vehicle"]
    summary = {
        "video": a.video, "camera": a.camera, "processed_frames": summ["frames"], "processing_fps": round(proc_fps, 1),
        "wall_s": round(wall, 1), "realtime_capacity_fps": summ["fps_capacity"],
        "mean_latency_ms": summ["mean_latency_ms"], "p95_latency_ms": summ["p95_latency_ms"],
        "qr_read_rate": round(summ["qr_frames_with_read"] / max(1, summ["qr_attempts"]), 3),
        "cartons_read": sorted({e["code"] for e in vehicles if e.get("kind") in ("sighting", "pov_code")}),
        "plates": {"vehicles": len(vrs),
                   "matched": sum(1 for e in vrs if e["envelope"]["status"] == "ok"),
                   "needs_human": sum(1 for e in vrs if e["envelope"]["status"] == "needs_human"),
                   "unmatched": sum(1 for e in vrs if e["envelope"]["status"] == "unmatched")},
        "alerts": [{"id": x.id, "type": x.type, "status": x.status, "message": x.message, "routed_to": x.routed_to}
                   for x in al],
        "detector": summ.get("detector"),
    }
    (out_dir / f"{name}_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("\n==== SUMMARY", name, "====")
    print(json.dumps({k: v for k, v in summary.items() if k != "alerts"}, indent=1))
    print("alerts:")
    for x in summary["alerts"]:
        print(f"  [{x['status']:12}] {x['type']:24} -> {','.join(x['routed_to'])}: {x['message'][:120]}")


if __name__ == "__main__":
    main()
