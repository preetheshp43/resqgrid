"""
Multi-Modal Tactical Route Analysis Engine:
- Ground vehicles (`ambulance`, `fire_unit`, `heavy_extrication`, `sdrf_ndrf`, `sar_team`, `usar`):
  NetworkX Dijkstra shortest path over regional road graph (`ROAD_NODES` / `ROAD_EDGES`).
- Water rescue craft (`ndrf_boat`):
  Simulated direct marine/floodplain vector (does NOT use road graph; explicitly SIMULATED & UNVERIFIED).
- Aerial UAV (`uav_recon`):
  Simulated straight-line aerial vector (does NOT use road graph; explicitly SIMULATED & UNVERIFIED).
"""

import math
from typing import Any, Dict, List, Tuple
import networkx as nx

from backend.algorithms.optimization import haversine_distance

GROUND_CATEGORIES = {
    "ambulance",
    "fire_unit",
    "heavy_extrication",
    "sdrf_ndrf",
    "sar_team",
    "usar",
}
WATER_CATEGORIES = {"ndrf_boat"}
AERIAL_CATEGORIES = {"uav_recon"}

# Regional road network junctions (Mangaluru Metro & Coastal Karnataka corridor)
ROAD_NODES: Dict[str, Tuple[float, float, str]] = {
    "PANAMBUR_PORT": (12.9310, 74.8120, "Panambur Marine Base / NH-66 North"),
    "BAIKAMPADY_IND": (12.9512, 74.8021, "Baikampady Industrial Junction"),
    "KULOOR_BRIDGE": (12.9185, 74.8325, "Kuloor NH-66 Crossing"),
    "KOTTARA_EOC": (12.8820, 74.8510, "Kottara Chowki EOC HQ"),
    "KUNTIKAN_AJ": (12.9080, 74.8440, "Kuntikan / AJ Hospital Corridor"),
    "KADRI_FIRE": (12.9050, 74.8590, "Kadri Park / Fire HQ"),
    "NANTOOR_CIR": (12.8860, 74.8630, "Nantoor Highway Circle"),
    "PUMPWELL_JCT": (12.8685, 74.8655, "Pumpwell Elevated Interchange"),
    "WENLOCK_HOSP": (12.8650, 74.8420, "Hampankatta / Wenlock Trauma Center"),
    "BUNDER_PORT": (12.8682, 74.8385, "Bunder Old Port Wharf"),
    "JEPPINAMOGARU": (12.8465, 74.8624, "Jeppinamogaru / Netravati Basin"),
    "ULLAL_BRIDGE": (12.8255, 74.8580, "Ullal / Someshwar Coastal Link"),
    "BAJPE_RING": (12.9420, 74.8880, "Bajpe Elevated Peripheral Bypass"),
    "KAIKAMBA": (12.9285, 74.9280, "Kaikamba Bypass Junction"),
    "GURUPURA_GHAT": (12.9056, 74.9124, "Gurupura NH-169 Ghat"),
    "BANTWAL_SDRF": (12.8905, 75.0320, "Bantwal / BC Road SDRF"),
}

