"""Replay each traffic video through the application's own CongestionTracker.

Changes vs. original:
- Uses model.track(persist=True) instead of model.predict() so that each
  vehicle gets a stable ID across frames.
- Computes per-vehicle pixel displacement between consecutive sampled frames
  and converts it to a km/h-equivalent speed using a calibrated constant
  (FREE_FLOW_PIXELS_PER_SEC).  This speed is passed to CongestionTracker so
  the speed-aware congestion penalty is actually applied:
      fast vehicles  →  high pixel/s  →  penalty ≈ 1.0  →  lower congestion
      slow/stopped   →  low  pixel/s  →  penalty up to 2.0 →  higher congestion
- Works with CongestionTracker.REFERENCE_CAPACITY so that indices are
  cross-comparable across videos instead of each video self-normalising to
  its own peak count.
"""
import json
import math
import os
import sys
from pathlib import Path

import cv2
import pandas as pd
from ultralytics import YOLO

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)                     # locations.py uses the relative path "videos"

from src.services.congestion_service import CongestionTracker, FREE_FLOW_SPEED_KMH
from src.data.locations import scan_video_files, get_source_by_video
from src.core.config import DATA_DIR

OUT_DIR = DATA_DIR / "congestion"
WEIGHTS = ROOT / "yolov8n.pt"
VEHICLE_CLASSES = [2, 3, 5, 7]     # COCO: car, motorcycle, bus, truck
CONF = 0.35

# ── Speed calibration ──────────────────────────────────────────────────────────
# How many pixels per second a vehicle travels in frame when moving at
# FREE_FLOW_SPEED_KMH.  Tune this per camera if needed; 150 px/s is a
# reasonable default for a typical urban intersection camera mounted at a
# moderate angle (not directly overhead).
# Lower value  →  more pixels needed to be considered "fast" (stricter).
# Higher value →  fewer pixels sufficient to be considered "fast" (looser).
FREE_FLOW_PIXELS_PER_SEC = 150.0


def _pixels_per_sec_to_kmh(pixels_per_sec: float) -> float:
    """Convert pixel displacement rate to a km/h equivalent for _speed_penalty."""
    return (pixels_per_sec / FREE_FLOW_PIXELS_PER_SEC) * FREE_FLOW_SPEED_KMH


def run_video(video_path: Path, model: YOLO) -> pd.DataFrame:
    cap = cv2.VideoCapture(str(video_path))
    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    # Sample one frame per second of video (consistent with original)
    step = max(1, int(round(fps)))

    tracker = CongestionTracker()
    # Track each vehicle's last observed centre position (in pixels)
    # key: track_id  value: (cx, cy)
    prev_positions: dict[int, tuple[float, float]] = {}

    rows: list[dict] = []
    i = 0

    while cap.grab():
        if i % step == 0:
            ok, frame = cap.retrieve()
            if ok:
                t = i / fps

                # ── YOLO tracking (persist=True keeps IDs between calls) ──
                results = model.track(
                    frame,
                    conf=CONF,
                    classes=VEHICLE_CLASSES,
                    verbose=False,
                    persist=True,
                )
                r = results[0]
                count = len(r.boxes)

                # ── Per-vehicle speed from displacement ──────────────────
                avg_speed_kmh: float | None = None
                curr_positions: dict[int, tuple[float, float]] = {}

                if r.boxes.id is not None:
                    speeds_px_per_s: list[float] = []
                    for box, tid in zip(r.boxes.xywh.cpu(), r.boxes.id.int().cpu()):
                        tid_int = int(tid)
                        cx, cy = float(box[0]), float(box[1])
                        curr_positions[tid_int] = (cx, cy)
                        if tid_int in prev_positions:
                            px, py = prev_positions[tid_int]
                            displacement = math.hypot(cx - px, cy - py)
                            # displacement is in pixels; step frames elapsed ≈ 1 second
                            speeds_px_per_s.append(displacement)

                    if speeds_px_per_s:
                        mean_px_s = sum(speeds_px_per_s) / len(speeds_px_per_s)
                        avg_speed_kmh = _pixels_per_sec_to_kmh(mean_px_s)

                prev_positions = curr_positions

                avg, vpm, idx = tracker.update(t, count, avg_speed_kmh=avg_speed_kmh)
                rows.append({
                    "t_sec": round(t, 2),
                    "count": count,
                    "avg_density": avg,
                    "vehicles_per_min": vpm,
                    "congestion_index": idx,
                    "avg_speed_px_s": round(
                        sum(speeds_px_per_s) / len(speeds_px_per_s), 1
                    ) if "speeds_px_per_s" in dir() and speeds_px_per_s else None,
                    "avg_speed_kmh_equiv": round(avg_speed_kmh, 1) if avg_speed_kmh is not None else None,
                })
        i += 1

    cap.release()
    return pd.DataFrame(rows)


if __name__ == "__main__":
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    model = YOLO(str(WEIGHTS))
    reference: dict = {}

    for path in scan_video_files():
        src = get_source_by_video(path.name)
        if src is None:
            print(f"WARNING: no source zone found for {path.name}, skipped")
            continue
        zone = src["id"]
        df = run_video(path, model)
        if df.empty:
            print(f"{zone} | no frame read, skipped")
            continue

        df.to_csv(OUT_DIR / f"density_{zone}.csv", index=False)

        # Speed stats (may be NaN if tracking IDs were never carried over)
        mean_speed = df["avg_speed_kmh_equiv"].mean(skipna=True)
        mean_speed_str = f"{mean_speed:.1f} km/h eq." if not pd.isna(mean_speed) else "n/a"

        reference[zone] = {
            "name": src["name"],
            "video": path.name,
            "last_index": float(df["congestion_index"].iloc[-1]),
            "mean_index": round(float(df["congestion_index"].mean()), 1),
            "max_index": float(df["congestion_index"].max()),
            "peak_count": int(df["count"].max()),
            "duration_s": int(df["t_sec"].max()),
            "mean_speed_kmh_eq": round(mean_speed, 1) if not pd.isna(mean_speed) else None,
        }
        r = reference[zone]
        print(
            f"{zone} ({r['name']}) | "
            f"last: {r['last_index']} | mean: {r['mean_index']} | "
            f"max: {r['max_index']} | peak count: {r['peak_count']} | "
            f"mean speed: {mean_speed_str} | "
            f"{len(df)} s analyzed"
        )

    (OUT_DIR / "reference.json").write_text(
        json.dumps(reference, indent=2), encoding="utf-8"
    )
    print("\n✅ reference.json updated.")
