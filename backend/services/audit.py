"""
Audit service creating chained cryptographic SHA-256 audit events.
"""

from typing import Any, Dict, Optional
from sqlalchemy.orm import Session

from backend.core.security import compute_audit_sha256
from backend.models.domain import AuditEvent


def log_audit_event(
    db: Session,
    *,
    event_type: str,
    entity_type: str,
    entity_id: str,
    actor_id: Optional[str],
    actor_username: str,
    actor_role: str,
    summary: str,
    details: Optional[Dict[str, Any]] = None,
) -> AuditEvent:
    """Append a tamper-evident SHA-256 chained audit event to the database."""
    last_event = db.query(AuditEvent).order_by(AuditEvent.id.desc()).first()
    prev_digest = last_event.sha256_digest if last_event else "GENESIS"
    payload = {
        "event_type": event_type,
        "entity_type": entity_type,
        "entity_id": entity_id,
        "actor_id": actor_id,
        "actor_username": actor_username,
        "actor_role": actor_role,
        "summary": summary,
        "details": details or {},
    }
    digest = compute_audit_sha256(payload, previous_digest=prev_digest)
    event = AuditEvent(
        event_type=event_type,
        entity_type=entity_type,
        entity_id=entity_id,
        actor_id=actor_id,
        actor_username=actor_username,
        actor_role=actor_role,
        summary=summary,
        details=details or {},
        sha256_digest=digest,
    )
    db.add(event)
    return event