# Road segments: (node_a, node_b, road_name, base_speed_kmh, is_elevated)
ROAD_EDGES: List[Tuple[str, str, str, float, bool]] = [
    ("BAIKAMPADY_IND", "PANAMBUR_PORT", "NH-66 Baikampady Spur", 45.0, False),
    ("PANAMBUR_PORT", "KULOOR_BRIDGE", "NH-66 Panambur-Kuloor", 50.0, False),
    ("KULOOR_BRIDGE", "KUNTIKAN_AJ", "NH-66 Kuloor-Kuntikan", 50.0, True),
    ("KUNTIKAN_AJ", "KOTTARA_EOC", "NH-66 Kuntikan-Kottara", 48.0, True),
    ("KUNTIKAN_AJ", "BAJPE_RING", "Airport Ring Elevated Rd", 55.0, True),
    ("KOTTARA_EOC", "KADRI_FIRE", "Kottara-Kadri Link", 45.0, True),
    ("KOTTARA_EOC", "WENLOCK_HOSP", "MG Road Urban Arterial", 42.0, True),
    ("KADRI_FIRE", "NANTOOR_CIR", "Kadri-Nantoor Highway", 50.0, True),
    ("NANTOOR_CIR", "PUMPWELL_JCT", "NH-66 Nantoor-Pumpwell Flyover", 55.0, True),
    ("NANTOOR_CIR", "BAJPE_RING", "Nantoor-Vamanjoor Bypass", 48.0, True),
    ("PUMPWELL_JCT", "WENLOCK_HOSP", "Kankanady-Hampankatta", 40.0, True),
    ("WENLOCK_HOSP", "BUNDER_PORT", "Bunder Wharf Connector", 35.0, False),
    ("PUMPWELL_JCT", "JEPPINAMOGARU", "NH-66 Jeppinamogaru Underpass", 45.0, False),
    ("WENLOCK_HOSP", "JEPPINAMOGARU", "Morgan's Gate Elevated Link", 40.0, True),
    ("JEPPINAMOGARU", "ULLAL_BRIDGE", "Netravati Bridge South", 45.0, False),
    ("BAJPE_RING", "KAIKAMBA", "Peripheral Elevated Ring", 52.0, True),
    ("KAIKAMBA", "GURUPURA_GHAT", "Kaikamba-Gurupura Rd", 38.0, False),
    ("NANTOOR_CIR", "GURUPURA_GHAT", "NH-169 Gurupura Direct", 42.0, False),
    ("GURUPURA_GHAT", "BANTWAL_SDRF", "Gurupura-Bantwal Corridor", 42.0, False),
    ("PUMPWELL_JCT", "BANTWAL_SDRF", "NH-73 Elevated Arterial", 52.0, True),
]


def _validate_coords(coords: Any) -> bool:
    if not isinstance(coords, (tuple, list)) or len(coords) != 2:
        return False
    try:
        lat = float(coords[0])
        lng = float(coords[1])
    except (TypeError, ValueError):
        return False
    return (
        math.isfinite(lat)
        and math.isfinite(lng)
        and -90.0 <= lat <= 90.0
        and -180.0 <= lng <= 180.0
    )


def _nearest_graph_node(lat: float, lng: float) -> Tuple[str, float]:
    best_id = ""
    best_dist = float("inf")
    for nid, (nlat, nlng, _) in ROAD_NODES.items():
        d = haversine_distance(lat, lng, nlat, nlng)
        if d < best_dist:
            best_dist = d
            best_id = nid
    return best_id, best_dist


def _edge_hazard_impact(
    p1: Tuple[float, float],
    p2: Tuple[float, float],
    hazards: List[Dict[str, Any]],
) -> Tuple[bool, float, List[str]]:
    """
    Evaluate whether a ground road edge intersects active hazards.
    Returns (is_blocked, penalty_multiplier, hazard_notes).
    """
    mid = ((p1[0] + p2[0]) / 2.0, (p1[1] + p2[1]) / 2.0)
    blocked = False
    multiplier = 1.0
    notes: List[str] = []

    for h in hazards:
        if not h.get("is_active", True):
            continue
        coords = h.get("coordinates") or []
        risk_level = str(h.get("risk_level", "caution")).lower()
        h_type = str(h.get("hazard_type", h.get("type", ""))).lower()
        sev = float(h.get("severity", 70.0))

        min_dist = min(
            (
                min(
                    haversine_distance(mid[0], mid[1], c[0], c[1]),
                    haversine_distance(p1[0], p1[1], c[0], c[1]),
                    haversine_distance(p2[0], p2[1], c[0], c[1]),
                )
                for c in coords
            ),
            default=999.0,
        )

        # Within ~450m of hazard corridor
        if min_dist < 0.45:
            if risk_level == "impassable":
                blocked = True
                notes.append(f"Blocked by {h.get('name', h_type)} ({h.get('data_source', 'SIMULATED')})")
            else:
                multiplier += sev / 60.0
                notes.append(f"Caution zone near {h.get('name', h_type)} (+{int((sev/60.0)*100)}% cost)")

    return blocked, multiplier, notes


