"""
SQLAlchemy 2.0 Relational Domain Models for RESQGRID.
Includes database-level constraints preventing double allocation of rescue assets.
"""

import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.database.session import Base


def utcnow() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    email: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(128), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False, default="OBSERVER")
    badge_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Station(Base):
    __tablename__ = "stations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    station_type: Mapped[str] = mapped_column(String(32), nullable=False)
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lng: Mapped[float] = mapped_column(Float, nullable=False)
    address: Mapped[str] = mapped_column(String(255), nullable=False)
    sector: Mapped[str] = mapped_column(String(64), nullable=False)
    contact_channel: Mapped[str] = mapped_column(String(64), default="VHF-CH-16")
    is_operational: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    resources: Mapped[List["RescueResource"]] = relationship(back_populates="station")


class Incident(Base):
    __tablename__ = "incidents"
    __table_args__ = (
        CheckConstraint("severity >= 0 AND severity <= 100", name="ck_incident_severity"),
        CheckConstraint("affected_persons >= 0", name="ck_incident_affected"),
        CheckConstraint("trapped_persons >= 0", name="ck_incident_trapped"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, default="")
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lng: Mapped[float] = mapped_column(Float, nullable=False)
    address: Mapped[str] = mapped_column(String(255), nullable=False)
    sector: Mapped[str] = mapped_column(String(64), nullable=False, index=True)

    severity: Mapped[float] = mapped_column(Float, nullable=False, default=50.0)
    vulnerability_score: Mapped[float] = mapped_column(Float, nullable=False, default=50.0)
    escalation_factor: Mapped[float] = mapped_column(Float, nullable=False, default=50.0)
    risk_score: Mapped[float] = mapped_column(Float, nullable=False, default=50.0)
    urgency_score: Mapped[float] = mapped_column(Float, nullable=False, default=50.0)
    priority: Mapped[str] = mapped_column(String(20), nullable=False, default="P2_HIGH", index=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="REPORTED", index=True)

    affected_persons: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    injured_persons: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    trapped_persons: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rescued_persons: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    environmental_conditions: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    required_resource_types: Mapped[List[str]] = mapped_column(JSON, default=list)
    triage_reasons: Mapped[List[str]] = mapped_column(JSON, default=list)
    recommended_actions: Mapped[List[str]] = mapped_column(JSON, default=list)
    image_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    reported_by_id: Mapped[Optional[str]] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    history: Mapped[List["IncidentHistory"]] = relationship(
        back_populates="incident",
        cascade="all, delete-orphan",
        order_by="IncidentHistory.created_at.asc()",
    )
    assignments: Mapped[List["ResourceAssignment"]] = relationship(
        back_populates="incident",
        cascade="all, delete-orphan",
    )


class IncidentHistory(Base):
    __tablename__ = "incident_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    incident_id: Mapped[str] = mapped_column(
        ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    from_status: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    to_status: Mapped[str] = mapped_column(String(20), nullable=False)
    actor_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    actor_name: Mapped[str] = mapped_column(String(128), nullable=False)
    note: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    incident: Mapped["Incident"] = relationship(back_populates="history")


class RescueResource(Base):
    __tablename__ = "rescue_resources"
    __table_args__ = (
        CheckConstraint("fuel_battery_pct >= 0 AND fuel_battery_pct <= 100", name="ck_res_fuel"),
        CheckConstraint("equipment_readiness_pct >= 0 AND equipment_readiness_pct <= 100", name="ck_res_ready"),
        CheckConstraint("rescue_capacity >= 0", name="ck_res_cap"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    category: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    station_id: Mapped[str] = mapped_column(ForeignKey("stations.id"), nullable=False)
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lng: Mapped[float] = mapped_column(Float, nullable=False)
    crew_size: Mapped[int] = mapped_column(Integer, nullable=False, default=4)
    rescue_capacity: Mapped[int] = mapped_column(Integer, nullable=False, default=4)
    speed_kmh: Mapped[float] = mapped_column(Float, nullable=False, default=45.0)
    equipment: Mapped[List[str]] = mapped_column(JSON, default=list)
    equipment_condition: Mapped[str] = mapped_column(String(24), nullable=False, default="OPTIMAL")
    equipment_readiness_pct: Mapped[float] = mapped_column(Float, nullable=False, default=95.0)
    fuel_battery_pct: Mapped[float] = mapped_column(Float, nullable=False, default=90.0)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="AVAILABLE", index=True)
    maintenance_status: Mapped[str] = mapped_column(String(24), nullable=False, default="NONE")
    current_incident_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("incidents.id", ondelete="SET NULL"), nullable=True
    )
    updated_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    station: Mapped["Station"] = relationship(back_populates="resources")
    assignments: Mapped[List["ResourceAssignment"]] = relationship(back_populates="resource")


class ResourceAssignment(Base):
    """
    Transactional assignment linking an incident and a rescue unit.
    Partial unique index guarantees a resource cannot have more than one
    APPROVED or ACTIVE assignment at the same time in SQLite and PostgreSQL.
    """
    __tablename__ = "resource_assignments"
    __table_args__ = (
        Index(
            "ix_unique_active_resource_assignment",
            "resource_id",
            unique=True,
            sqlite_where=text("status IN ('APPROVED', 'ACTIVE')"),
            postgresql_where=text("status IN ('APPROVED', 'ACTIVE')"),
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    incident_id: Mapped[str] = mapped_column(
        ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    resource_id: Mapped[str] = mapped_column(
        ForeignKey("rescue_resources.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="PROPOSED", index=True)
    cost_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    distance_km: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    estimated_eta_mins: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    selection_reasons: Mapped[List[str]] = mapped_column(JSON, default=list)

    proposed_by: Mapped[str] = mapped_column(String(64), default="HungarianOptimizer")
    approved_by_id: Mapped[Optional[str]] = mapped_column(ForeignKey("users.id"), nullable=True)
    approved_by_name: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    commander_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    audit_signature: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    approved_at: Mapped[Optional[datetime.datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    released_at: Mapped[Optional[datetime.datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    incident: Mapped["Incident"] = relationship(back_populates="assignments")
    resource: Mapped["RescueResource"] = relationship(back_populates="assignments")


class RoadHazard(Base):
    __tablename__ = "road_hazards"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    hazard_type: Mapped[str] = mapped_column(String(32), nullable=False)
    coordinates: Mapped[List[List[float]]] = mapped_column(JSON, nullable=False)
    risk_level: Mapped[str] = mapped_column(String(20), nullable=False, default="caution")
    severity: Mapped[float] = mapped_column(Float, nullable=False, default=75.0)
    data_source: Mapped[str] = mapped_column(String(32), nullable=False, default="SIMULATED")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    reported_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class FloodReading(Base):
    __tablename__ = "flood_readings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    station_name: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    sector: Mapped[str] = mapped_column(String(64), nullable=False)
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lng: Mapped[float] = mapped_column(Float, nullable=False)
    water_level_m: Mapped[float] = mapped_column(Float, nullable=False)
    rainfall_mm_hr: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    warning_threshold_m: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    danger_threshold_m: Mapped[float] = mapped_column(Float, nullable=False, default=1.4)
    road_cutoff_threshold_m: Mapped[float] = mapped_column(Float, nullable=False, default=1.4)
    source_type: Mapped[str] = mapped_column(String(24), nullable=False, default="SIMULATED", index=True)
    notes: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    recorded_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class UAVMission(Base):
    __tablename__ = "uav_missions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    drone_id: Mapped[str] = mapped_column(ForeignKey("rescue_resources.id"), nullable=False)
    incident_id: Mapped[Optional[str]] = mapped_column(ForeignKey("incidents.id", ondelete="SET NULL"), nullable=True)
    mission_status: Mapped[str] = mapped_column(String(24), nullable=False, default="STANDBY")
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lng: Mapped[float] = mapped_column(Float, nullable=False)
    altitude_m: Mapped[float] = mapped_column(Float, nullable=False, default=120.0)
    battery_pct: Mapped[float] = mapped_column(Float, nullable=False, default=88.0)
    progress_pct: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    sensor_mode: Mapped[str] = mapped_column(String(32), nullable=False, default="THERMAL_SIMULATED")
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    detection_results: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    uploaded_image_path: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    started_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class TelemetryRecord(Base):
    __tablename__ = "telemetry_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    drone_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    mission_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lng: Mapped[float] = mapped_column(Float, nullable=False)
    altitude_m: Mapped[float] = mapped_column(Float, nullable=False)
    speed_kmh: Mapped[float] = mapped_column(Float, nullable=False)
    battery_pct: Mapped[float] = mapped_column(Float, nullable=False)
    heading_deg: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    source_type: Mapped[str] = mapped_column(String(24), nullable=False, default="SIMULATED")
    payload: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    recorded_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AuditEvent(Base):
    __tablename__ = "audit_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(32), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    actor_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    actor_username: Mapped[str] = mapped_column(String(64), nullable=False)
    actor_role: Mapped[str] = mapped_column(String(32), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    details: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    sha256_digest: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)

