"""
Automated tests for RESQGRID Backend:
- Authentication & RBAC permissions
- Incident creation, validation, and strict lifecycle transitions
- Hungarian resource optimization, compatibility, and unassigned reporting
- Double-allocation prevention (API & DB partial unique index)
- Incident resolution releasing ONLY assigned resources
- NetworkX hazard-aware routing, Flood forecasts, and OpenCV image analysis
"""

import io
import os
import tempfile
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from backend.algorithms import (
    analyze_disaster_image,
    compute_network_route,
    solve_hungarian_optimization,
)
from backend.database.seed import seed_database
from backend.database.session import Base, get_db
from backend.main import app
from backend.models.domain import ResourceAssignment


@pytest.fixture()
def client_and_db(tmp_path: Path):
    db_file = tmp_path / "test_resqgrid.db"
    test_engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    Base.metadata.create_all(bind=test_engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine, future=True)

    db = TestingSessionLocal()
    seed_database(db)
    db.close()

    def override_get_db():
        s = TestingSessionLocal()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client, TestingSessionLocal
    app.dependency_overrides.clear()
    test_engine.dispose()


def _login(client: TestClient, username: str, password: str) -> str:
    res = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


def test_auth_and_rbac_permissions(client_and_db):
    client, _ = client_and_db

    # Unauthenticated access rejected
    assert client.get("/api/v1/incidents").status_code == 401

    # Invalid login rejected
    bad = client.post("/api/v1/auth/login", json={"username": "commander", "password": "wrong"})
    assert bad.status_code == 401

    obs_token = _login(client, "observer", "Obs@ResQ2026")
    ops_token = _login(client, "ops", "Ops@ResQ2026")
    cmd_token = _login(client, "commander", "Cmdr@ResQ2026")

    # Observer can read but cannot create incident
    assert client.get("/api/v1/incidents", headers={"Authorization": f"Bearer {obs_token}"}).status_code == 200
    create_denied = client.post(
        "/api/v1/incidents",
        headers={"Authorization": f"Bearer {obs_token}"},
        json={
            "title": "Test Unauthorized",
            "category": "flood",
            "lat": 12.85,
            "lng": 74.86,
            "address": "Test Area",
            "affected_persons": 2,
            "trapped_persons": 1,
        },
    )
    assert create_denied.status_code == 403

    # Operations Officer can run optimization, but CANNOT approve final dispatch
    opt_res = client.post("/api/v1/optimization/run", headers={"Authorization": f"Bearer {ops_token}"})
    assert opt_res.status_code == 200
    proposals = opt_res.json()["recommended_assignments"]
    assert len(proposals) >= 1
    asn_id = proposals[0]["assignment_id"]

    approve_denied = client.post(
        f"/api/v1/optimization/assignments/{asn_id}/decide",
        headers={"Authorization": f"Bearer {ops_token}"},
        json={"decision": "APPROVE", "commander_notes": "Ops attempting approval"},
    )
    assert approve_denied.status_code == 403

    # Commander CAN approve, producing a genuine 64-hex SHA-256 signature
    approve_ok = client.post(
        f"/api/v1/optimization/assignments/{asn_id}/decide",
        headers={"Authorization": f"Bearer {cmd_token}"},
        json={"decision": "APPROVE", "commander_notes": "Commander approved."},
    )
    assert approve_ok.status_code == 200
    sig = approve_ok.json()["audit_signature"]
    assert sig and len(sig) == 64
    int(sig, 16)  # valid hexadecimal SHA-256


