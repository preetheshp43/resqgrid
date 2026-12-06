"""
Incident & Resource lifecycle state machines and transition validators.
Enforces strict state transitions so invalid operational jumps are rejected.
"""

from typing import Dict, Set

INCIDENT_STATUSES = [
    "REPORTED",
    "VERIFIED",
    "PRIORITIZED",
    "ASSIGNED",
    "DISPATCHED",
    "EN_ROUTE",
    "ON_SCENE",
    "RESOLVED",
    "CLOSED",
]

# Allowed directional transitions in the Incident Command System lifecycle
INCIDENT_TRANSITIONS: Dict[str, Set[str]] = {
    "REPORTED": {"VERIFIED", "PRIORITIZED", "CLOSED"},
    "VERIFIED": {"PRIORITIZED", "ASSIGNED", "CLOSED"},
    "PRIORITIZED": {"ASSIGNED", "DISPATCHED", "RESOLVED", "CLOSED"},
    "ASSIGNED": {"DISPATCHED", "PRIORITIZED", "RESOLVED"},
    "DISPATCHED": {"EN_ROUTE", "ON_SCENE", "RESOLVED"},
    "EN_ROUTE": {"ON_SCENE", "RESOLVED"},
    "ON_SCENE": {"RESOLVED"},
    "RESOLVED": {"CLOSED", "VERIFIED"},  # Re-verification allowed if relapse occurs
    "CLOSED": set(),
}

RESOURCE_STATUSES = [
    "AVAILABLE",
    "ASSIGNED",
    "DISPATCHED",
    "EN_ROUTE",
    "ON_SCENE",
    "MAINTENANCE",
]

RESOURCE_TRANSITIONS: Dict[str, Set[str]] = {
    "AVAILABLE": {"ASSIGNED", "DISPATCHED", "MAINTENANCE"},
    "ASSIGNED": {"DISPATCHED", "AVAILABLE", "MAINTENANCE"},
    "DISPATCHED": {"EN_ROUTE", "ON_SCENE", "AVAILABLE"},
    "EN_ROUTE": {"ON_SCENE", "AVAILABLE"},
    "ON_SCENE": {"AVAILABLE", "MAINTENANCE"},
    "MAINTENANCE": {"AVAILABLE"},
}


def validate_incident_transition(current: str, target: str) -> bool:
    if current == target:
        return True
    return target in INCIDENT_TRANSITIONS.get(current, set())


def validate_resource_transition(current: str, target: str) -> bool:
    if current == target:
        return True
    return target in RESOURCE_TRANSITIONS.get(current, set())

