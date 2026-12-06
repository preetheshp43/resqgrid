"""
Explainable Risk-Scoring & Priority Triage Decision-Support Engine.
Uses transparent deterministic formulations — does NOT represent mathematical
formulas as trained AI or fabricate model confidence metrics.
"""

from typing import Any, Dict, List, Optional, Tuple


CATEGORY_BASE_VULNERABILITY = {
    "flood": 75.0,
    "fire": 78.0,
    "hazmat": 84.0,
    "landslide": 70.0,
    "collapse": 76.0,
    "earthquake": 82.0,
    "cyclone": 72.0,
}

CATEGORY_REQUIRED_RESOURCES = {
    "flood": ["ndrf_boat", "uav_recon", "sar_team"],
    "fire": ["fire_unit", "ambulance", "uav_recon"],
    "hazmat": ["fire_unit", "ambulance", "sdrf_ndrf"],
    "landslide": ["sdrf_ndrf", "heavy_extrication", "ambulance"],
    "collapse": ["heavy_extrication", "ambulance", "sdrf_ndrf"],
    "earthquake": ["heavy_extrication", "sdrf_ndrf", "ambulance", "uav_recon"],
    "cyclone": ["sar_team", "ndrf_boat", "ambulance"],
}


def calculate_risk_score(severity: float, vulnerability: float, escalation_rate: float) -> float:
    """
    Computes composite Risk Index R(i) in [0, 100]:
    R(i) = 0.45 * Severity + 0.35 * Vulnerability + 0.20 * EscalationFactor
    """
    w1, w2, w3 = 0.45, 0.35, 0.20
    risk = (w1 * float(severity)) + (w2 * float(vulnerability)) + (w3 * float(escalation_rate))
    return round(min(100.0, max(0.0, risk)), 2)


def calculate_urgency_priority(
    trapped_victims: int,
    total_victims: int,
    risk_score: float,
    access_window_hours: float,
) -> Tuple[str, float]:
    """
    Priority Assessment Matrix:
    Urgency_raw = (trapped * 2.5 + total * 1.0) * (risk_score / 100) / max(0.5, access_window_hours)
    Scaled to [0, 100].
    """
    urgency_raw = (
        (max(0, trapped_victims) * 2.5 + max(0, total_victims) * 1.0)
        * (max(0.0, risk_score) / 100.0)
        / max(0.5, float(access_window_hours))
    )
    urgency_normalized = round(min(100.0, urgency_raw * 2.5), 2)

    if urgency_normalized >= 75.0 or trapped_victims >= 5 or risk_score >= 85.0:
        return "P1_CRITICAL", urgency_normalized
    if urgency_normalized >= 45.0 or trapped_victims >= 1 or risk_score >= 65.0:
        return "P2_HIGH", urgency_normalized
    if urgency_normalized >= 20.0 or risk_score >= 40.0:
        return "P3_MODERATE", urgency_normalized
    return "P4_LOW", urgency_normalized


def evaluate_incident_triage(
    *,
    category: str,
    reported_severity: float,
    affected_persons: int,
    trapped_persons: int,
    environmental_conditions: Optional[Dict[str, Any]] = None,
    access_window_hours: float = 1.0,
) -> Dict[str, Any]:
    """
    Transparent rule-and-formula triage evaluation.
    Produces explicit scoring factors, required resource types, and actionable recommendations.
    """
    env = environmental_conditions or {}
    cat = (category or "flood").lower()
    reasons: List[str] = []

    base_vuln = CATEGORY_BASE_VULNERABILITY.get(cat, 65.0)
    life_pressure = min(25.0, trapped_persons * 2.0 + affected_persons * 0.4)
    vulnerability_score = round(min(100.0, base_vuln * 0.75 + life_pressure), 2)

    # Escalation factor derived strictly from measurable environment & entrapment inputs
    rainfall = float(env.get("rainfall_mm_hr", 0.0) or 0.0)
    wind = float(env.get("wind_kmh", 0.0) or 0.0)
    water_lvl = float(env.get("water_level_m", 0.0) or 0.0)

    escalation = 30.0
    if trapped_persons > 0:
        escalation += min(35.0, trapped_persons * 4.0)
        reasons.append(f"{trapped_persons} trapped person(s) reported (+{min(35.0, trapped_persons * 4.0):.1f} escalation weight).")
    if water_lvl >= 1.4:
        escalation += 25.0
        reasons.append(f"Water level {water_lvl:.2f}m exceeds 1.40m road cutoff threshold; surface vehicles impeded.")
    elif rainfall >= 40.0:
        escalation += 18.0
        reasons.append(f"Heavy rainfall ({rainfall:.1f} mm/hr) elevates secondary flood/landslide risk.")
    if wind >= 45.0:
        escalation += 12.0
        reasons.append(f"High wind speed ({wind:.1f} km/h) increases structural & aerial hazard.")

    escalation_factor = round(min(100.0, escalation), 2)
    risk_score = calculate_risk_score(reported_severity, vulnerability_score, escalation_factor)
    priority, urgency_score = calculate_urgency_priority(
        trapped_victims=trapped_persons,
        total_victims=affected_persons,
        risk_score=risk_score,
        access_window_hours=access_window_hours,
    )

    reasons.insert(
        0,
        f"Composite Risk Index = 0.45*{reported_severity:.1f} + 0.35*{vulnerability_score:.1f} + 0.20*{escalation_factor:.1f} = {risk_score:.2f}/100.",
    )
    reasons.append(f"Urgency score = {urgency_score:.2f}/100 over {max(0.5, access_window_hours):.1f}h access window -> {priority}.")

    required = list(CATEGORY_REQUIRED_RESOURCES.get(cat, ["sar_team", "ambulance"]))
    if water_lvl >= 1.4 and "ndrf_boat" not in required:
        required.insert(0, "ndrf_boat")

    actions: List[str] = []
    if "ndrf_boat" in required:
        actions.append("Deploy water-rescue boat due to flood depth / marine access.")
    if "fire_unit" in required:
        actions.append("Dispatch fire suppression / hazmat tender with appropriate extinguishing agent.")
    if "heavy_extrication" in required or "sdrf_ndrf" in required:
        actions.append("Dispatch SDRF/USAR heavy extrication squad for structural stabilization and entrapment rescue.")
    if "ambulance" in required or trapped_persons > 0:
        actions.append("Stage medical ambulance unit for immediate triage and casualty transport.")
    if "uav_recon" in required:
        actions.append("Assign aerial reconnaissance UAV for perimeter survey (subject to wind safety limits).")

    return {
        "severity": round(min(100.0, max(0.0, reported_severity)), 2),
        "vulnerability_score": vulnerability_score,
        "escalation_factor": escalation_factor,
        "risk_score": risk_score,
        "urgency_score": urgency_score,
        "priority": priority,
        "required_resource_types": required,
        "reasons": reasons,
        "recommended_actions": actions,
        "scoring_method": "Deterministic Multi-Factor Heuristic (Composite Risk & Urgency Equations)",
        "statistical_confidence": None,
        "confidence_disclaimer": "Heuristic scoring formula (not a trained ML classifier); human verification required.",
    }