def test_incident_validation_and_lifecycle_transitions(client_and_db):
    client, _ = client_and_db
    ops_token = _login(client, "ops", "Ops@ResQ2026")
    headers = {"Authorization": f"Bearer {ops_token}"}

    # Validation: trapped > affected must fail
    bad_inc = client.post(
        "/api/v1/incidents",
        headers=headers,
        json={
            "title": "Invalid Victim Counts",
            "category": "fire",
            "lat": 12.9,
            "lng": 74.85,
            "address": "Test St",
            "affected_persons": 2,
            "trapped_persons": 5,
        },
    )
    assert bad_inc.status_code == 422

    # Create valid incident
    ok_inc = client.post(
        "/api/v1/incidents",
        headers=headers,
        json={
            "title": "Harbor Jetty Flood",
            "category": "flood",
            "lat": 12.86,
            "lng": 74.84,
            "address": "Harbor Gate",
            "affected_persons": 10,
            "trapped_persons": 6,
            "reported_severity": 85,
            "environmental_conditions": {"water_level_m": 1.7, "rainfall_mm_hr": 50},
        },
    )
    assert ok_inc.status_code == 201
    inc_data = ok_inc.json()
    inc_id = inc_data["id"]
    assert inc_data["status"] == "PRIORITIZED"
    assert inc_data["priority"] == "P1_CRITICAL"
    assert len(inc_data["history"]) == 2

    # Invalid transition: PRIORITIZED -> EN_ROUTE (skipping dispatch/resolve rules)
    bad_trans = client.post(
        f"/api/v1/incidents/{inc_id}/status",
        headers=headers,
        json={"status": "EN_ROUTE", "note": "Should fail"},
    )
    assert bad_trans.status_code == 400

    # Valid transitions: PRIORITIZED -> RESOLVED -> CLOSED
    res_ok = client.post(
        f"/api/v1/incidents/{inc_id}/status",
        headers=headers,
        json={"status": "RESOLVED", "note": "Local team cleared", "rescued_delta": 6},
    )
    assert res_ok.status_code == 200
    assert res_ok.json()["status"] == "RESOLVED"
    assert res_ok.json()["trapped_persons"] == 0

    cls_ok = client.post(
        f"/api/v1/incidents/{inc_id}/status",
        headers=headers,
        json={"status": "CLOSED", "note": "After-action filed"},
    )
    assert cls_ok.status_code == 200
    assert cls_ok.json()["status"] == "CLOSED"

    # Cannot reopen a CLOSED incident
    reopen_fail = client.post(
        f"/api/v1/incidents/{inc_id}/status",
        headers=headers,
        json={"status": "VERIFIED"},
    )
    assert reopen_fail.status_code == 400


def test_double_allocation_prevention_and_selective_release(client_and_db):
    client, SessionMaker = client_and_db
    cmd_token = _login(client, "commander", "Cmdr@ResQ2026")
    headers = {"Authorization": f"Bearer {cmd_token}"}

    # Propose same boat RES-BOAT-01 for INC-MNG-001 twice
    p1 = client.post(
        "/api/v1/optimization/assign",
        headers=headers,
        json={"incident_id": "INC-MNG-001", "resource_id": "RES-BOAT-01", "notes": "First proposal"},
    )
    p2 = client.post(
        "/api/v1/optimization/assign",
        headers=headers,
        json={"incident_id": "INC-MNG-001", "resource_id": "RES-BOAT-01", "notes": "Duplicate proposal"},
    )
    assert p1.status_code == 201 and p2.status_code == 201
    a1_id = p1.json()["id"]
    a2_id = p2.json()["id"]

    # First approval succeeds
    d1 = client.post(
        f"/api/v1/optimization/assignments/{a1_id}/decide",
        headers=headers,
        json={"decision": "APPROVE"},
    )
    assert d1.status_code == 200

    # Second approval for already-dispatched boat MUST fail with 409 Conflict
    d2 = client.post(
        f"/api/v1/optimization/assignments/{a2_id}/decide",
        headers=headers,
        json={"decision": "APPROVE"},
    )
    assert d2.status_code == 409

    # Verify DB-level partial unique index rejects a second ACTIVE assignment for RES-BOAT-01
    db = SessionMaker()
    try:
        db.add(
            ResourceAssignment(
                id="ASN-DB-CONFLICT",
                incident_id="INC-MNG-001",
                resource_id="RES-BOAT-01",
                status="ACTIVE",
            )
        )
        with pytest.raises(IntegrityError):
            db.commit()
    finally:
        db.rollback()
        db.close()

    # Check selective release rule:
    # Resolving INC-MNG-001 must release RES-BOAT-01 back to AVAILABLE,
    # while leaving RES-AMB-01 (on INC-MNG-004) EN_ROUTE and RES-RECON-01 (on INC-MNG-003) ON_SCENE!
    resolve_mng1 = client.post(
        "/api/v1/incidents/INC-MNG-001/status",
        headers=headers,
        json={"status": "RESOLVED", "note": "Flood sector evacuated"},
    )
    assert resolve_mng1.status_code == 200

    fleet = {r["id"]: r for r in client.get("/api/v1/resources", headers=headers).json()}
    assert fleet["RES-BOAT-01"]["status"] == "AVAILABLE"
    assert fleet["RES-BOAT-01"]["current_incident_id"] is None
    assert fleet["RES-AMB-01"]["status"] == "EN_ROUTE"
    assert fleet["RES-AMB-01"]["current_incident_id"] == "INC-MNG-004"
    assert fleet["RES-RECON-01"]["status"] == "ON_SCENE"
    assert fleet["RES-RECON-01"]["current_incident_id"] == "INC-MNG-003"


