"""
Route Optimization & Congestion Index â€” Driver Assistant View.
Focused exclusively on traffic congestion calculation and alternative route suggestion.
Accidents detected by the classifier (table `accidents`) are shown on the map.
"""

from datetime import datetime, timedelta, timezone

import folium
import pandas as pd
import streamlit as st
from streamlit_folium import st_folium

from src.api.controllers.auth_controller import require_auth
from src.services.congestion_service import congestion_level_label
from src.data.locations import (
    CASABLANCA_CENTER,
    CASABLANCA_ZONES,
    exact_coordinates,
    get_active_zones,
    get_active_zones_by_id,
    get_source_by_video,
)
from src.services.accident_service import connect, load_accidents
from src.services.routing_service import (
    congestion_color,
    congestion_table,
    get_accident_zone_ids,
    load_zone_congestion,
    plan_routes,
    search_casablanca_place,
)
from frontend.ui_styles import page_header

user = require_auth()

active_zones = get_active_zones()
zones_by_id = get_active_zones_by_id()
congestion_data = load_zone_congestion()


# â”€â”€ Accidents (table PostgreSQL `accidents`) â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
@st.cache_data(ttl=30)
def fetch_recent_accidents(hours: int):
    """Return (list_of_accidents, error_message_or_None) for the past `hours`."""
    since = (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat()
    try:
        conn = connect()
        try:
            return load_accidents(conn, since=since, limit=200), None
        finally:
            conn.close()
    except Exception as exc:
        return [], str(exc)


def accident_position(row: dict):
    """GPS coordinates for an accident: from DB fields, then camera, then zone name."""
    if row.get("lat") is not None and row.get("lng") is not None:
        return float(row["lat"]), float(row["lng"])
    src = get_source_by_video(row["source_video"]) if row.get("source_video") else None
    if src is None:
        name = (row.get("location_name") or "").strip().lower()
        src = next((z for z in active_zones if z["name"].lower() == name), None)
    return exact_coordinates(src) if src else None


def group_accidents(rows: list[dict]) -> list[dict]:
    """One marker per GPS position â€” most recent accident + total count."""
    groups: dict[tuple, dict] = {}
    for row in rows:
        pos = accident_position(row)
        if pos is None:
            continue
        if pos not in groups:
            groups[pos] = {"pos": pos, "latest": row, "count": 0, "max_conf": 0.0}
        groups[pos]["count"] += 1
        groups[pos]["max_conf"] = max(groups[pos]["max_conf"], float(row["confidence"]))
    return list(groups.values())


# â”€â”€ Page Header â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
page_header(
    "Route Optimization & Congestion",
    "Driver Assistant: Analyze real-time congestion indices and find the best alternative driving route in Casablanca.",
    badges=[
        (f"{len(active_zones)} monitored locations", "tam-badge-live"),
        ("Casablanca Drive", "tam-badge-zone"),
    ],
)

# â”€â”€ KPI Cards â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
kpi1, kpi2, kpi3, kpi4 = st.columns(4)

total_zones = len(active_zones)
avg_cong = (
    sum(congestion_data.values()) / len(congestion_data)
    if congestion_data
    else 0.0
)

busiest_zone_name = "None"
max_cong_val = 0.0
for z in active_zones:
    c_val = congestion_data.get(z["id"], 0.0)
    if c_val > max_cong_val:
        max_cong_val = c_val
        busiest_zone_name = z["name"]

kpi1.metric("Monitored Zones", total_zones)
kpi2.metric(
    "City Average Index",
    f"{avg_cong:.1f} / 100",
    delta="Low" if avg_cong < 30 else ("Moderate" if avg_cong < 60 else "Heavy"),
    delta_color="normal" if avg_cong < 50 else "inverse",
)
kpi3.metric(
    "Highest Congestion Point",
    busiest_zone_name,
    f"{max_cong_val:.0f}/100" if max_cong_val > 0 else "0/100",
)

traffic_status_text = (
    "Traffic generally smooth."
    if avg_cong < 30
    else ("Localized delays." if avg_cong < 60 else "Significant congestion.")
)
kpi4.metric("Network Condition", traffic_status_text)

st.divider()

# â”€â”€ Layout: Route Search Form & Congestion Index â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
col_form, col_info = st.columns([1.25, 1])

with col_form:
    st.subheader("ðŸ—ºï¸ Plan Your Route")
    st.caption("Enter departure and destination points in Casablanca:")

    c_orig, c_dest = st.columns(2)
    with c_orig:
        origin_query = st.text_input(
            "ðŸ“ From",
            value="Place Mohammed V",
            placeholder="e.g. Maarif, Casa Port, Anfa...",
            help="Departure location or landmark in Casablanca",
        )
    with c_dest:
        dest_query = st.text_input(
            "ðŸ To",
            value="Twin Center",
            placeholder="e.g. Maarif, Sidi Maarouf, Ain Diab...",
            help="Destination location or landmark in Casablanca",
        )

    # â”€â”€ Avoid Accident Button â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    st.markdown("---")
    st.markdown("#### ðŸš§ Accident Zones")

    # Initialize session state for avoid_accidents toggle
    if "avoid_accidents_toggle" not in st.session_state:
        st.session_state["avoid_accidents_toggle"] = False

    _btn_label = (
        "âœ… Avoiding Accident Zones (click to allow)"
        if st.session_state["avoid_accidents_toggle"]
        else "ðŸš¨ Pass Through Accident Zones (click to avoid)"
    )
    _btn_type = "primary" if st.session_state["avoid_accidents_toggle"] else "secondary"
    if st.button(_btn_label, key="toggle_avoid_accidents", use_container_width=True, type=_btn_type):
        st.session_state["avoid_accidents_toggle"] = not st.session_state["avoid_accidents_toggle"]
        st.rerun()

    avoid_accidents = st.session_state["avoid_accidents_toggle"]
    accident_hours = 24  # fixed 24h look-back window

    if avoid_accidents:
        st.caption("ðŸ›¡ï¸ Route will avoid zones with accidents detected in the last 24 hours.")
    else:
        st.caption("â„¹ï¸ Route may pass through zones where accidents were detected.")

    # â”€â”€ Congestion Tolerance Slider â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    st.markdown("#### ðŸ“Š Congestion Tolerance")
    max_congestion_pct = st.slider(
        "Maximum congestion I'll tolerate (%)",
        min_value=0,
        max_value=100,
        value=60,
        step=5,
        help=(
            "Hard limit on congestion tolerance. "
            "**Any zone whose congestion index exceeds this value will be strictly blocked from your route.** "
            "Zones at or below this value are allowed. "
            "Example: set to 60 â†’ zones with index 61+ are bypassed; zones at 60 or below are permitted. "
            "Set to 100 to allow all zones regardless of congestion."
        ),
    )
    # Color hint pill below the slider
    if max_congestion_pct <= 30:
        _tol_color, _tol_msg = "ðŸŸ¢", "Only low-congestion roads allowed (index â‰¤ 30)"
    elif max_congestion_pct <= 60:
        _tol_color, _tol_msg = "ðŸŸ¡", f"Moderate congestion acceptable (index â‰¤ {max_congestion_pct})"
    elif max_congestion_pct <= 80:
        _tol_color, _tol_msg = "ðŸŸ ", f"High congestion tolerated (index â‰¤ {max_congestion_pct})"
    else:
        _tol_color, _tol_msg = "ðŸ”´", "All congestion levels allowed (no hard block)"
    st.caption(f"{_tol_color} {_tol_msg}")

    sensitivity = st.slider(
        "ðŸŽšï¸ Route Avoidance Sensitivity",
        min_value=0,
        max_value=100,
        value=60,
        help=(
            "Soft scoring weight only â€” does **not** create hard route blocks. "
            "Higher values penalise congested zones more heavily in route comparison, "
            "nudging the algorithm to prefer routes further from any congestion, "
            "even when below your maximum tolerance threshold."
        ),
    )

    # Preset shortcuts
    st.caption("Quick Route Presets:")
    q_b1, q_b2, q_b3 = st.columns(3)
    if q_b1.button("Casa Port âž” Twin Center", use_container_width=True):
        st.session_state["orig_preset"] = "Casa Port"
        st.session_state["dest_preset"] = "Twin Center"
    if q_b2.button("Mohammed V âž” Maarif", use_container_width=True):
        st.session_state["orig_preset"] = "Place Mohammed V"
        st.session_state["dest_preset"] = "Maarif"
    if q_b3.button("Zerktouni âž” Ain Diab", use_container_width=True):
        st.session_state["orig_preset"] = "Boulevard Zerktouni"
        st.session_state["dest_preset"] = "Corniche Ain Diab"

    if "orig_preset" in st.session_state:
        origin_query = st.session_state.pop("orig_preset")
    if "dest_preset" in st.session_state:
        dest_query = st.session_state.pop("dest_preset")

    find_route = st.button("ðŸ” Find Optimal Route", type="primary", use_container_width=True)

with col_info:
    st.subheader("ðŸ“Š Live Congestion Indices")
    st.caption("Vehicle density measurements per zone â€” speed-adjusted:")
    cong_df = congestion_table()
    if len(cong_df):
        # Style the congestion column with a color gradient
        def _cong_style(val):
            try:
                v = float(val)
            except (TypeError, ValueError):
                return ""
            if v <= 0:
                return "background-color:#1e293b; color:#94a3b8"
            if v < 30:
                return "background-color:#14532d; color:#bbf7d0"
            if v < 60:
                return "background-color:#78350f; color:#fde68a"
            if v < 80:
                return "background-color:#7f1d1d; color:#fca5a5"
            return "background-color:#450a0a; color:#f87171; font-weight:bold"

        styled = cong_df.style.map(_cong_style, subset=["Congestion"])
        st.dataframe(styled, use_container_width=True, hide_index=True)
    else:
        st.info("No active camera feeds detected. Route calculations will use default Casablanca zone locations.")

    # Show active accident zones in sidebar
    st.markdown("---")
    st.markdown("#### ðŸš¨ Recent Accident Zones")
    acc_zone_ids = get_accident_zone_ids(hours=accident_hours if avoid_accidents else 24)
    if acc_zone_ids:
        all_zones_lookup = {z["id"]: z for z in CASABLANCA_ZONES}
        all_zones_lookup.update({z["id"]: z for z in active_zones})
        acc_zone_names = [all_zones_lookup[zid]["name"] for zid in acc_zone_ids if zid in all_zones_lookup]
        for name in acc_zone_names:
            st.error(f"ðŸš¨ **{name}** â€” accident detected")
    else:
        st.success("âœ… No accident zones detected in the selected time window.")

# â”€â”€ Route Calculation Logic â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
route_result = None
if find_route:
    if not origin_query.strip() or not dest_query.strip():
        st.error("Please enter both departure and destination locations.")
    else:
        with st.spinner("Searching coordinates and calculating alternative routes..."):
            orig_results = search_casablanca_place(origin_query)
            if not orig_results:
                st.error(f"Could not find departure location: '{origin_query}'. Please refine your search.")
            else:
                dest_results = search_casablanca_place(dest_query)
                if not dest_results:
                    st.error(f"Could not find destination location: '{dest_query}'. Please refine your search.")
                else:
                    origin_val = orig_results[0]
                    dest_val = dest_results[0]

                    if (
                        origin_val["lat"] == dest_val["lat"]
                        and origin_val["lng"] == dest_val["lng"]
                    ):
                        st.error("Departure and destination locations must be different.")
                    else:
                        route_result = plan_routes(
                            origin_val,
                            dest_val,
                            sensitivity=sensitivity,
                            max_congestion_pct=max_congestion_pct,
                            avoid_accidents=avoid_accidents,
                            accident_hours=accident_hours,
                        )

if route_result and "error" in route_result:
    st.error(f"Route calculation error: {route_result['error']}")
    route_result = None

# â”€â”€ Results & Metric Comparison Section â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
if route_result:
    st.divider()
    st.subheader("âš¡ Route Comparison")

    c1, c2, c3 = st.columns(3)
    c1.metric(
        "Direct Route (Standard)",
        f"{route_result['direct_km']} km",
        f"~{route_result['direct_eta_min']} min",
    )

    diff_min = route_result["alt_eta_min"] - route_result["direct_eta_min"]
    if diff_min > 0:
        delta_val = f"~{route_result['alt_eta_min']} min (+{diff_min:.1f} min detour)"
    elif diff_min < 0:
        delta_val = f"~{route_result['alt_eta_min']} min (-{abs(diff_min):.1f} min saved!)"
    else:
        delta_val = f"~{route_result['alt_eta_min']} min (equivalent duration)"

    c2.metric(
        "Recommended Route (Optimized)",
        f"{route_result['alt_km']} km",
        delta_val,
    )

    c3.metric(
        "Congestion Exposure",
        f"{route_result['direct_max_congestion']:.0f}/100",
        delta=f"Reduced to {route_result['alt_max_congestion']:.0f}/100",
        delta_color="normal"
        if route_result["alt_max_congestion"] < route_result["direct_max_congestion"]
        else "off",
    )

    if route_result["is_different"]:
        st.success(
            "ðŸ’¡ **Recommended Alternative Route**: Navigates via smoother secondary streets "
            "to avoid major traffic congestion detected on the direct route."
        )
    else:
        st.info("â„¹ï¸ The direct route is currently the fastest and most efficient path under current traffic conditions.")

    if route_result.get("avoided_zone_ids"):
        active_zones_by_id_local = {z["id"]: z for z in active_zones}
        names = [
            active_zones_by_id_local[z]["name"]
            for z in route_result["avoided_zone_ids"]
            if z in active_zones_by_id_local
        ]
        if names:
            st.warning(f"ðŸ›¡ï¸ **Successfully avoided heavy congestion areas**: {', '.join(names)}")

    if route_result.get("avoided_active_videos"):
        st.info(
            f"ðŸš— Optimized detour bypasses high-density sectors: "
            f"**{', '.join(route_result['avoided_active_videos'])}**"
        )

    # Accident avoidance notification
    if avoid_accidents and route_result.get("accident_zone_ids"):
        all_zones_lookup = {z["id"]: z for z in CASABLANCA_ZONES}
        all_zones_lookup.update({z["id"]: z for z in active_zones})
        acc_names = [
            all_zones_lookup[zid]["name"]
            for zid in route_result["accident_zone_ids"]
            if zid in all_zones_lookup
        ]
        if acc_names:
            st.error(
                f"ðŸš¨ **Accident zone(s) detected on or near direct route â€” route rerouted away from**: "
                f"{', '.join(acc_names)}"
            )

# â”€â”€ Accident time-window selector & fetch â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
st.divider()
st.subheader("ðŸ“ Navigation & Traffic Map")

PERIODS = {"Last hour": 1, "Last 24 hours": 24, "Last 7 days": 168}
period_label = st.selectbox("ðŸš¨ Accidents shown on the map", list(PERIODS), index=1)
accident_rows, accident_error = fetch_recent_accidents(PERIODS[period_label])
accident_groups = group_accidents(accident_rows)

if accident_error:
    st.caption("âš ï¸ Accident database unavailable â€” the map shows congestion only.")
elif accident_groups:
    places = ", ".join(
        sorted({g["latest"].get("location_name") or "unknown location" for g in accident_groups})
    )
    st.error(f"ðŸš¨ **{len(accident_rows)} accident(s) detected** ({period_label.lower()}): {places}")
else:
    st.caption(f"âœ… No accident detected ({period_label.lower()}).")

# â”€â”€ Build Folium Map â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
congestion = load_zone_congestion()
if route_result:
    congestion = route_result["congestion"]

if route_result:
    o_lat, o_lng = exact_coordinates(route_result["origin"])
    map_center = [o_lat, o_lng]
    zoom = 13
else:
    map_center = [CASABLANCA_CENTER["lat"], CASABLANCA_CENTER["lng"]]
    zoom = 12

m = folium.Map(location=map_center, zoom_start=zoom, tiles="OpenStreetMap")

# Collect accident positions for quick lookup (to draw warning halos)
accident_positions_set: set[tuple] = {tuple(g["pos"]) for g in accident_groups}

# â”€â”€ Congestion zone circles â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
for zone in active_zones:
    lat, lng = exact_coordinates(zone)
    cong = congestion.get(zone["id"], 0.0)
    color = congestion_color(cong)
    level = congestion_level_label(cong)
    folium.CircleMarker(
        location=[lat, lng],
        radius=10 + cong / 7,
        color=color,
        fill=True,
        fill_color=color,
        fill_opacity=0.7,
        popup=folium.Popup(
            f"<b>{zone['name']}</b><br>"
            f"Source: {zone.get('video_file', 'â€”')}<br>"
            f"Congestion Index: <b>{cong:.0f}/100</b><br>"
            f"Level: <b>{level}</b>",
            max_width=240,
        ),
        tooltip=f"{zone['name']} â€” Index: {cong:.0f}/100 ({level})",
    ).add_to(m)

# â”€â”€ Accident markers â€” pulsing red halo + standard icon â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# Inject CSS once for the pulse animation
pulse_css = """
<style>
@keyframes accidentPulse {
  0%   { transform: scale(1);   opacity: 0.9; }
  50%  { transform: scale(1.6); opacity: 0.3; }
  100% { transform: scale(1);   opacity: 0.9; }
}
.accident-halo {
  width: 40px; height: 40px;
  border-radius: 50%;
  background: rgba(220, 38, 38, 0.45);
  border: 3px solid rgba(220, 38, 38, 0.85);
  animation: accidentPulse 1.4s ease-in-out infinite;
  margin-top: -20px; margin-left: -20px;
}
</style>
"""
m.get_root().html.add_child(folium.Element(pulse_css))

for g in accident_groups:
    latest = g["latest"]
    when = latest["timestamp"]
    when_txt = when.strftime("%d/%m/%Y %H:%M") if hasattr(when, "strftime") else str(when)
    place = latest.get("location_name") or "Unknown location"
    src_video = latest.get("source_video") or "â€”"
    conf_pct = f"{g['max_conf']:.0%}"

    # Pulsing halo (DivIcon)
    folium.Marker(
        location=list(g["pos"]),
        icon=folium.DivIcon(
            html='<div class="accident-halo"></div>',
            icon_size=(40, 40),
            icon_anchor=(20, 20),
        ),
    ).add_to(m)

    # Standard red exclamation marker on top
    folium.Marker(
        location=list(g["pos"]),
        popup=folium.Popup(
            f"<b style='color:#dc2626'>ðŸš¨ Accident Detected</b><br>"
            f"<b>Location:</b> {place}<br>"
            f"<b>Video source:</b> {src_video}<br>"
            f"<b>Last detection:</b> {when_txt}<br>"
            f"<b>Confidence:</b> {conf_pct}<br>"
            f"<b>Reports in window:</b> {g['count']}",
            max_width=280,
        ),
        tooltip=f"ðŸš¨ Accident â€” {place} (conf: {conf_pct})",
        icon=folium.Icon(color="red", icon="exclamation-sign", prefix="glyphicon"),
        z_index_offset=1000,
    ).add_to(m)

# â”€â”€ Route lines â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
if route_result:
    # Direct route â€” gray dashed
    folium.PolyLine(
        route_result["direct_geometry"],
        color="#94a3b8",
        weight=5,
        opacity=0.75,
        dash_array="10 8",
        tooltip="Direct Route (Standard)",
    ).add_to(m)

    # Recommended route â€” blue or green
    line_color = "#2563eb" if route_result["is_different"] else "#16a34a"
    folium.PolyLine(
        route_result["alt_geometry"],
        color=line_color,
        weight=6,
        opacity=0.9,
        tooltip="Recommended Route (Optimized)",
    ).add_to(m)

    o_lat, o_lng = exact_coordinates(route_result["origin"])
    d_lat, d_lng = exact_coordinates(route_result["dest"])

    folium.Marker(
        [o_lat, o_lng],
        popup=f"<b>Departure</b><br>{route_result['origin']['name']}",
        icon=folium.Icon(color="green", icon="play"),
    ).add_to(m)

    folium.Marker(
        [d_lat, d_lng],
        popup=f"<b>Destination</b><br>{route_result['dest']['name']}",
        icon=folium.Icon(color="blue", icon="flag"),
    ).add_to(m)

st_folium(m, width=None, height=520, returned_objects=[])

st.caption(
    "ðŸ’¡ **Legend**: "
    "ðŸŸ¢ Green circle (Low congestion â‰¤30%) | "
    "ðŸŸ  Orange circle (Moderate 30â€“60%) | "
    "ðŸ”´ Red circle (High 60â€“80%) | "
    "âš« Dark-red circle (Severe >80%) | "
    "ðŸš¨ Red pin + pulse (Accident detected) | "
    "ðŸ”µ Blue line (Recommended route) | "
    "â¬œ Dashed gray line (Direct route)"
)

