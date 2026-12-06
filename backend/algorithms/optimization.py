"""
Combinatorial Resource Optimization Engine using the Hungarian Algorithm
(scipy.optimize.linear_sum_assignment).

Evaluates:
- Incident severity & priority weight
- Category compatibility & flood-depth vehicle restrictions
- Availability & maintenance status (never assigns unavailable assets)
- Rescue capacity vs trapped victims
- Haversine distance & estimated travel time (ETA)
- Equipment readiness & fuel/battery reserves
- Prevention of double allocation across active incidents
"""

import math
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from scipy.optimize import linear_sum_assignment

INFEASIBLE_COST = 1e6

# Compatible resource categories per incident type (ordered by primary preference)
INCIDENT_RESOURCE_COMPATIBILITY: Dict[str, List[str]] = {
    "flood": ["ndrf_boat", "uav_recon", "sar_team", "sdrf_ndrf", "ambulance"],
    "fire": ["fire_unit", "ambulance", "uav_recon", "sdrf_ndrf"],
    "hazmat": ["fire_unit", "ambulance", "sdrf_ndrf", "uav_recon"],
    "landslide": ["sdrf_ndrf", "heavy_extrication", "ambulance", "sar_team", "uav_recon"],
    "collapse": ["heavy_extrication", "sdrf_ndrf", "ambulance", "sar_team", "uav_recon"],
    "earthquake": ["heavy_extrication", "sdrf_ndrf", "ambulance", "sar_team", "uav_recon"],
    "cyclone": ["sar_team", "ndrf_boat", "ambulance", "fire_unit", "uav_recon"],
}

PRIORITY_DISCOUNT = {
    "P1_CRITICAL": 0.65,  # Lower effective cost => prioritized in matching
    "P2_HIGH": 0.85,
    "P3_MODERATE": 1.0,
    "P4_LOW": 1.2,
}


