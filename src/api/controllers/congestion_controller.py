"""
Congestion Controller — src/api/controllers/congestion_controller.py
=====================================================================
Contrôleur pour l'indice de congestion.
Fait le pont entre le frontend Streamlit et congestion_service / routing_service.
"""
from __future__ import annotations

from typing import Dict, List

from src.services.congestion_service import congestion_level_label
from src.services.routing_service import load_zone_congestion, congestion_color


def get_congestion_summary() -> List[dict]:
    """
    Retourne la liste complète des zones avec leur indice de congestion courant.

    Returns
    -------
    list[dict] avec clés: zone_id, name, congestion_index, level_label, color
    """
    zone_data = load_zone_congestion()
    result = []
    for zone_id, index in zone_data.items():
        result.append({
            "zone_id": zone_id,
            "congestion_index": index,
            "level_label": congestion_level_label(index),
            "color": congestion_color(index),
        })
    return result


def get_zone_congestion_level(zone_id: str) -> dict:
    """
    Retourne l'indice de congestion pour une zone spécifique.

    Returns
    -------
    dict avec clés: zone_id, congestion_index, level_label, color
    """
    zone_data = load_zone_congestion()
    index = zone_data.get(zone_id, 0.0)
    return {
        "zone_id": zone_id,
        "congestion_index": index,
        "level_label": congestion_level_label(index),
        "color": congestion_color(index),
    }