def _compute_ground_network_route(
    start_coords: Tuple[float, float],
    dest_coords: Tuple[float, float],
    hazard_zones: List[Dict[str, Any]],
    current_flood_level_m: float = 0.0,
) -> Dict[str, Any]:
    """Ground vehicle routing over NetworkX regional road graph."""
    G = nx.Graph()
    for nid, (lat, lng, label) in ROAD_NODES.items():
        G.add_node(nid, lat=lat, lng=lng, label=label)

    blocked_segments: List[Dict[str, Any]] = []
    caution_notes: List[str] = []
    hazard_sources = sorted(
        {str(h.get("data_source", "SIMULATED")) for h in hazard_zones if h.get("is_active", True)}
    )

    for u, v, road_name, speed_kmh, is_elevated in ROAD_EDGES:
        p1 = (ROAD_NODES[u][0], ROAD_NODES[u][1])
        p2 = (ROAD_NODES[v][0], ROAD_NODES[v][1])
        dist_km = max(0.2, haversine_distance(p1[0], p1[1], p2[0], p2[1]))
        base_time_mins = (dist_km / speed_kmh) * 60.0

        flood_blocked = (not is_elevated) and current_flood_level_m >= 1.4
        is_blocked, mult, notes = _edge_hazard_impact(p1, p2, hazard_zones)

        if flood_blocked:
            is_blocked = True
            notes.append(f"Low-lying road submerged under {current_flood_level_m:.2f}m water threshold")

        if is_blocked:
            blocked_segments.append({"road": road_name, "from": u, "to": v, "reasons": notes})
            continue

        caution_notes.extend(notes)
        G.add_edge(
            u,
            v,
            road_name=road_name,
            distance_km=dist_km,
            travel_cost=base_time_mins * mult,
            eta_mins=base_time_mins * (1.0 + (mult - 1.0) * 0.5),
            is_elevated=is_elevated,
        )

    start_node, start_snap_km = _nearest_graph_node(start_coords[0], start_coords[1])
    dest_node, dest_snap_km = _nearest_graph_node(dest_coords[0], dest_coords[1])

    try:
        path_nodes = nx.shortest_path(G, source=start_node, target=dest_node, weight="travel_cost")
    except nx.NetworkXNoPath:
        direct_dist = haversine_distance(start_coords[0], start_coords[1], dest_coords[0], dest_coords[1])
        return {
            "route_mode": "GROUND",
            "route_status": "NO_PASSABLE_GROUND_ROUTE",
            "primary_blocked": True,
            "waypoints": [],
            "road_segments": [],
            "route_segments": [],
            "blocked_segments": blocked_segments,
            "caution_notes": sorted(set(caution_notes)),
            "safe_distance_km": round(direct_dist, 2),
            "safe_eta_mins": None,
            "algorithm": "NetworkX Dijkstra Weighted Road Graph",
            "data_provenance": hazard_sources or ["STATIC_DEMO_ROAD_GRAPH"],
            "safety_verified": False,
            "safety_disclaimer": "All passable ground edges to target are blocked by active hazards/flooding. Water or aerial transport required.",
        }

    waypoints: List[List[float]] = [list(start_coords)]
    segments: List[Dict[str, Any]] = []
    route_segments: List[Dict[str, Any]] = []
    total_dist = start_snap_km + dest_snap_km
    total_eta = ((start_snap_km + dest_snap_km) / 35.0) * 60.0

    for idx, nid in enumerate(path_nodes):
        lat, lng, _label = ROAD_NODES[nid]
        waypoints.append([lat, lng])
        if idx < len(path_nodes) - 1:
            edge = G[nid][path_nodes[idx + 1]]
            total_dist += edge["distance_km"]
            total_eta += edge["eta_mins"]
            seg_dist = round(edge["distance_km"], 2)
            segments.append({
                "from": ROAD_NODES[nid][2],
                "to": ROAD_NODES[path_nodes[idx + 1]][2],
                "road": edge["road_name"],
                "distance_km": seg_dist,
                "elevated": edge["is_elevated"],
            })
            route_segments.append({
                "from": ROAD_NODES[nid][2],
                "to": ROAD_NODES[path_nodes[idx + 1]][2],
                "label": edge["road_name"],
                "distance_km": seg_dist,
                "mode": "GROUND",
                "elevated": edge["is_elevated"],
            })
    waypoints.append(list(dest_coords))

    live_sensor_used = "LIVE_SENSOR" in hazard_sources
    return {
        "route_mode": "GROUND",
        "route_status": "BYPASS_COMPUTED" if blocked_segments else "GRAPH_OPTIMAL_ROUTE",
        "primary_blocked": len(blocked_segments) > 0,
        "waypoints": waypoints,
        "road_segments": segments,
        "route_segments": route_segments,
        "blocked_segments": blocked_segments,
        "caution_notes": sorted(set(caution_notes)),
        "safe_distance_km": round(total_dist, 2),
        "safe_eta_mins": round(max(1.5, total_eta), 1),
        "algorithm": "NetworkX Dijkstra Weighted Road Graph",
        "data_provenance": hazard_sources or ["STATIC_DEMO_ROAD_GRAPH"],
        "safety_verified": False,
        "safety_disclaimer": (
            "Ground road route computed over regional demonstration road graph using reported/simulated hazards; "
            "field verification required before committing vehicles."
            if not live_sensor_used
            else (
                "Live hazard telemetry informed ground route selection, but does not verify full route safety, "
                "surface conditions, or navigability; field verification required before committing vehicles."
            )
        ),
    }


