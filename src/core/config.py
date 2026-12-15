"""
Central configuration for Foresight Traffic.
All constants, paths, and environment variables in one place.
"""
from __future__ import annotations
from pathlib import Path
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]
STORAGE_DIR = BASE_DIR / "storage"
DB_PATH = STORAGE_DIR / "foresight.db"

# ── Paths ────────────────────────────────────────────────────────────────────
ROOT_DIR = Path(__file__).resolve().parents[2]  # project root
VIDEOS_DIR = ROOT_DIR / "videos"
OUTPUT_DIR = VIDEOS_DIR / "output"
MODELS_DIR = ROOT_DIR / "models"
DATA_DIR = ROOT_DIR / "data"

# ── Database ──────────────────────────────────────────────────────────────────
SQLITE_VIOLATIONS_DB = ROOT_DIR / "violations.db"
SQLITE_FORESIGHT_DB = DATA_DIR / "foresight.db"

# PostgreSQL (from env vars with fallback defaults)
PG_HOST = os.getenv("PGHOST", "localhost")
PG_PORT = int(os.getenv("PGPORT", "5432"))
PG_DB   = os.getenv("PGDATABASE", "traffic_ai")
PG_USER = os.getenv("PGUSER", "postgres")
PG_PASSWORD = os.getenv("PGPASSWORD", "1234")

# ── Congestion ────────────────────────────────────────────────────────────────
DENSITY_WINDOW_SEC    = 15.0
MIN_CAPACITY          = 6.0
REFERENCE_CAPACITY    = 15.0
FREE_FLOW_SPEED_KMH   = 50.0

# ── Accident detection ────────────────────────────────────────────────────────
ACCIDENT_CONF      = 0.98
NEAR_MISS_MARGIN   = 0.10
DENSE_MEDIAN       = 8
VEHICLE_CONF       = 0.30

# ── Video ─────────────────────────────────────────────────────────────────────
VIDEO_EXTENSIONS = {".mp4", ".avi", ".mov", ".mkv", ".webm", ".m4v"}

# ── Map / Geo ─────────────────────────────────────────────────────────────────
CASABLANCA_CENTER = {"lat": 33.5731, "lng": -7.5898}
