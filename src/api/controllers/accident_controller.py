"""
Accident Controller — src/api/controllers/accident_controller.py
================================================================
Contrôleur pour les accidents détectés.
Fait le pont entre le frontend Streamlit et accident_service.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import List, Optional, Tuple

from src.services.accident_service import connect, load_accidents
from src.core.exceptions import AccidentDetectionError


def get_recent_accidents(
    hours: int = 24,
    limit: int = 200,
) -> Tuple[List[dict], Optional[str]]:
    """
    Retourne les accidents récents des dernières `hours` heures.

    Returns
    -------
    (list_of_accidents, error_message_or_None)
    """
    since = (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat()
    try:
        conn = connect()
        try:
            accidents = load_accidents(conn, since=since, limit=limit)
            return accidents, None
        finally:
            conn.close()
    except Exception as exc:
        return [], str(exc)


def get_accident_zones(hours: int = 24) -> List[str]:
    """
    Retourne la liste des zone_ids ayant eu un accident récent.
    Utilisé par le routing pour éviter ces zones.
    """
    from src.services.routing_service import get_accident_zone_ids
    try:
        return get_accident_zone_ids(hours=hours)
    except Exception:
        return []