def test_hungarian_algorithm_compatibility_and_unassigned_reporting():
    incidents = [
        {
            "id": "INC-FLOOD",
            "title": "Deep Flood",
            "category": "flood",
            "lat": 12.8465,
            "lng": 74.8624,
            "priority": "P1_CRITICAL",
            "status": "PRIORITIZED",
            "urgency_score": 95.0,
            "trapped_persons": 8,
            "environmental_conditions": {"water_level_m": 1.8},
            "required_resource_types": ["ndrf_boat"],
        },
        {
            "id": "INC-FIRE-2",
            "title": "Warehouse Fire",
            "category": "fire",
            "lat": 12.9512,
            "lng": 74.8021,
            "priority": "P1_CRITICAL",
            "status": "PRIORITIZED",
            "urgency_score": 88.0,
            "trapped_persons": 2,
            "environmental_conditions": {},
            "required_resource_types": ["fire_unit"],
        },
    ]
    # Only ONE boat available (no fire units available; fire unit is in maintenance!)
    resources = [
        {
            "id": "BOAT-1",
            "name": "Boat 1",
            "category": "ndrf_boat",
            "lat": 12.87,
            "lng": 74.84,
            "status": "AVAILABLE",
            "maintenance_status": "NONE",
            "rescue_capacity": 10,
            "speed_kmh": 35,
            "equipment_readiness_pct": 95,
            "fuel_battery_pct": 90,
        },
        {
            "id": "FIRE-MAINT",
            "name": "Fire Tender Maint",
            "category": "fire_unit",
            "lat": 12.92,
            "lng": 74.82,
            "status": "MAINTENANCE",
            "maintenance_status": "IN_MAINTENANCE",
            "rescue_capacity": 6,
            "speed_kmh": 50,
            "equipment_readiness_pct": 40,
            "fuel_battery_pct": 90,
        },
    ]

    result = solve_hungarian_optimization(incidents, resources)
    assert len(result["recommended_assignments"]) == 1
    assert result["recommended_assignments"][0]["incident_id"] == "INC-FLOOD"
    assert result["recommended_assignments"][0]["resource_id"] == "BOAT-1"

    assert len(result["unassigned_incidents"]) == 1
    assert result["unassigned_incidents"][0]["incident_id"] == "INC-FIRE-2"


def test_networkx_routing_flood_and_opencv_vision(client_and_db, tmp_path: Path):
    client, _ = client_and_db
    ops_token = _login(client, "ops", "Ops@ResQ2026")
    headers = {"Authorization": f"Bearer {ops_token}"}

    # NetworkX routing avoids NH-66 submerged edge
    route = compute_network_route(
        start_coords=(12.8860, 74.8630),
        dest_coords=(12.8465, 74.8624),
        hazard_zones=[
            {
                "name": "NH-66 Flood",
                "hazard_type": "flooded_road",
                "coordinates": [[12.8685, 74.8655], [12.8575, 74.8640]],
                "risk_level": "impassable",
                "severity": 95,
                "data_source": "SIMULATED",
                "is_active": True,
            }
        ],
        vehicle_category="ambulance",
        current_flood_level_m=1.8,
    )
    assert route["primary_blocked"] is True
    assert route["safety_verified"] is False
    assert len(route["waypoints"]) >= 3

    # Flood API separates data sources
    flood_res = client.get("/api/v1/flood/readings", headers=headers)
    assert flood_res.status_code == 200
    f_json = flood_res.json()
    assert len(f_json["historical"]) >= 1
    assert len(f_json["simulated"]) >= 1
    assert "Netravati Bridge Gauge N-01" in f_json["forecasts_by_station"]

    # Deterministic OpenCV analysis on a real generated test image
    img_arr = np.zeros((120, 160, 3), dtype=np.uint8)
    img_arr[:, :, 0] = 180  # Blue channel dominant (BGR) -> water-like hue
    img_path = tmp_path / "sample_flood.png"
    Image.fromarray(img_arr[:, :, ::-1]).save(img_path)

    cv_out = analyze_disaster_image(str(img_path))
    assert cv_out["image_dimensions"] == {"width": 160, "height": 120}
    assert cv_out["water_coverage_ratio_pct"] > 80.0
    assert cv_out["model_accuracy_claim"] is None

    # Upload via FastAPI endpoint
    with open(img_path, "rb") as fh:
        up_res = client.post(
            "/api/v1/incidents/analyze-image",
            headers=headers,
            files={"file": ("sample_flood.png", fh, "image/png")},
        )
    assert up_res.status_code == 200
    assert up_res.json()["analysis"]["water_coverage_ratio_pct"] > 80.0


