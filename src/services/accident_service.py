"""Enregistrement des accidents detectes dans PostgreSQL.

Utilise la meme connexion que le reste du projet (db_utils_postgres.get_connection,
variables PGHOST, PGPORT, PGDATABASE, PGUSER, PGPASSWORD).
La table `accidents` est creee avec CREATE TABLE IF NOT EXISTS : les tables existantes
(violations, frame_stats) ne sont jamais modifiees.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional

ACCIDENTS_DDL = """
CREATE TABLE IF NOT EXISTS accidents (
    id              SERIAL PRIMARY KEY,
    timestamp       TIMESTAMPTZ NOT NULL DEFAULT now(),
    location_name   TEXT,
    camera_id       TEXT,
    lat             DOUBLE PRECISION,
    lng             DOUBLE PRECISION,
    confidence      REAL NOT NULL,
    source_video    TEXT,
    video_time_sec  REAL,
    media_url       TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_accidents_timestamp ON accidents (timestamp);
CREATE INDEX IF NOT EXISTS idx_accidents_location  ON accidents (location_name);
"""


@dataclass
class AccidentRecord:
    location_name: str
    confidence: float
    source_video: Optional[str] = None
    video_time_sec: Optional[float] = None   # moment de la premiere alarme dans la video
    media_url: Optional[str] = None          # chemin de l'image la plus suspecte
    camera_id: Optional[str] = None
    lat: Optional[float] = None
    lng: Optional[float] = None
    timestamp: Optional[str] = None          # ISO 8601 ; None = maintenant (now())


def connect():
    """Ouvre la connexion PostgreSQL du projet."""
    from src.data.db_postgres import get_connection
    return get_connection()


def ensure_table(conn) -> None:
    with conn.cursor() as cur:
        cur.execute(ACCIDENTS_DDL)
    conn.commit()


def save_accident(conn, rec: AccidentRecord, ensure: bool = True) -> int:
    """Enregistre un accident et renvoie son identifiant."""
    if ensure:
        ensure_table(conn)
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO accidents
                (timestamp, location_name, camera_id, lat, lng,
                 confidence, source_video, video_time_sec, media_url)
            VALUES (COALESCE(%s::timestamptz, now()), %s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING id
            """,
            (rec.timestamp, rec.location_name, rec.camera_id, rec.lat, rec.lng,
             rec.confidence, rec.source_video, rec.video_time_sec, rec.media_url),
        )
        new_id = cur.fetchone()[0]
    conn.commit()
    return new_id


def load_accidents(conn, location_name: Optional[str] = None, since: Optional[str] = None,
                   limit: int = 100) -> List[dict]:
    """Accidents les plus recents. `since` : date ISO (ex. '2026-10-20T00:00:00')."""
    import psycopg2.extras

    sql, params = "SELECT * FROM accidents WHERE 1=1", []
    if location_name:
        sql += " AND location_name = %s"
        params.append(location_name)
    if since:
        sql += " AND timestamp >= %s::timestamptz"
        params.append(since)
    sql += " ORDER BY timestamp DESC, id DESC LIMIT %s"
    params.append(int(limit))
    with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute(sql, params)
        return [dict(r) for r in cur.fetchall()]


def count_recent(conn, location_name: Optional[str] = None, minutes: int = 30) -> int:
    """Nombre d'accidents enregistres depuis `minutes` minutes (utile pour le routage)."""
    sql = "SELECT COUNT(*) FROM accidents WHERE timestamp >= now() - (%s * interval '1 minute')"
    params: list = [int(minutes)]
    if location_name:
        sql += " AND location_name = %s"
        params.append(location_name)
    with conn.cursor() as cur:
        cur.execute(sql, params)
        return int(cur.fetchone()[0])
