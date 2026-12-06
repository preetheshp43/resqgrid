"""
Operational Analytics, Reports & Cryptographic Audit Log Endpoints.
"""

from collections import Counter
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.core.security import get_current_user
from backend.database.session import get_db
from backend.models.domain import AuditEvent, Incident, IncidentHistory, RescueResource, ResourceAssignment, User

router = APIRouter(prefix="/api/v1/analytics", tags=["Analytics & Audit"])


@router.get("/summary")
def get_analytics_summary(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    incidents = db.query(Incident).all()
    resources = db.query(RescueResource).all()
    assignments = db.query(ResourceAssignment).all()
    timeline = db.query(IncidentHistory).order_by(IncidentHistory.created_at.desc()).limit(15).all()

    active_inc = [i for i in incidents if i.status not in {"RESOLVED", "CLOSED"}]
    critical_inc = [i for i in active_inc if i.priority == "P1_CRITICAL"]
    trapped_persons = sum(i.trapped_persons for i in active_inc)
    confirmed_extractions = sum(i.rescued_persons for i in incidents)

    available_units = len([r for r in resources if r.status == "AVAILABLE"])
    dispatched_units = len([r for r in resources if r.status in {"ASSIGNED", "DISPATCHED", "EN_ROUTE", "ON_SCENE"}])
    maintenance_units = len([r for r in resources if r.status == "MAINTENANCE"])

    priority_dist = dict(Counter(i.priority for i in active_inc))
    category_dist = dict(Counter(i.category for i in incidents))
    status_dist = dict(Counter(i.status for i in incidents))

    return {
        "kpis": {
            "total_incidents": len(incidents),
            "active_incidents": len(active_inc),
            "critical_incidents": len(critical_inc),
            "trapped_persons": trapped_persons,
            "confirmed_extractions": confirmed_extractions,
            "available_units": available_units,
            "dispatched_units": dispatched_units,
            "maintenance_units": maintenance_units,
            "total_units": len(resources),
            "pending_approvals": len([a for a in assignments if a.status == "PROPOSED"]),
            "active_assignments": len([a for a in assignments if a.status == "ACTIVE"]),
        },
        "priority_distribution": priority_dist,
        "category_distribution": category_dist,
        "status_distribution": status_dist,
        "recent_timeline": [
            {
                "id": h.id,
                "incident_id": h.incident_id,
                "from_status": h.from_status,
                "to_status": h.to_status,
                "actor_name": h.actor_name,
                "note": h.note,
                "created_at": h.created_at,
            }
            for h in timeline
        ],
    }


@router.get("/audit")
def get_audit_events(
    limit: int = 50,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    events = db.query(AuditEvent).order_by(AuditEvent.id.desc()).limit(min(200, max(1, limit))).all()
    return {"count": len(events), "events": events}

