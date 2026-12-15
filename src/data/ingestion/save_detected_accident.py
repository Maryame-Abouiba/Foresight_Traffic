"""
One-shot script to save detected accidents to the PostgreSQL accidents table.
Run from the project root with the virtual environment active.

Usage:
    python src/data/ingestion/save_detected_accident.py
    python src/data/ingestion/save_detected_accident.py --password YOUR_PG_PASSWORD
    python src/data/ingestion/save_detected_accident.py --host localhost --port 5432 --db traffic_ai --user postgres --password <your_password>

If PGPASSWORD is set as an environment variable, it is used automatically.

Results from analyze_video.py run on 2026-10-22:
  casa_port.mp4      → ACCIDENT DETECTE  (conf 1.0, alarm at 2.5s)
  maarif.mp4         → PAS D'ACCIDENT    (skipped)
  place_mohammed_v   → PAS D'ACCIDENT    (skipped — proba below threshold)
"""
import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

# ── CLI args ──────────────────────────────────────────────────────────────────
ap = argparse.ArgumentParser(description="Save detected accident to PostgreSQL")
ap.add_argument("--host",     default=os.environ.get("PGHOST",     "localhost"))
ap.add_argument("--port",     default=os.environ.get("PGPORT",     "5432"))
ap.add_argument("--db",       default=os.environ.get("PGDATABASE", "traffic_ai"))
ap.add_argument("--user",     default=os.environ.get("PGUSER",     "postgres"))
ap.add_argument("--password", default=os.environ.get("PGPASSWORD", ""))
args = ap.parse_args()

# Inject into env so that db_postgres.get_connection() picks them up
os.environ["PGHOST"]     = args.host
os.environ["PGPORT"]     = args.port
os.environ["PGDATABASE"] = args.db
os.environ["PGUSER"]     = args.user
os.environ["PGPASSWORD"] = args.password

from src.services.accident_service import AccidentRecord, connect, ensure_table, save_accident
from src.data.locations import SOURCES_BY_FILENAME

# ── Accidents to persist ──────────────────────────────────────────────────────
ACCIDENTS = [
    {
        "video_file":    "casa_port.mp4",
        "location_name": "Casa Port",
        "confidence":    1.0,
        "first_alarm_s": 2.5,
        "media_url":     str(ROOT / "runs" / "analysis" / "casa_port_image_la_plus_suspecte.jpg"),
    },
]

# ── Connect ───────────────────────────────────────────────────────────────────
print(f"Connecting to PostgreSQL at {args.host}:{args.port}/{args.db} as {args.user}…")
try:
    conn = connect()
except Exception as e:
    print(f"\n  [ERROR] Cannot connect: {e}")
    print("\n  Tip: pass the password with --password YOUR_PG_PASSWORD")
    print("  Example: python src/data/ingestion/save_detected_accident.py --password <your_password>\n")
    sys.exit(1)

try:
    ensure_table(conn)

    for acc in ACCIDENTS:
        src = SOURCES_BY_FILENAME.get(acc["video_file"])
        lat = src["lat"] if src else None
        lng = src["lng"] if src else None

        rec = AccidentRecord(
            location_name  = acc["location_name"],
            confidence     = acc["confidence"],
            source_video   = acc["video_file"],
            video_time_sec = acc["first_alarm_s"],
            media_url      = acc["media_url"],
            lat            = lat,
            lng            = lng,
        )
        accident_id = save_accident(conn, rec, ensure=False)
        print(f"\n  [OK] Accident saved — id={accident_id}")
        print(f"       video      : {acc['video_file']}")
        print(f"       location   : {acc['location_name']}")
        print(f"       coords     : lat={lat}, lng={lng}")
        print(f"       confidence : {acc['confidence']}")
        print(f"       alarm at   : {acc['first_alarm_s']}s into video")
        print(f"       media      : {acc['media_url']}")

    print(f"\nDone — {len(ACCIDENTS)} accident(s) saved to the database.")
finally:
    conn.close()
