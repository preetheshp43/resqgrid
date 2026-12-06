"""
Resource Optimization & Commander Dispatch Approval Endpoints.
Prevents double allocation transactionally and via database partial unique index.
"""

import datetime
import uuid
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from backend.algorithms import solve_hungarian_optimization
from backend.algorithms.optimization import _check_compatibility_and_cost
from backend.core.security import Role, compute_audit_sha256, get_current_user, require_roles
from backend.database.session import get_db
from backend.models.domain import (
    Incident,
    IncidentHistory,
    RescueResource,
    ResourceAssignment,
    User,
)
from backend.schemas.schemas import (
    AssignmentDecisionRequest,
    AssignmentSummaryOut,
    ManualAssignRequest,
)
from backend.services.audit import log_audit_event
from backend.services.ws_manager import ws_manager

router = APIRouter(prefix="/api/v1/optimization", tags=["Optimization & Dispatch"])

OPTIMIZE_ROLES = (Role.SYSTEM_ADMIN, Role.INCIDENT_COMMANDER, Role.OPERATIONS_OFFICER)
COMMAND_APPROVAL_ROLES = (Role.SYSTEM_ADMIN, Role.INCIDENT_COMMANDER)


def _serialize_assignment(asn: ResourceAssignment) -> AssignmentSummaryOut:
    return AssignmentSummaryOut(
        id=asn.id,
        incident_id=asn.incident_id,
        resource_id=asn.resource_id,
        resource_name=asn.resource.name if asn.resource else None,
        resource_category=asn.resource.category if asn.resource else None,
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


@router.get("/assignments", response_model=List[AssignmentSummaryOut])
def list_assignments(
    status_filter: Optional[str] = Query(None, alias="status"),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    q = db.query(ResourceAssignment).options(joinedload(ResourceAssignment.resource))
    if status_filter:
        q = q.filter(ResourceAssignment.status == status_filter.upper())
    rows = q.order_by(ResourceAssignment.created_at.desc()).all()
    return [_serialize_assignment(r) for r in rows]


@router.post("/run")
async def run_optimization(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*OPTIMIZE_ROLES)),
):
    """
    Executes Kuhn-Munkres Hungarian optimization across open incidents that do not
    already have active/approved assignments, persisting PROPOSED recommendations.
    """
    # Cancel stale unapproved proposals before generating fresh global match
    db.query(ResourceAssignment).filter(ResourceAssignment.status == "PROPOSED").update(
        {"status": "CANCELLED", "released_at": datetime.datetime.now(datetime.timezone.utc)}
    )
    db.flush()

    active_assignments = (
        db.query(ResourceAssignment)
        .filter(ResourceAssignment.status.in_(["APPROVED", "ACTIVE"]))
        .all()
    )
    already_assigned_res = {a.resource_id for a in active_assignments}
    already_covered_inc = {a.incident_id for a in active_assignments}

    incidents = (
        db.query(Incident)
        .filter(~Incident.status.in_(["RESOLVED", "CLOSED"]))
        .all()
    )
    # Focus optimization on incidents awaiting resource allocation (or unassigned)
    unassigned_incidents = [i for i in incidents if i.id not in already_covered_inc]

    resources = db.query(RescueResource).all()

    inc_dicts = [
        {
            "id": i.id,
            "title": i.title,
            "category": i.category,
            "lat": i.lat,
            "lng": i.lng,
            "priority": i.priority,
            "status": i.status,
            "severity": i.severity,
            "urgency_score": i.urgency_score,
            "trapped_persons": i.trapped_persons,
            "environmental_conditions": i.environmental_conditions,
            "required_resource_types": i.required_resource_types,
        }
        for i in unassigned_incidents
    ]
    res_dicts = [
        {
            "id": r.id,
            "name": r.name,
            "category": r.category,
            "lat": r.lat,
            "lng": r.lng,
            "status": r.status,
            "maintenance_status": r.maintenance_status,
            "rescue_capacity": r.rescue_capacity,
            "speed_kmh": r.speed_kmh,
            "equipment_readiness_pct": r.equipment_readiness_pct,
            "fuel_battery_pct": r.fuel_battery_pct,
            "current_incident_id": r.current_incident_id,
        }
        for r in resources
    ]

    result = solve_hungarian_optimization(
        incidents=inc_dicts,
        resources=res_dicts,
        already_assigned_resource_ids=already_assigned_res,
    )

    persisted_proposals = []
    for rec in result["recommended_assignments"]:
        asn = ResourceAssignment(
            id=f"ASN-{uuid.uuid4().hex[:6].upper()}",
            incident_id=rec["incident_id"],
            resource_id=rec["resource_id"],
            status="PROPOSED",
            cost_score=rec["cost_score"],
            distance_km=rec["distance_km"],
            estimated_eta_mins=rec["estimated_eta_mins"],
            selection_reasons=rec["selection_reasons"],
            proposed_by=f"HungarianOptimizer ({current_user.username})",
        )
        db.add(asn)
        persisted_proposals.append({**rec, "assignment_id": asn.id, "status": "PROPOSED"})

    log_audit_event(
        db,
        event_type="OPTIMIZATION_EXECUTED",
        entity_type="OPTIMIZATION",
        entity_id="GLOBAL_SOLVER",
        actor_id=current_user.id,
        actor_username=current_user.username,
        actor_role=current_user.role,
        summary=result["summary"],
        details={
            "proposed_count": len(persisted_proposals),
            "unassigned_count": len(result["unassigned_incidents"]),
        },
    )
    db.commit()

    await ws_manager.broadcast("optimization_complete", {"proposed": len(persisted_proposals)})
    return {
        "algorithm": result["algorithm"],
        "summary": result["summary"],
        "available_pool_count": result["available_pool_count"],
        "recommended_assignments": persisted_proposals,
        "unassigned_incidents": result["unassigned_incidents"],
    }


