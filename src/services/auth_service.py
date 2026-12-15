"""
Shared database helpers for Traffic AI Morocco.
Handles schema migration, auth users, and violation loading with geo data.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import bcrypt
import pandas as pd

from src.core.config import SQLITE_VIOLATIONS_DB
from src.core.security import hash_password, verify_password
from src.data.locations import (
    VIDEO_SOURCES,
    exact_coordinates,
    get_default_video_source,
    get_source_by_video,
)

DB_PATH = str(SQLITE_VIOLATIONS_DB)

DEFAULT_USERS = [
    ("admin", "admin123", "admin"),
    ("user", "user123", "user"),
]


@dataclass
class ViolationEvent:
    timestamp: str
    track_id: int
    violation_type: str
    class_name: str
    confidence: float
    speed_kmh: Optional[float] = None
    plate_text: Optional[str] = None
    bbox: list = field(default_factory=list)
    frame_number: int = 0
    lat: Optional[float] = None
    lng: Optional[float] = None
    location_name: Optional[str] = None
    camera_id: Optional[str] = None
    source_video: Optional[str] = None
    distraction_label: Optional[str] = None
    media_url: Optional[str] = None
    media_type: str = "image"

    def to_dict(self) -> dict:
        return {
            "timestamp": self.timestamp,
            "track_id": self.track_id,
            "violation_type": self.violation_type,
            "class_name": self.class_name,
            "confidence": self.confidence,
            "speed_kmh": self.speed_kmh,
            "plate_text": self.plate_text,
            "bbox": self.bbox,
            "frame_number": self.frame_number,
            "lat": self.lat,
            "lng": self.lng,
            "location_name": self.location_name,
            "camera_id": self.camera_id,
            "source_video": self.source_video,
            "distraction_label": self.distraction_label,
            "media_url": self.media_url,
            "media_type": self.media_type,
        }


def authenticate(username: str, password: str) -> dict | None:
    """Authenticate a user. Returns user dict or None."""
    conn = get_connection()
    row = conn.execute(
        "SELECT username, password_hash, role FROM users WHERE username = ?",
        (username.strip().lower(),),
    ).fetchone()
    conn.close()

    if not row:
        return None
    if not verify_password(password, row[1]):
        return None
    return {"username": row[0], "role": row[2]}


def register_user(username: str, password: str) -> tuple[bool, str]:
    """Create a new user account (role: user). Returns (success, message)."""
    username = username.strip().lower()

    if len(username) < 3:
        return False, "Username must be at least 3 characters."
    if len(password) < 6:
        return False, "Password must be at least 6 characters."
    if not username.replace("_", "").isalnum():
        return False, "Username may only contain letters, numbers, and underscores."

    conn = get_connection()
    exists = conn.execute(
        "SELECT 1 FROM users WHERE username = ?", (username,)
    ).fetchone()
    if exists:
        conn.close()
        return False, "This username is already taken."

    conn.execute(
        "INSERT INTO users (username, password_hash, role) VALUES (?,?,?)",
        (username, hash_password(password), "user"),
    )
    conn.commit()
    conn.close()
    return True, "Account created successfully. You can sign in now."
