"""
Foresight Traffic — Frontend Entry Point
=========================================
Run with:
    streamlit run frontend/app.py

(depuis la racine du projet)
"""
from __future__ import annotations

import sys
from pathlib import Path

# ── S'assure que la racine du projet est dans sys.path ───────────────────────
# Nécessaire car Streamlit exécute ce fichier depuis frontend/
_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import streamlit as st

from src.api.controllers.auth_controller import auth_page, init_session, is_admin
from frontend.ui_styles import inject_global_styles

st.set_page_config(
    page_title="Foresight Traffic",
    page_icon="🚦",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_global_styles()
init_session()

if not st.session_state.get("authenticated"):
    auth_page()
    st.stop()

user = st.session_state.user

pages = {
    "Driver": [
        st.Page("frontend/views/optimization.py", title="Route Optimization & Congestion", icon=":material/alt_route:", default=True),
    ],
}

if is_admin(user):
    pages["Administration"] = [
        st.Page("frontend/views/admin.py", title="System Administration", icon=":material/admin_panel_settings:"),
    ]

with st.sidebar:
    st.markdown("### Foresight Traffic 🚦")
    st.caption("Driver Assistant & Traffic Optimization")
    st.markdown("---")
    st.caption(f"**{user['username']}** · {user['role']}")
    if st.button("Sign out", use_container_width=True, type="secondary"):
        st.session_state.authenticated = False
        st.session_state.user = None
        st.rerun()

pg = st.navigation(pages)
pg.run()