@router.post("/assign", response_model=AssignmentSummaryOut, status_code=status.HTTP_201_CREATED)
async def propose_manual_assignment(
    payload: ManualAssignRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*OPTIMIZE_ROLES)),
):
    """Create a validated manual assignment proposal (requires commander approval)."""
    inc = db.query(Incident).filter(Incident.id == payload.incident_id).first()
    if not inc:
        raise HTTPException(status_code=404, detail=f"Incident '{payload.incident_id}' not found.")
    if inc.status in {"RESOLVED", "CLOSED"}:
        raise HTTPException(status_code=400, detail=f"Incident '{inc.id}' is already {inc.status}.")

    res = db.query(RescueResource).filter(RescueResource.id == payload.resource_id).first()
    if not res:
        raise HTTPException(status_code=404, detail=f"Resource '{payload.resource_id}' not found.")

    feasible, cost, dist_km, eta_mins, reasons = _check_compatibility_and_cost(
        {
            "category": inc.category,
            "lat": inc.lat,
            "lng": inc.lng,
            "priority": inc.priority,
            "trapped_persons": inc.trapped_persons,
            "environmental_conditions": inc.environmental_conditions,
            "required_resource_types": inc.required_resource_types,
        },
        {
            "category": res.category,
            "lat": res.lat,
            "lng": res.lng,
            "status": res.status,
            "maintenance_status": res.maintenance_status,
            "rescue_capacity": res.rescue_capacity,
            "speed_kmh": res.speed_kmh,
            "equipment_readiness_pct": res.equipment_readiness_pct,
            "fuel_battery_pct": res.fuel_battery_pct,
        },
    )
    if not feasible:
        raise HTTPException(status_code=400, detail="; ".join(reasons))

    asn = ResourceAssignment(
        id=f"ASN-{uuid.uuid4().hex[:6].upper()}",
        incident_id=inc.id,
        resource_id=res.id,
        status="PROPOSED",
        cost_score=cost,
        distance_km=dist_km,
        estimated_eta_mins=eta_mins,
        selection_reasons=reasons + ([f"Manual proposal note: {payload.notes}"] if payload.notes else []),
        proposed_by=f"Manual ({current_user.username})",
    )
    db.add(asn)
    db.commit()
    db.refresh(asn)
    asn = db.query(ResourceAssignment).options(joinedload(ResourceAssignment.resource)).filter(ResourceAssignment.id == asn.id).first()
    return _serialize_assignment(asn)


