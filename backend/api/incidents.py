"""
Incident Management Lifecycle Endpoints.
Enforces state transitions, computes explainable triage scores, releases ONLY
resources assigned to the resolved incident, and processes uploaded imagery via OpenCV.
"""

import datetime
import uuid
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session, joinedload

from backend.algorithms import analyze_disaster_image, evaluate_incident_triage
from backend.core.config import settings
from backend.core.security import Role, get_current_user, require_roles
from backend.database.session import get_db
from backend.models.domain import (
    Incident,
    IncidentHistory,
    RescueResource,
    ResourceAssignment,
    User,
)
from backend.models.lifecycle import validate_incident_transition
from backend.schemas.schemas import (
    AssignmentSummaryOut,
    IncidentCreateRequest,
    IncidentOut,
    IncidentStatusUpdateRequest,
)
from backend.services.audit import log_audit_event
from backend.services.ws_manager import ws_manager

router = APIRouter(prefix="/api/v1/incidents", tags=["Incidents"])

WRITE_ROLES = (
    Role.SYSTEM_ADMIN,
    Role.INCIDENT_COMMANDER,
    Role.OPERATIONS_OFFICER,
    Role.FIELD_RESPONDER,
    Role.MEDICAL_OFFICER,
)


def _serialize_incident(inc: Incident) -> IncidentOut:
    assignments_out = []
    for asn in inc.assignments:
        res_name = asn.resource.name if asn.resource else None
        res_cat = asn.resource.category if asn.resource else None
        assignments_out.append(
            AssignmentSummaryOut(
                id=asn.id,
                incident_id=asn.incident_id,
                resource_id=asn.resource_id,
                resource_name=res_name,
                resource_category=res_cat,
                status=asn.status,
                cost_score=asn.cost_score,
                distance_km=asn.distance_km,
                estimated_eta_mins=asn.estimated_eta_mins,
                selection_reasons=asn.selection_reasons or [],
                proposed_by=asn.proposed_by,
                approved_by_name=asn.approved_by_name,
                commander_notes=asn.commander_notes,
                audit_signature=asn.audit_signature,
                created_at=asn.created_at,
                approved_at=asn.approved_at,
                released_at=asn.released_at,
            )
        )
    out = IncidentOut.model_validate(inc)
    out.assignments = assignments_out
    return out


@router.get("", response_model=List[IncidentOut])
def list_incidents(
    status_filter: Optional[str] = Query(None, alias="status"),
    priority: Optional[str] = None,
    category: Optional[str] = None,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    q = db.query(Incident).options(
        joinedload(Incident.history),
        joinedload(Incident.assignments).joinedload(ResourceAssignment.resource),
    )
    if status_filter:
        q = q.filter(Incident.status == status_filter.upper())
    if priority:
        q = q.filter(Incident.priority == priority.upper())
    if category:
        q = q.filter(Incident.category == category.lower())

    incidents = q.order_by(Incident.urgency_score.desc(), Incident.created_at.desc()).all()
    return [_serialize_incident(inc) for inc in incidents]


@router.get("/{incident_id}", response_model=IncidentOut)
def get_incident(
    incident_id: str,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    inc = (
        db.query(Incident)
        .options(
            joinedload(Incident.history),
            joinedload(Incident.assignments).joinedload(ResourceAssignment.resource),
        )
        .filter(Incident.id == incident_id)
        .first()
    )
    if not inc:
        raise HTTPException(status_code=404, detail=f"Incident '{incident_id}' not found.")
    return _serialize_incident(inc)


@router.post("", response_model=IncidentOut, status_code=status.HTTP_201_CREATED)
async def create_incident(
    payload: IncidentCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*WRITE_ROLES)),
):
    env_dict = payload.environmental_conditions.model_dump()
    triage = evaluate_incident_triage(
        category=payload.category,
        reported_severity=payload.reported_severity,
        affected_persons=payload.affected_persons,
        trapped_persons=payload.trapped_persons,
        environmental_conditions=env_dict,
        access_window_hours=payload.access_window_hours,
    )

    inc_id = f"INC-{uuid.uuid4().hex[:6].upper()}"
    now = datetime.datetime.now(datetime.timezone.utc)

    inc = Incident(
        id=inc_id,
        title=payload.title,
        category=payload.category,
        description=payload.description,
        lat=payload.lat,
        lng=payload.lng,
        address=payload.address,
        sector=payload.sector,
        severity=triage["severity"],
        vulnerability_score=triage["vulnerability_score"],
        escalation_factor=triage["escalation_factor"],
        risk_score=triage["risk_score"],
        urgency_score=triage["urgency_score"],
        priority=triage["priority"],
        status="PRIORITIZED",
        affected_persons=payload.affected_persons,
        injured_persons=payload.injured_persons,
        trapped_persons=payload.trapped_persons,
        rescued_persons=0,
        environmental_conditions=env_dict,
        required_resource_types=triage["required_resource_types"],
        triage_reasons=triage["reasons"],
        recommended_actions=triage["recommended_actions"],
        image_url=payload.image_url,
        is_simulated=payload.is_simulated,
        reported_by_id=current_user.id,
        created_at=now,
        updated_at=now,
    )
    db.add(inc)
    db.flush()

    db.add_all([
        IncidentHistory(
            incident_id=inc_id,
            from_status=None,
            to_status="REPORTED",
            actor_id=current_user.id,
            actor_name=current_user.full_name,
            note="Incident logged via EOC intake.",
            created_at=now,
        ),
        IncidentHistory(
            incident_id=inc_id,
            from_status="REPORTED",
            to_status="PRIORITIZED",
            actor_id=current_user.id,
            actor_name=current_user.full_name,
            note=f"Deterministic triage scored Risk={triage['risk_score']}, Priority={triage['priority']}.",
            created_at=now,
        ),
    ])

    log_audit_event(
        db,
        event_type="INCIDENT_CREATED",
        entity_type="INCIDENT",
        entity_id=inc_id,
        actor_id=current_user.id,
        actor_username=current_user.username,
        actor_role=current_user.role,
        summary=f"Created {triage['priority']} {payload.category} incident '{payload.title}'.",
        details={"risk_score": triage["risk_score"], "trapped_persons": payload.trapped_persons},
    )
    db.commit()
    db.refresh(inc)

    await ws_manager.broadcast("incident_created", {"id": inc_id, "priority": inc.priority, "title": inc.title})
    return _serialize_incident(inc)


