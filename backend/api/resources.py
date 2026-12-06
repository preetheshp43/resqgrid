"""
Emergency Resource Fleet & Station Inventory Endpoints.
Enforces valid status transitions and protects assigned units from conflicting updates.
"""

import datetime
import uuid
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, joinedload

from backend.core.security import Role, get_current_user, require_roles
from backend.database.session import get_db
from backend.models.domain import RescueResource, Station, User
from backend.models.lifecycle import validate_resource_transition
from backend.schemas.schemas import ResourceCreateRequest, ResourceOut, ResourceUpdateRequest
from backend.services.audit import log_audit_event
from backend.services.ws_manager import ws_manager

router = APIRouter(prefix="/api/v1", tags=["Resources & Stations"])

FLEET_WRITE_ROLES = (
    Role.SYSTEM_ADMIN,
    Role.INCIDENT_COMMANDER,
    Role.OPERATIONS_OFFICER,
)


def _serialize_resource(res: RescueResource) -> ResourceOut:
    out = ResourceOut.model_validate(res)
    out.station_name = res.station.name if res.station else None
    return out


@router.get("/stations")
def list_stations(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    return db.query(Station).order_by(Station.name).all()


@router.get("/resources", response_model=List[ResourceOut])
def list_resources(
    status_filter: Optional[str] = Query(None, alias="status"),
    category: Optional[str] = None,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    q = db.query(RescueResource).options(joinedload(RescueResource.station))
    if status_filter:
        q = q.filter(RescueResource.status == status_filter.upper())
    if category:
        q = q.filter(RescueResource.category == category.lower())
    resources = q.order_by(RescueResource.id).all()
    return [_serialize_resource(r) for r in resources]


@router.post("/resources", response_model=ResourceOut, status_code=status.HTTP_201_CREATED)
async def create_resource(
    payload: ResourceCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*FLEET_WRITE_ROLES)),
):
    station = db.query(Station).filter(Station.id == payload.station_id).first()
    if not station:
        raise HTTPException(status_code=404, detail=f"Station '{payload.station_id}' not found.")

    res_id = payload.id or f"RES-{uuid.uuid4().hex[:6].upper()}"
    if db.query(RescueResource).filter(RescueResource.id == res_id).first():
        raise HTTPException(status_code=409, detail=f"Resource ID '{res_id}' already exists.")

    res = RescueResource(
        id=res_id,
        name=payload.name,
        category=payload.category,
        station_id=payload.station_id,
        lat=payload.lat,
        lng=payload.lng,
        crew_size=payload.crew_size,
        rescue_capacity=payload.rescue_capacity,
        speed_kmh=payload.speed_kmh,
        equipment=payload.equipment,
        equipment_condition=payload.equipment_condition,
        equipment_readiness_pct=payload.equipment_readiness_pct,
        fuel_battery_pct=payload.fuel_battery_pct,
        status="AVAILABLE",
        maintenance_status="NONE",
    )
    db.add(res)
    log_audit_event(
        db,
        event_type="RESOURCE_CREATED",
        entity_type="RESOURCE",
        entity_id=res_id,
        actor_id=current_user.id,
        actor_username=current_user.username,
        actor_role=current_user.role,
        summary=f"Registered rescue asset {res.name} ({res.category}).",
    )
    db.commit()
    db.refresh(res)
    await ws_manager.broadcast("resource_updated", {"id": res.id, "status": res.status})
    return _serialize_resource(res)


@router.patch("/resources/{resource_id}", response_model=ResourceOut)
async def update_resource(
    resource_id: str,
    payload: ResourceUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*FLEET_WRITE_ROLES, Role.FIELD_RESPONDER)),
):
    res = (
        db.query(RescueResource)
        .options(joinedload(RescueResource.station))
        .filter(RescueResource.id == resource_id)
        .first()
    )
    if not res:
        raise HTTPException(status_code=404, detail=f"Resource '{resource_id}' not found.")

    if payload.status:
        target = payload.status.upper()
        if not validate_resource_transition(res.status, target):
            raise HTTPException(
                status_code=400,
                detail=f"Invalid resource status transition '{res.status}' -> '{target}'.",
            )
        if res.current_incident_id and target in {"AVAILABLE", "MAINTENANCE"}:
            raise HTTPException(
                status_code=409,
                detail=f"Resource '{res.id}' is actively assigned to '{res.current_incident_id}'. Release or resolve the incident first.",
            )
        res.status = target

    if payload.equipment_condition is not None:
        res.equipment_condition = payload.equipment_condition
    if payload.equipment_readiness_pct is not None:
        res.equipment_readiness_pct = payload.equipment_readiness_pct
    if payload.fuel_battery_pct is not None:
        res.fuel_battery_pct = payload.fuel_battery_pct
    if payload.maintenance_status is not None:
        if payload.maintenance_status == "IN_MAINTENANCE" and res.current_incident_id:
            raise HTTPException(status_code=409, detail="Cannot enter maintenance while assigned to an incident.")
        res.maintenance_status = payload.maintenance_status
        if payload.maintenance_status == "IN_MAINTENANCE":
            res.status = "MAINTENANCE"
        elif payload.maintenance_status == "NONE" and res.status == "MAINTENANCE":
            res.status = "AVAILABLE"

    res.updated_at = datetime.datetime.now(datetime.timezone.utc)
    log_audit_event(
        db,
        event_type="RESOURCE_UPDATED",
        entity_type="RESOURCE",
        entity_id=res.id,
        actor_id=current_user.id,
        actor_username=current_user.username,
        actor_role=current_user.role,
        summary=f"Updated resource {res.id} (status={res.status}, fuel={res.fuel_battery_pct}%).",
    )
    db.commit()
    db.refresh(res)
    await ws_manager.broadcast("resource_updated", {"id": res.id, "status": res.status})
    return _serialize_resource(res)