@router.post("/assignments/{assignment_id}/decide", response_model=AssignmentSummaryOut)
async def decide_assignment(
    assignment_id: str,
    payload: AssignmentDecisionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*COMMAND_APPROVAL_ROLES)),
):
    """
    Authorized Incident Commander / System Admin approves or rejects a proposed assignment.
    Updates assignment, resource, incident, history, and SHA-256 audit log transactionally.
    """
    asn = (
        db.query(ResourceAssignment)
        .options(joinedload(ResourceAssignment.resource))
        .filter(ResourceAssignment.id == assignment_id)
        .first()
    )
    if not asn:
        raise HTTPException(status_code=404, detail=f"Assignment '{assignment_id}' not found.")
    if asn.status != "PROPOSED":
        raise HTTPException(
            status_code=400,
            detail=f"Assignment '{assignment_id}' is in status '{asn.status}', cannot decide again.",
        )

    now = datetime.datetime.now(datetime.timezone.utc)

    if payload.decision == "REJECT":
        asn.status = "REJECTED"
        asn.approved_by_id = current_user.id
        asn.approved_by_name = current_user.full_name
        asn.commander_notes = payload.commander_notes or "Rejected by command."
        asn.approved_at = now
        log_audit_event(
            db,
            event_type="ASSIGNMENT_REJECTED",
            entity_type="ASSIGNMENT",
            entity_id=asn.id,
            actor_id=current_user.id,
            actor_username=current_user.username,
            actor_role=current_user.role,
            summary=f"Rejected assignment of {asn.resource_id} to {asn.incident_id}.",
            details={"notes": asn.commander_notes},
        )
        db.commit()
        db.refresh(asn)
        await ws_manager.broadcast("assignment_rejected", {"id": asn.id})
        return _serialize_assignment(asn)

    # APPROVE flow — verify resource & incident integrity transactionally
    res = db.query(RescueResource).filter(RescueResource.id == asn.resource_id).first()
    inc = db.query(Incident).filter(Incident.id == asn.incident_id).first()
    if not res or not inc:
        raise HTTPException(status_code=404, detail="Associated incident or resource missing.")

    if res.status != "AVAILABLE" or res.current_incident_id is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Resource '{res.id}' is no longer AVAILABLE (status={res.status}, assigned_to={res.current_incident_id}).",
        )
    if inc.status in {"RESOLVED", "CLOSED"}:
        raise HTTPException(status_code=400, detail=f"Incident '{inc.id}' is already {inc.status}.")

    sig_payload = {
        "assignment_id": asn.id,
        "incident_id": inc.id,
        "resource_id": res.id,
        "commander_id": current_user.id,
        "approved_at": now.isoformat(),
    }
    signature = compute_audit_sha256(sig_payload)

    asn.status = "ACTIVE"
    asn.approved_by_id = current_user.id
    asn.approved_by_name = current_user.full_name
    asn.commander_notes = payload.commander_notes or "Dispatch authorized."
    asn.audit_signature = signature
    asn.approved_at = now

    res.status = "DISPATCHED"
    res.current_incident_id = inc.id
    res.updated_at = now

    prev_inc_status = inc.status
    if inc.status in {"REPORTED", "VERIFIED", "PRIORITIZED", "ASSIGNED"}:
        inc.status = "DISPATCHED"
        inc.updated_at = now
        db.add(
            IncidentHistory(
                incident_id=inc.id,
                from_status=prev_inc_status,
                to_status="DISPATCHED",
                actor_id=current_user.id,
                actor_name=current_user.full_name,
                note=f"Authorized dispatch of {res.name} ({res.id}). {asn.commander_notes}",
                created_at=now,
            )
        )

    log_audit_event(
        db,
        event_type="DISPATCH_AUTHORIZED",
        entity_type="ASSIGNMENT",
        entity_id=asn.id,
        actor_id=current_user.id,
        actor_username=current_user.username,
        actor_role=current_user.role,
        summary=f"Commander {current_user.full_name} authorized {res.id} -> {inc.id}.",
        details={"signature": signature, "eta_mins": asn.estimated_eta_mins},
    )

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Concurrent dispatch blocked: resource already holds an active assignment.",
        ) from exc

    db.refresh(asn)
    await ws_manager.broadcast(
        "dispatch_authorized",
        {"assignment_id": asn.id, "incident_id": inc.id, "resource_id": res.id},
    )
    return _serialize_assignment(asn)

