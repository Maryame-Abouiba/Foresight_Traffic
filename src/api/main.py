"""
Foresight Traffic — API Entry Point
====================================
Ce module est le point d'entrée de la couche API.
Il expose les fonctions de haut niveau utilisées par le frontend Streamlit.

Pour une API REST (FastAPI), ce fichier contiendrait le router principal.
Pour le projet Streamlit, il centralise les imports publics de la couche API.
"""
from __future__ import annotations

# ── Contrôleurs disponibles ───────────────────────────────────────────────────
from src.api.controllers.auth_controller import (
    auth_page,
    init_session,
    is_admin,
    require_auth,
)
from src.api.controllers.congestion_controller import (
    get_congestion_summary,
    get_zone_congestion_level,
)
from src.api.controllers.accident_controller import (
    get_recent_accidents,
    get_accident_zones,
)
from src.api.controllers.routing_controller import (
    compute_routes,
    get_zone_list,
)

__all__ = [
    # Auth
    "auth_page",
    "init_session",
    "is_admin",
    "require_auth",
    # Congestion
    "get_congestion_summary",
    "get_zone_congestion_level",
    # Accidents
    "get_recent_accidents",
    "get_accident_zones",
    # Routing
    "compute_routes",
    "get_zone_list",
]