@router.post("/{incident_id}/status", response_model=IncidentOut)
async def transition_incident_status(
    incident_id: str,
    payload: IncidentStatusUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*WRITE_ROLES)),
):
    inc = (
        db.query(Incident)
        .options(
            joinedload(Incident.history),
            joinedload(Incident.assignments).joinedload(ResourceAssignment.resource),
        )
        .filter(Incident.id == incident_id)
        .first()
    )
    if not inc:
        raise HTTPException(status_code=404, detail=f"Incident '{incident_id}' not found.")

    target = payload.status.upper()
    if not validate_incident_transition(inc.status, target):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid lifecycle transition from '{inc.status}' to '{target}'.",
        )

    now = datetime.datetime.now(datetime.timezone.utc)
    prev_status = inc.status
    inc.status = target
    inc.updated_at = now
    if payload.rescued_delta > 0:
        inc.rescued_persons += payload.rescued_delta

    released_units: List[str] = []

    # Consistency rule: resolving/closing an incident releases ONLY resources assigned to THIS incident
    if target in {"RESOLVED", "CLOSED"}:
        if target == "RESOLVED" and inc.trapped_persons > 0:
            inc.rescued_persons = max(inc.rescued_persons, inc.trapped_persons)
            inc.trapped_persons = 0

        active_assignments = (
            db.query(ResourceAssignment)
            .filter(
                ResourceAssignment.incident_id == inc.id,
                ResourceAssignment.status.in_(["PROPOSED", "APPROVED", "ACTIVE"]),
            )
            .all()
        )
        for asn in active_assignments:
            if asn.status in {"APPROVED", "ACTIVE"}:
                asn.status = "RELEASED"
                asn.released_at = now
                res = db.query(RescueResource).filter(RescueResource.id == asn.resource_id).first()
                if res and res.current_incident_id == inc.id:
                    res.status = "AVAILABLE"
                    res.current_incident_id = None
                    res.updated_at = now
                    released_units.append(res.id)
            else:
                asn.status = "CANCELLED"
                asn.released_at = now

    elif target in {"EN_ROUTE", "ON_SCENE"}:
        # Synchronize assigned active units to match field progress
        active_assignments = (
            db.query(ResourceAssignment)
            .filter(
                ResourceAssignment.incident_id == inc.id,
                ResourceAssignment.status.in_(["APPROVED", "ACTIVE"]),
            )
            .all()
        )
        for asn in active_assignments:
            res = db.query(RescueResource).filter(RescueResource.id == asn.resource_id).first()
            if res and res.current_incident_id == inc.id:
                res.status = target
                res.updated_at = now

    db.add(
        IncidentHistory(
            incident_id=inc.id,
            from_status=prev_status,
            to_status=target,
            actor_id=current_user.id,
            actor_name=current_user.full_name,
            note=payload.note or f"Status transitioned from {prev_status} to {target}.",
            created_at=now,
        )
    )

    log_audit_event(
        db,
        event_type="INCIDENT_STATUS_UPDATED",
        entity_type="INCIDENT",
        entity_id=inc.id,
        actor_id=current_user.id,
        actor_username=current_user.username,
        actor_role=current_user.role,
        summary=f"Incident {inc.id} transitioned {prev_status} -> {target}.",
        details={"released_units": released_units, "note": payload.note},
    )
    db.commit()
    db.refresh(inc)

    await ws_manager.broadcast("incident_updated", {"id": inc.id, "status": target, "released_units": released_units})
    return _serialize_incident(inc)


@router.post("/analyze-image")
async def analyze_uploaded_image(
    file: UploadFile = File(...),
    _user: User = Depends(require_roles(*WRITE_ROLES)),
):
    """
    Accepts an uploaded disaster or UAV image and runs deterministic OpenCV feature analysis.
    """
    allowed_exts = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
    ext = Path(file.filename or "upload.jpg").suffix.lower()
    if ext not in allowed_exts:
        raise HTTPException(status_code=400, detail=f"Unsupported file format '{ext}'. Allowed: {sorted(allowed_exts)}")

    upload_dir = Path(settings.UPLOAD_DIR)
    upload_dir.mkdir(parents=True, exist_ok=True)
    saved_name = f"img_{uuid.uuid4().hex[:10]}{ext}"
    saved_path = upload_dir / saved_name

    content = await file.read()
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Image exceeds 10MB upload limit.")

    saved_path.write_bytes(content)
    try:
        analysis = analyze_disaster_image(str(saved_path))
    except ValueError as exc:
        saved_path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {"filename": saved_name, "analysis": analysis}