def test_multimodal_gis_routing_and_api_compatibility(client_and_db):
    client, _ = client_and_db
    ops_token = _login(client, "ops", "Ops@ResQ2026")
    headers = {"Authorization": f"Bearer {ops_token}"}

    expected_keys = {
        "route_status",
        "primary_blocked",
        "waypoints",
        "road_segments",
        "blocked_segments",
        "caution_notes",
        "safe_distance_km",
        "safe_eta_mins",
        "algorithm",
        "data_provenance",
        "safety_verified",
        "safety_disclaimer",
        "route_mode",
        "route_segments",
    }

    # 1. Ground ambulance routing via API (passable elevated/dry corridor)
    amb_res = client.post(
        "/api/v1/gis/route-analysis",
        headers=headers,
        json={
            "start_lat": 12.8820,
            "start_lng": 74.8510,
            "dest_lat": 12.8682,
            "dest_lng": 74.8385,
            "vehicle_category": "ambulance",
            "flood_level_override_m": 0.4,
        },
    )
    assert amb_res.status_code == 200
    amb_json = amb_res.json()
    assert expected_keys.issubset(amb_json.keys())
    assert amb_json["route_mode"] == "GROUND"
    assert amb_json["route_status"] in {"GRAPH_OPTIMAL_ROUTE", "BYPASS_COMPUTED"}
    assert len(amb_json["road_segments"]) >= 1
    assert len(amb_json["route_segments"]) == len(amb_json["road_segments"])

    # 2. Water rescue boat (`ndrf_boat`) must NOT use road graph and is SIMULATED & UNVERIFIED
    boat_res = client.post(
        "/api/v1/gis/route-analysis",
        headers=headers,
        json={
            "start_lat": 12.9310,
            "start_lng": 74.8120,
            "dest_lat": 12.8465,
            "dest_lng": 74.8624,
            "vehicle_category": "ndrf_boat",
            "flood_level_override_m": 1.8,
        },
    )
    assert boat_res.status_code == 200
    boat_json = boat_res.json()
    assert expected_keys.issubset(boat_json.keys())
    assert boat_json["route_mode"] == "WATER_SIMULATED"
    assert boat_json["route_status"] == "SIMULATED_WATER_CORRIDOR"
    assert boat_json["road_segments"] == []
    assert boat_json["safety_verified"] is False
    assert "SIMULATED" in boat_json["safety_disclaimer"]
    assert "SIMULATED_MARINE_CORRIDOR" in boat_json["data_provenance"]
    assert len(boat_json["waypoints"]) == 2

    # Dry inland target for boat -> WATER_ROUTE_UNAVAILABLE (no pretending route is safe)
    boat_dry = compute_network_route(
        start_coords=(12.9310, 74.8120),
        dest_coords=(12.9056, 74.9124),
        hazard_zones=[],
        vehicle_category="ndrf_boat",
        current_flood_level_m=0.0,
    )
    assert boat_dry["route_mode"] == "WATER_SIMULATED"
    assert boat_dry["route_status"] == "WATER_ROUTE_UNAVAILABLE"
    assert boat_dry["waypoints"] == []
    assert boat_dry["safe_eta_mins"] is None
    assert boat_dry["safety_verified"] is False

    # 3. Aerial UAV (`uav_recon`) must NOT use road graph and is SIMULATED & UNVERIFIED
    uav_res = client.post(
        "/api/v1/gis/route-analysis",
        headers=headers,
        json={
            "start_lat": 12.8820,
            "start_lng": 74.8510,
            "dest_lat": 12.9512,
            "dest_lng": 74.8021,
            "vehicle_category": "uav_recon",
            "flood_level_override_m": 1.8,
        },
    )
    assert uav_res.status_code == 200
    uav_json = uav_res.json()
    assert expected_keys.issubset(uav_json.keys())
    assert uav_json["route_mode"] == "AERIAL_SIMULATED"
    assert uav_json["route_status"] == "SIMULATED_AERIAL_CORRIDOR"
    assert uav_json["road_segments"] == []
    assert uav_json["safety_verified"] is False
    assert "SIMULATED" in uav_json["safety_disclaimer"]
    assert "SIMULATED_AERIAL_VECTOR" in uav_json["data_provenance"]

    # Out-of-range UAV (> 40km) -> AERIAL_ROUTE_UNAVAILABLE
    uav_far = compute_network_route(
        start_coords=(12.8820, 74.8510),
        dest_coords=(13.5000, 75.5000),
        hazard_zones=[],
        vehicle_category="uav_recon",
    )
    assert uav_far["route_status"] == "AERIAL_ROUTE_UNAVAILABLE"
    assert uav_far["waypoints"] == []
    assert uav_far["safe_eta_mins"] is None

    # 4. Blocked ground route behavior -> NO_PASSABLE_GROUND_ROUTE with NO direct-line waypoints
    blocked_ground = compute_network_route(
        start_coords=(12.8860, 74.8630),
        dest_coords=(12.8465, 74.8624),
        hazard_zones=[
            {
                "name": "Morgan Gate Bridge Blockade",
                "hazard_type": "bridge_collapse",
                "coordinates": [[12.8650, 74.8420], [12.8465, 74.8624]],
                "risk_level": "impassable",
                "severity": 95,
                "data_source": "MANUAL_FIELD_REPORT",
                "is_active": True,
            }
        ],
        vehicle_category="ambulance",
        current_flood_level_m=1.8,  # floods low-lying NH-66 Jeppinamogaru & Ullal edges
    )
    assert blocked_ground["route_mode"] == "GROUND"
    assert blocked_ground["route_status"] == "NO_PASSABLE_GROUND_ROUTE"
    assert blocked_ground["primary_blocked"] is True
    assert blocked_ground["waypoints"] == []
    assert blocked_ground["safe_eta_mins"] is None
    assert blocked_ground["safety_verified"] is False

    # 5. Missing or invalid route inputs rejected cleanly
    missing_res = client.post(
        "/api/v1/gis/route-analysis",
        headers=headers,
        json={"start_lat": 12.88, "start_lng": 74.85},
    )
    assert missing_res.status_code == 422

    bad_cat_res = client.post(
        "/api/v1/gis/route-analysis",
        headers=headers,
        json={
            "start_lat": 12.88,
            "start_lng": 74.85,
            "dest_lat": 12.85,
            "dest_lng": 74.86,
            "vehicle_category": "submarine",
        },
    )
    assert bad_cat_res.status_code == 422

    bad_coords_direct = compute_network_route(
        start_coords=(999.0, 74.85),
        dest_coords=(12.85, 74.86),
        hazard_zones=[],
        vehicle_category="ambulance",
    )
    assert bad_coords_direct["route_status"] == "INVALID_COORDINATES"
    assert bad_coords_direct["waypoints"] == []
    assert bad_coords_direct["safety_verified"] is False