def haversine_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Computes great-circle distance in kilometers between two GPS points."""
    earth_radius_km = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2) ** 2
    )
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return earth_radius_km * c


def _check_compatibility_and_cost(
    inc: Dict[str, Any],
    res: Dict[str, Any],
) -> Tuple[bool, float, float, float, List[str]]:
    """
    Evaluate whether `res` is feasible for `inc` and compute assignment cost.
    Returns: (is_feasible, cost, distance_km, eta_mins, reasons)
    """
    reasons: List[str] = []
    inc_cat = (inc.get("category") or inc.get("type") or "flood").lower()
    res_cat = (res.get("category") or res.get("type") or "").lower()

    allowed_cats = INCIDENT_RESOURCE_COMPATIBILITY.get(inc_cat, [])
    req_types = inc.get("required_resource_types") or allowed_cats

    if res_cat not in allowed_cats and res_cat not in req_types:
        return False, INFEASIBLE_COST, 0.0, 0.0, [f"Category '{res_cat}' incompatible with '{inc_cat}' incident."]

    # Operational readiness checks
    fuel = float(res.get("fuel_battery_pct", res.get("fuelBatteryPercent", 100.0)))
    readiness = float(res.get("equipment_readiness_pct", 100.0))
    if res.get("status", "").upper() != "AVAILABLE":
        return False, INFEASIBLE_COST, 0.0, 0.0, [f"Unit status is '{res.get('status')}', not AVAILABLE."]
    if res.get("maintenance_status", "NONE").upper() != "NONE":
        return False, INFEASIBLE_COST, 0.0, 0.0, ["Unit is under maintenance."]
    if fuel < 20.0:
        return False, INFEASIBLE_COST, 0.0, 0.0, [f"Fuel/battery ({fuel:.0f}%) below 20% safety reserve."]
    if readiness < 50.0:
        return False, INFEASIBLE_COST, 0.0, 0.0, [f"Equipment readiness ({readiness:.0f}%) below 50% threshold."]

    # Environmental hazard compatibility (e.g. flooded road restricts heavy wheeled apparatus for direct water extraction)
    env = inc.get("environmental_conditions") or {}
    water_lvl = float(env.get("water_level_m", 0.0) or 0.0)
    if inc_cat == "flood" and water_lvl >= 1.4 and res_cat in {"fire_unit", "heavy_extrication"}:
        return False, INFEASIBLE_COST, 0.0, 0.0, [
            f"Flood depth ({water_lvl:.2f}m) exceeds safe wading depth for '{res_cat}'."
        ]

    inc_lat = float(inc.get("lat") or inc["location"]["lat"])
    inc_lng = float(inc.get("lng") or inc["location"]["lng"])
    res_lat = float(res.get("lat") or res["location"]["lat"])
    res_lng = float(res.get("lng") or res["location"]["lng"])

    dist_km = haversine_distance(inc_lat, inc_lng, res_lat, res_lng)
    speed = max(15.0, float(res.get("speed_kmh", res.get("speedKmH", 45.0))))
    eta_mins = (dist_km / speed) * 60.0

    # Capability & preference rank penalty
    if res_cat in req_types:
        pref_idx = req_types.index(res_cat)
        capability_penalty = pref_idx * 4.0
        reasons.append(f"Primary/required capability '{res_cat}' matches {inc_cat} incident requirements.")
    else:
        pref_idx = allowed_cats.index(res_cat)
        capability_penalty = 8.0 + pref_idx * 4.0
        reasons.append(f"Secondary compatible category '{res_cat}' eligible for {inc_cat} support.")

    # Capacity coverage vs trapped victims
    trapped = int(inc.get("trapped_persons", inc.get("victimCount", {}).get("trapped", 0)) or 0)
    cap = int(res.get("rescue_capacity", res.get("capacity", 4)) or 1)
    if trapped > 0 and cap < trapped:
        capacity_penalty = min(15.0, (trapped - cap) * 1.2)
    else:
        capacity_penalty = 0.0
        if trapped > 0:
            reasons.append(f"Unit rescue capacity ({cap}) covers {trapped} trapped person(s).")

    # Fuel & readiness penalty
    readiness_penalty = ((100.0 - readiness) * 0.12) + ((100.0 - fuel) * 0.08)

    # Priority scaling (higher priority incidents get lower cost so solver never starves P1)
    priority = inc.get("priority", "P2_HIGH")
    prio_factor = PRIORITY_DISCOUNT.get(priority, 1.0)

    raw_cost = eta_mins + capability_penalty + capacity_penalty + readiness_penalty
    final_cost = round(raw_cost * prio_factor, 3)

    reasons.append(f"Distance {dist_km:.2f} km -> ETA {eta_mins:.1f} min at {speed:.0f} km/h.")
    reasons.append(f"Readiness {readiness:.0f}%, Fuel/Battery {fuel:.0f}% (Optimization cost: {final_cost:.2f}).")

    return True, final_cost, round(dist_km, 2), round(max(1.5, eta_mins), 1), reasons


def solve_hungarian_optimization(
    incidents: List[Dict[str, Any]],
    resources: List[Dict[str, Any]],
    already_assigned_resource_ids: Optional[set] = None,
) -> Dict[str, Any]:
    """
    Runs the Kuhn-Munkres Hungarian algorithm via scipy.optimize.linear_sum_assignment.
    Guarantees:
    - No unavailable resource is assigned.
    - No resource is double-allocated.
    - Incompatible pairs receive INFEASIBLE_COST and are rejected post-solve.
    - Incidents with no feasible resource are explicitly reported in `unassigned`.
    """
    excluded_ids = set(already_assigned_resource_ids or set())
    candidate_resources = [
        r for r in resources
        if r["id"] not in excluded_ids
        and str(r.get("status", "")).upper() == "AVAILABLE"
        and str(r.get("maintenance_status", "NONE")).upper() == "NONE"
        and not r.get("current_incident_id")
    ]

    # Filter active incidents needing optimization (exclude resolved/closed)
    open_incidents = [
        i for i in incidents
        if str(i.get("status", "")).upper() not in {"RESOLVED", "CLOSED"}
    ]

    # Sort highest urgency/severity first for clean reporting
    open_incidents.sort(
        key=lambda x: (
            PRIORITY_DISCOUNT.get(x.get("priority", "P3_MODERATE"), 1.0),
            -float(x.get("urgency_score", x.get("severity", 0.0))),
        )
    )

    if not open_incidents:
        return {
            "algorithm": "Kuhn-Munkres Hungarian Bipartite Assignment (scipy.optimize.linear_sum_assignment)",
            "recommended_assignments": [],
            "unassigned_incidents": [],
            "available_pool_count": len(candidate_resources),
            "summary": "No active open incidents require assignment.",
        }

    if not candidate_resources:
        return {
            "algorithm": "Kuhn-Munkres Hungarian Bipartite Assignment (scipy.optimize.linear_sum_assignment)",
            "recommended_assignments": [],
            "unassigned_incidents": [
                {
                    "incident_id": inc["id"],
                    "title": inc.get("title", inc["id"]),
                    "priority": inc.get("priority", "P2_HIGH"),
                    "reason": "No AVAILABLE rescue units in active fleet pool.",
                }
                for inc in open_incidents
            ],
            "available_pool_count": 0,
            "summary": "All fleet assets are currently dispatched, reserved, or in maintenance.",
        }

    n_inc = len(open_incidents)
    n_res = len(candidate_resources)

    # Build cost matrix (n_inc x n_res)
    cost_matrix = np.full((n_inc, n_res), INFEASIBLE_COST, dtype=float)
    meta_matrix: Dict[Tuple[int, int], Tuple[float, float, List[str]]] = {}

    for i_idx, inc in enumerate(open_incidents):
        for r_idx, res in enumerate(candidate_resources):
            feasible, cost, dist_km, eta_mins, reasons = _check_compatibility_and_cost(inc, res)
            if feasible:
                cost_matrix[i_idx, r_idx] = cost
                meta_matrix[(i_idx, r_idx)] = (dist_km, eta_mins, reasons)

    row_ind, col_ind = linear_sum_assignment(cost_matrix)

    recommended: List[Dict[str, Any]] = []
    assigned_inc_indices = set()

    for r_i, c_i in zip(row_ind, col_ind):
        assigned_cost = float(cost_matrix[r_i, c_i])
        if assigned_cost >= INFEASIBLE_COST * 0.5:
            # Infeasible dummy match — do NOT allocate!
            continue

        inc = open_incidents[r_i]
        res = candidate_resources[c_i]
        dist_km, eta_mins, reasons = meta_matrix[(r_i, c_i)]
        assigned_inc_indices.add(r_i)

        recommended.append({
            "incident_id": inc["id"],
            "incident_title": inc.get("title", inc["id"]),
            "incident_priority": inc.get("priority", "P2_HIGH"),
            "resource_id": res["id"],
            "resource_name": res["name"],
            "resource_category": res.get("category") or res.get("type"),
            "cost_score": round(assigned_cost, 3),
            "distance_km": dist_km,
            "estimated_eta_mins": eta_mins,
            "selection_reasons": reasons,
        })

    unassigned: List[Dict[str, Any]] = []
    for idx, inc in enumerate(open_incidents):
        if idx not in assigned_inc_indices:
            # Determine exact diagnostic reason
            had_any_feasible = any(cost_matrix[idx, c] < INFEASIBLE_COST * 0.5 for c in range(n_res))
            reason = (
                "All compatible units were allocated to higher-priority emergencies by global cost minimization."
                if had_any_feasible
                else f"No AVAILABLE unit meets capability & environmental safety criteria for {inc.get('category', 'incident')}."
            )
            unassigned.append({
                "incident_id": inc["id"],
                "title": inc.get("title", inc["id"]),
                "priority": inc.get("priority", "P2_HIGH"),
                "reason": reason,
            })

    return {
        "algorithm": "Kuhn-Munkres Hungarian Bipartite Assignment (scipy.optimize.linear_sum_assignment)",
        "recommended_assignments": recommended,
        "unassigned_incidents": unassigned,
        "available_pool_count": len(candidate_resources),
        "summary": f"Matched {len(recommended)} unit(s) across {n_inc} active incident(s); {len(unassigned)} unassigned.",
    }


def optimize_resource_assignment(
    incidents: List[Dict[str, Any]],
    resources: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Backwards-compatible wrapper returning assignment list."""
    result = solve_hungarian_optimization(incidents, resources)
    return [
        {
            "incident_id": a["incident_id"],
            "resource_id": a["resource_id"],
            "resource_name": a["resource_name"],
            "estimated_eta_minutes": a["estimated_eta_mins"],
            "distance_km": a["distance_km"],
            "cost_score": a["cost_score"],
            "selection_reasons": a["selection_reasons"],
        }
        for a in result["recommended_assignments"]
    ]