def _corridor_hazards(
    start_coords: Tuple[float, float],
    dest_coords: Tuple[float, float],
    hazard_zones: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Collect active hazards near start, midpoint, or destination along direct vector."""
    mid = ((start_coords[0] + dest_coords[0]) / 2.0, (start_coords[1] + dest_coords[1]) / 2.0)
    near: List[Dict[str, Any]] = []
    for h in hazard_zones:
        if not h.get("is_active", True):
            continue
        coords = h.get("coordinates") or []
        min_d = min(
            (
                min(
                    haversine_distance(start_coords[0], start_coords[1], c[0], c[1]),
                    haversine_distance(mid[0], mid[1], c[0], c[1]),
                    haversine_distance(dest_coords[0], dest_coords[1], c[0], c[1]),
                )
                for c in coords
            ),
            default=999.0,
        )
        if min_d < 0.65:
            near.append(h)
    return near


def _compute_simulated_water_route(
    start_coords: Tuple[float, float],
    dest_coords: Tuple[float, float],
    hazard_zones: List[Dict[str, Any]],
    current_flood_level_m: float = 0.0,
) -> Dict[str, Any]:
    """
    Simulated water-rescue corridor for `ndrf_boat`.
    Does NOT use ROAD_NODES or ROAD_EDGES and does NOT claim navigable waterway verification.
    """
    dist_km = haversine_distance(start_coords[0], start_coords[1], dest_coords[0], dest_coords[1])
    active_sources = sorted(
        {"SIMULATED_MARINE_CORRIDOR", *(str(h.get("data_source", "SIMULATED")) for h in hazard_zones if h.get("is_active", True))}
    )
    near_hazards = _corridor_hazards(start_coords, dest_coords, hazard_zones)

    blocked_segments: List[Dict[str, Any]] = []
    caution_notes: List[str] = [
        "Direct simulated watercraft vector; real river bathymetry, flow velocity, and submerged structures are unmodeled."
    ]

    for h in near_hazards:
        h_type = str(h.get("hazard_type", "")).lower()
        risk_level = str(h.get("risk_level", "caution")).lower()
        if h_type == "fire_perimeter" and risk_level == "impassable":
            blocked_segments.append({
                "road": h.get("name", "Thermal/Chemical Marine Exclusion"),
                "from": "ORIGIN",
                "to": "TARGET",
                "reasons": ["Active impassable fire/chemical perimeter obstructs watercraft approach."],
            })
        elif h_type in {"debris_blockage", "bridge_collapse"}:
            caution_notes.append(f"Submerged/floating debris caution near {h.get('name', h_type)}.")

    # Defensibility checks: exceed coastal boat deployment range, impassable fire exclusion, or dry inland target
    inland_dry = current_flood_level_m < 0.3 and dest_coords[1] > 74.88
    if dist_km > 60.0 or blocked_segments or inland_dry:
        reason = (
            "Target exceeds 60 km inflatable watercraft operating envelope."
            if dist_km > 60.0
            else "Impassable fire/chemical exclusion hazard blocks direct watercraft corridor."
            if blocked_segments
            else "Insufficient flood depth (< 0.3m) and no navigable inland waterway chart for target coordinate."
        )
        return {
            "route_mode": "WATER_SIMULATED",
            "route_status": "WATER_ROUTE_UNAVAILABLE",
            "primary_blocked": True,
            "waypoints": [],
            "road_segments": [],
            "route_segments": [],
            "blocked_segments": blocked_segments,
            "caution_notes": caution_notes,
            "safe_distance_km": round(dist_km, 2),
            "safe_eta_mins": None,
            "algorithm": "Simulated Marine/Floodplain Vector (No Road Graph)",
            "data_provenance": active_sources,
            "safety_verified": False,
            "safety_disclaimer": f"SIMULATED WATER ROUTE UNAVAILABLE: {reason}",
        }

    eta_mins = round(max(2.0, (dist_km / 35.0) * 60.0), 1)
    seg_label = "Simulated Direct Water/Floodplain Corridor (Unverified)"
    return {
        "route_mode": "WATER_SIMULATED",
        "route_status": "SIMULATED_WATER_CORRIDOR",
        "primary_blocked": False,
        "waypoints": [list(start_coords), list(dest_coords)],
        "road_segments": [],
        "route_segments": [
            {
                "from": "Boat Launch / Staging Coordinate",
                "to": "Target Incident Zone",
                "label": seg_label,
                "distance_km": round(dist_km, 2),
                "mode": "WATER_SIMULATED",
            }
        ],
        "blocked_segments": [],
        "caution_notes": caution_notes,
        "safe_distance_km": round(dist_km, 2),
        "safe_eta_mins": eta_mins,
        "algorithm": "Simulated Marine/Floodplain Vector (No Road Graph)",
        "data_provenance": active_sources,
        "safety_verified": False,
        "safety_disclaimer": (
            "SIMULATED & UNVERIFIED WATER ROUTE: Estimated straight-line marine/floodplain vector only. "
            "Navigable waterways, river depth, currents, and submerged hazards are NOT verified; crew visual recon mandatory."
        ),
    }


def _compute_simulated_aerial_route(
    start_coords: Tuple[float, float],
    dest_coords: Tuple[float, float],
    hazard_zones: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Simulated straight-line aerial UAV corridor for `uav_recon`.
    Does NOT use ROAD_NODES or ROAD_EDGES and does NOT claim airspace/flight safety verification.
    """
    dist_km = haversine_distance(start_coords[0], start_coords[1], dest_coords[0], dest_coords[1])
    active_sources = sorted(
        {"SIMULATED_AERIAL_VECTOR", *(str(h.get("data_source", "SIMULATED")) for h in hazard_zones if h.get("is_active", True))}
    )
    near_hazards = _corridor_hazards(start_coords, dest_coords, hazard_zones)

    caution_notes: List[str] = [
        "Straight-line simulated aerial vector; terrain elevation, structures, wind shear, and airspace restrictions are unmodeled."
    ]
    for h in near_hazards:
        h_type = str(h.get("hazard_type", "")).lower()
        if h_type == "fire_perimeter":
            caution_notes.append(f"Thermal/smoke plume near {h.get('name', 'target')}; maintain >= 120m AGL standoff.")

    if dist_km > 40.0:
        return {
            "route_mode": "AERIAL_SIMULATED",
            "route_status": "AERIAL_ROUTE_UNAVAILABLE",
            "primary_blocked": True,
            "waypoints": [],
            "road_segments": [],
            "route_segments": [],
            "blocked_segments": [],
            "caution_notes": caution_notes,
            "safe_distance_km": round(dist_km, 2),
            "safe_eta_mins": None,
            "algorithm": "Simulated Straight-Line UAV Vector (No Road Graph)",
            "data_provenance": active_sources,
            "safety_verified": False,
            "safety_disclaimer": (
                "SIMULATED AERIAL ROUTE UNAVAILABLE: Target exceeds 40 km tactical UAV radio/battery operational envelope."
            ),
        }

    eta_mins = round(max(1.0, (dist_km / 85.0) * 60.0), 1)
    seg_label = "Simulated Straight-Line UAV Corridor (Unverified)"
    return {
        "route_mode": "AERIAL_SIMULATED",
        "route_status": "SIMULATED_AERIAL_CORRIDOR",
        "primary_blocked": False,
        "waypoints": [list(start_coords), list(dest_coords)],
        "road_segments": [],
        "route_segments": [
            {
                "from": "UAV Launch Coordinate",
                "to": "Target Recon Sector",
                "label": seg_label,
                "distance_km": round(dist_km, 2),
                "mode": "AERIAL_SIMULATED",
            }
        ],
        "blocked_segments": [],
        "caution_notes": caution_notes,
        "safe_distance_km": round(dist_km, 2),
        "safe_eta_mins": eta_mins,
        "algorithm": "Simulated Straight-Line UAV Vector (No Road Graph)",
        "data_provenance": active_sources,
        "safety_verified": False,
        "safety_disclaimer": (
            "SIMULATED & UNVERIFIED AERIAL ROUTE: Straight-line LOS estimate only. "
            "Obstacle clearance, terrain DEM, weather minimums, and DGCA/ATC flight permissions are NOT modeled."
        ),
    }


def compute_network_route(
    start_coords: Tuple[float, float],
    dest_coords: Tuple[float, float],
    hazard_zones: List[Dict[str, Any]],
    vehicle_category: str = "ambulance",
    current_flood_level_m: float = 0.0,
) -> Dict[str, Any]:
    """
    Dispatches tactical routing by vehicle category:
    - Ground categories -> NetworkX Dijkstra road-graph routing
    - `ndrf_boat` -> Simulated water corridor (unverified)
    - `uav_recon` -> Simulated aerial vector (unverified)
    """
    if not _validate_coords(start_coords) or not _validate_coords(dest_coords):
        return {
            "route_mode": "GROUND",
            "route_status": "INVALID_COORDINATES",
            "primary_blocked": True,
            "waypoints": [],
            "road_segments": [],
            "route_segments": [],
            "blocked_segments": [],
            "caution_notes": ["Invalid or out-of-range coordinates supplied."],
            "safe_distance_km": 0.0,
            "safe_eta_mins": None,
            "algorithm": "Input Validation Guard",
            "data_provenance": ["NONE"],
            "safety_verified": False,
            "safety_disclaimer": "Route cannot be computed: start or destination coordinates are invalid.",
        }

    cat = (vehicle_category or "").strip().lower()
    if cat in WATER_CATEGORIES:
        return _compute_simulated_water_route(
            start_coords=start_coords,
            dest_coords=dest_coords,
            hazard_zones=hazard_zones,
            current_flood_level_m=current_flood_level_m,
        )
    if cat in AERIAL_CATEGORIES:
        return _compute_simulated_aerial_route(
            start_coords=start_coords,
            dest_coords=dest_coords,
            hazard_zones=hazard_zones,
        )
    if cat in GROUND_CATEGORIES:
        return _compute_ground_network_route(
            start_coords=start_coords,
            dest_coords=dest_coords,
            hazard_zones=hazard_zones,
            current_flood_level_m=current_flood_level_m,
        )

    return {
        "route_mode": "GROUND",
        "route_status": "UNSUPPORTED_VEHICLE_CATEGORY",
        "primary_blocked": True,
        "waypoints": [],
        "road_segments": [],
        "route_segments": [],
        "blocked_segments": [],
        "caution_notes": [f"Unsupported vehicle_category '{vehicle_category}'."],
        "safe_distance_km": round(haversine_distance(start_coords[0], start_coords[1], dest_coords[0], dest_coords[1]), 2),
        "safe_eta_mins": None,
        "algorithm": "Mode Dispatch Guard",
        "data_provenance": ["NONE"],
        "safety_verified": False,
        "safety_disclaimer": f"Unsupported vehicle category '{vehicle_category}'. No route computed.",
    }


def compute_hazard_free_route(
    start_coords: Tuple[float, float],
    dest_coords: Tuple[float, float],
    hazard_zones: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Backwards-compatible wrapper around compute_network_route."""
    return compute_network_route(start_coords, dest_coords, hazard_zones)
