"""
Routing Controller — src/api/controllers/routing_controller.py
==============================================================
Contrôleur pour la planification d'itinéraires.
Fait le pont entre le frontend Streamlit et routing_service.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from src.services.routing_service import (
    plan_routes,
    load_zone_congestion,
    congestion_table,
    search_casablanca_place,
)
from src.data.locations import get_active_zones
from src.api.schemas import RouteRequest


def compute_routes(request: RouteRequest) -> Dict[str, Any]:
    """
    Planifie les itinéraires selon les paramètres du request Pydantic.

    Parameters
    ----------
    request : RouteRequest
        Schéma Pydantic validé contenant origin, destination, contraintes.

    Returns
    -------
    dict avec clés: routes, congestion_data, error (optionnel)
    """
    try:
        congestion_data = load_zone_congestion()
        routes = plan_routes(
            origin=request.origin,
            destination=request.destination,
            congestion_data=congestion_data,
            max_congestion_pct=request.max_congestion_pct,
            avoid_accidents=request.avoid_accidents,
            sensitivity=request.sensitivity,
        )
        return {"routes": routes, "congestion_data": congestion_data, "error": None}
    except Exception as exc:
        return {"routes": [], "congestion_data": {}, "error": str(exc)}


def get_zone_list() -> List[str]:
    """Retourne la liste des noms de zones actives pour l'UI."""
    zones = get_active_zones()
    return [z["name"] for z in zones]


def search_place(query: str) -> Optional[Dict[str, Any]]:
    """Recherche un lieu à Casablanca via l'API de geocoding."""
    try:
        return search_casablanca_place(query)
    except Exception:
        return None
