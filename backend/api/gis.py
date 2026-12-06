"""
Tactical GIS & Hazard-Aware Route Optimization Endpoints.
"""

import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.algorithms import compute_network_route
from backend.core.security import Role, get_current_user, require_roles
from backend.database.session import get_db
from backend.models.domain import FloodReading, Incident, RescueResource, RoadHazard, Station, User
from backend.schemas.schemas import HazardCreateRequest, RouteAnalysisRequest
from backend.services.audit import log_audit_event

router = APIRouter(prefix="/api/v1/gis", tags=["GIS & Routing"])


@router.get("/overview")
def get_gis_overview(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    incidents = db.query(Incident).all()
    resources = db.query(RescueResource).all()
    stations = db.query(Station).all()
    hazards = db.query(RoadHazard).all()
    return {
        "incidents": [
            {
                "id": i.id,
                "title": i.title,
                "category": i.category,
                "lat": i.lat,
                "lng": i.lng,
                "priority": i.priority,
                "status": i.status,
                "severity": i.severity,
                "trapped_persons": i.trapped_persons,
                "sector": i.sector,
                "address": i.address,
            }
            for i in incidents
        ],
        "resources": [
            {
                "id": r.id,
                "name": r.name,
                "category": r.category,
                "lat": r.lat,
                "lng": r.lng,
                "status": r.status,
                "fuel_battery_pct": r.fuel_battery_pct,
                "current_incident_id": r.current_incident_id,
            }
            for r in resources
        ],
        "stations": [
            {
                "id": s.id,
                "name": s.name,
                "station_type": s.station_type,
                "lat": s.lat,
                "lng": s.lng,
                "sector": s.sector,
            }
            for s in stations
        ],
        "hazards": [
            {
                "id": h.id,
                "name": h.name,
                "hazard_type": h.hazard_type,
                "coordinates": h.coordinates,
                "risk_level": h.risk_level,
                "severity": h.severity,
                "data_source": h.data_source,
                "is_active": h.is_active,
            }
            for h in hazards
        ],
    }


@router.post("/hazards", status_code=status.HTTP_201_CREATED)
def create_hazard(
    payload: HazardCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(Role.SYSTEM_ADMIN, Role.INCIDENT_COMMANDER, Role.OPERATIONS_OFFICER, Role.FIELD_RESPONDER)
    ),
):
    haz = RoadHazard(
        id=f"HAZ-{uuid.uuid4().hex[:6].upper()}",
        name=payload.name,
        hazard_type=payload.hazard_type,
        coordinates=payload.coordinates,
        risk_level=payload.risk_level,
        severity=payload.severity,
        data_source=payload.data_source,
        is_active=True,
    )
    db.add(haz)
    log_audit_event(
        db,
        event_type="HAZARD_REPORTED",
        entity_type="HAZARD",
        entity_id=haz.id,
        actor_id=current_user.id,
        actor_username=current_user.username,
        actor_role=current_user.role,
        summary=f"Logged road hazard '{haz.name}' ({haz.risk_level}, source={haz.data_source}).",
    )
    db.commit()
    db.refresh(haz)
    return haz


@router.patch("/hazards/{hazard_id}/toggle")
def toggle_hazard(
    hazard_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(Role.SYSTEM_ADMIN, Role.INCIDENT_COMMANDER, Role.OPERATIONS_OFFICER)),
):
    haz = db.query(RoadHazard).filter(RoadHazard.id == hazard_id).first()
    if not haz:
        raise HTTPException(status_code=404, detail="Hazard not found.")
    haz.is_active = not haz.is_active
    db.commit()
    return {"id": haz.id, "is_active": haz.is_active}


@router.post("/route-analysis")
def route_analysis(
    payload: RouteAnalysisRequest,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    hazards = db.query(RoadHazard).filter(RoadHazard.is_active.is_(True)).all()
    hazard_dicts = [
        {
            "id": h.id,
            "name": h.name,
            "hazard_type": h.hazard_type,
            "coordinates": h.coordinates,
            "risk_level": h.risk_level,
            "severity": h.severity,
            "data_source": h.data_source,
            "is_active": h.is_active,
        }
        for h in hazards
    ]

    flood_lvl = payload.flood_level_override_m
    if flood_lvl is None:
        latest_flood = (
            db.query(FloodReading)
            .filter(FloodReading.source_type.in_(["LIVE_SENSOR", "SIMULATED"]))
            .order_by(FloodReading.recorded_at.desc())
            .first()
        )
        flood_lvl = float(latest_flood.water_level_m) if latest_flood else 0.0

    return compute_network_route(
        start_coords=(payload.start_lat, payload.start_lng),
        dest_coords=(payload.dest_lat, payload.dest_lng),
        hazard_zones=hazard_dicts,
        vehicle_category=payload.vehicle_category,
        current_flood_level_m=flood_lvl,
    )