def test_route_analysis_request_validation():
    from pydantic import ValidationError
    from backend.schemas.schemas import RouteAnalysisRequest

    # Default vehicle_category is ambulance
    req_default = RouteAnalysisRequest(
        start_lat=12.88,
        start_lng=74.85,
        dest_lat=12.85,
        dest_lng=74.86,
    )
    assert req_default.vehicle_category == "ambulance"

    # All 8 supported categories accepted
    valid_categories = [
        "ambulance",
        "fire_unit",
        "heavy_extrication",
        "sdrf_ndrf",
        "sar_team",
        "usar",
        "ndrf_boat",
        "uav_recon",
    ]
    for cat in valid_categories:
        r = RouteAnalysisRequest(
            start_lat=12.88,
            start_lng=74.85,
            dest_lat=12.85,
            dest_lng=74.86,
            vehicle_category=cat,
        )
        assert r.vehicle_category == cat

    # Unsupported categories rejected (including trailing newline)
    for bad_cat in ["submarine", "helicopter", "", "ambulance\n"]:
        with pytest.raises(ValidationError):
            RouteAnalysisRequest(
                start_lat=12.88,
                start_lng=74.85,
                dest_lat=12.85,
                dest_lng=74.86,
                vehicle_category=bad_cat,
            )

    # NaN and infinite values rejected on all four coordinate fields
    for field in ["start_lat", "start_lng", "dest_lat", "dest_lng"]:
        for bad_val in [float("nan"), float("inf"), float("-inf")]:
            kwargs = {
                "start_lat": 12.88,
                "start_lng": 74.85,
                "dest_lat": 12.85,
                "dest_lng": 74.86,
                field: bad_val,
            }
            with pytest.raises(ValidationError):
                RouteAnalysisRequest(**kwargs)



