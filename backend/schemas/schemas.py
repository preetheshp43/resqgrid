"""
Pydantic v2 request and response validation schemas for RESQGRID API.
"""

import datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field, field_validator

from backend.models.lifecycle import INCIDENT_STATUSES, RESOURCE_STATUSES


# --- Auth ---
class LoginRequest(BaseModel):
    username: str = Field(..., min_length=2, max_length=64)
    password: str = Field(..., min_length=4, max_length=128)


class UserOut(BaseModel):
    id: str
    username: str
    email: str
    full_name: str
    role: str
    badge_id: Optional[str] = None
    is_active: bool

    model_config = {"from_attributes": True}


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# --- Incidents ---
class EnvironmentInput(BaseModel):
    rainfall_mm_hr: float = Field(0.0, ge=0.0, le=500.0)
    wind_kmh: float = Field(0.0, ge=0.0, le=350.0)
    temp_c: float = Field(27.0, ge=-50.0, le=70.0)
    water_level_m: float = Field(0.0, ge=0.0, le=30.0)
    hazard_index: str = "MODERATE"


class IncidentCreateRequest(BaseModel):
    title: str = Field(..., min_length=3, max_length=255)
    category: str = Field(..., pattern="^(flood|fire|hazmat|landslide|earthquake|cyclone|collapse)$")
    description: str = Field("", max_length=2000)
    lat: float = Field(..., ge=-90.0, le=90.0)
    lng: float = Field(..., ge=-180.0, le=180.0)
    address: str = Field(..., min_length=2, max_length=255)
    sector: str = Field("Sector General", min_length=2, max_length=64)
    reported_severity: float = Field(70.0, ge=0.0, le=100.0)
    affected_persons: int = Field(1, ge=0, le=100000)
    injured_persons: int = Field(0, ge=0, le=100000)
    trapped_persons: int = Field(0, ge=0, le=100000)
    access_window_hours: float = Field(1.0, ge=0.25, le=72.0)
    environmental_conditions: EnvironmentInput = Field(default_factory=EnvironmentInput)
    image_url: Optional[str] = Field(None, max_length=512)
    is_simulated: bool = False

    @field_validator("trapped_persons")
    @classmethod
    def trapped_not_gt_affected(cls, v: int, info) -> int:
        affected = info.data.get("affected_persons")
        if affected is not None and v > affected:
            raise ValueError("trapped_persons cannot exceed affected_persons")
        return v


class IncidentStatusUpdateRequest(BaseModel):
    status: str
    note: str = Field("", max_length=500)
    rescued_delta: int = Field(0, ge=0, le=10000)

    @field_validator("status")
    @classmethod
    def check_status(cls, v: str) -> str:
        val = v.upper()
        if val not in INCIDENT_STATUSES:
            raise ValueError(f"Invalid incident status '{v}'. Must be one of {INCIDENT_STATUSES}")
        return val


class IncidentHistoryOut(BaseModel):
    id: int
    from_status: Optional[str]
    to_status: str
    actor_name: str
    note: str
    created_at: datetime.datetime

    model_config = {"from_attributes": True}


class AssignmentSummaryOut(BaseModel):
    id: str
    incident_id: str
    resource_id: str
    resource_name: Optional[str] = None
    resource_category: Optional[str] = None
    status: str
    cost_score: float
    distance_km: float
    estimated_eta_mins: float
    selection_reasons: List[str]
    proposed_by: str
    approved_by_name: Optional[str]
    commander_notes: Optional[str]
    audit_signature: Optional[str]
    created_at: datetime.datetime
    approved_at: Optional[datetime.datetime]
    released_at: Optional[datetime.datetime]

    model_config = {"from_attributes": True}


class IncidentOut(BaseModel):
    id: str
    title: str
    category: str
    description: str
    lat: float
    lng: float
    address: str
    sector: str
    severity: float
    vulnerability_score: float
    escalation_factor: float
    risk_score: float
    urgency_score: float
    priority: str
    status: str
    affected_persons: int
    injured_persons: int
    trapped_persons: int
    rescued_persons: int
    environmental_conditions: Dict[str, Any]
    required_resource_types: List[str]
    triage_reasons: List[str]
    recommended_actions: List[str]
    image_url: Optional[str]
    is_simulated: bool
    created_at: datetime.datetime
    updated_at: datetime.datetime
    history: List[IncidentHistoryOut] = []
    assignments: List[AssignmentSummaryOut] = []

    model_config = {"from_attributes": True}


# --- Resources ---
class ResourceCreateRequest(BaseModel):
    id: Optional[str] = Field(None, max_length=36)
    name: str = Field(..., min_length=2, max_length=128)
    category: str = Field(
        ...,
        pattern="^(ndrf_boat|fire_unit|ambulance|heavy_extrication|sdrf_ndrf|uav_recon|sar_team)$",
    )
    station_id: str
    lat: float = Field(..., ge=-90.0, le=90.0)
    lng: float = Field(..., ge=-180.0, le=180.0)
    crew_size: int = Field(4, ge=1, le=100)
    rescue_capacity: int = Field(4, ge=0, le=500)
    speed_kmh: float = Field(45.0, ge=5.0, le=300.0)
    equipment: List[str] = []
    equipment_condition: str = Field("OPTIMAL", pattern="^(OPTIMAL|GOOD|DEGRADED|OUT_OF_SERVICE)$")
    equipment_readiness_pct: float = Field(95.0, ge=0.0, le=100.0)
    fuel_battery_pct: float = Field(90.0, ge=0.0, le=100.0)


class ResourceUpdateRequest(BaseModel):
    status: Optional[str] = None
    equipment_condition: Optional[str] = Field(None, pattern="^(OPTIMAL|GOOD|DEGRADED|OUT_OF_SERVICE)$")
    equipment_readiness_pct: Optional[float] = Field(None, ge=0.0, le=100.0)
    fuel_battery_pct: Optional[float] = Field(None, ge=0.0, le=100.0)
    maintenance_status: Optional[str] = Field(None, pattern="^(NONE|SCHEDULED|IN_MAINTENANCE)$")

    @field_validator("status")
    @classmethod
    def check_res_status(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        val = v.upper()
        if val not in RESOURCE_STATUSES:
            raise ValueError(f"Invalid resource status '{v}'")
        return val


class ResourceOut(BaseModel):
    id: str
    name: str
    category: str
    station_id: str
    station_name: Optional[str] = None
    lat: float
    lng: float
    crew_size: int
    rescue_capacity: int
    speed_kmh: float
    equipment: List[str]
    equipment_condition: str
    equipment_readiness_pct: float
    fuel_battery_pct: float
    status: str
    maintenance_status: str
    current_incident_id: Optional[str]
    updated_at: datetime.datetime

    model_config = {"from_attributes": True}


# --- Optimization & Assignment ---
class ManualAssignRequest(BaseModel):
    incident_id: str
    resource_id: str
    notes: str = Field("", max_length=500)


class AssignmentDecisionRequest(BaseModel):
    decision: str = Field(..., pattern="^(APPROVE|REJECT)$")
    commander_notes: str = Field("", max_length=500)


# --- GIS & Routing ---
class HazardCreateRequest(BaseModel):
    name: str = Field(..., min_length=3, max_length=160)
    hazard_type: str = Field(..., pattern="^(flooded_road|bridge_collapse|debris_blockage|fire_perimeter|road_closure)$")
    coordinates: List[List[float]] = Field(..., min_length=1)
    risk_level: str = Field("caution", pattern="^(impassable|caution)$")
    severity: float = Field(75.0, ge=0.0, le=100.0)
    data_source: str = Field("MANUAL_FIELD_REPORT", pattern="^(SIMULATED|MANUAL_FIELD_REPORT|LIVE_SENSOR)$")


class RouteAnalysisRequest(BaseModel):
    start_lat: float = Field(..., ge=-90.0, le=90.0, allow_inf_nan=False)
    start_lng: float = Field(..., ge=-180.0, le=180.0, allow_inf_nan=False)
    dest_lat: float = Field(..., ge=-90.0, le=90.0, allow_inf_nan=False)
    dest_lng: float = Field(..., ge=-180.0, le=180.0, allow_inf_nan=False)
    vehicle_category: Literal[
        "ambulance",
        "fire_unit",
        "heavy_extrication",
        "sdrf_ndrf",
        "sar_team",
        "usar",
        "ndrf_boat",
        "uav_recon",
    ] = "ambulance"
    flood_level_override_m: Optional[float] = Field(None, ge=0.0, le=15.0)


# --- Flood Monitoring ---
class FloodReadingCreate(BaseModel):
    station_name: str = Field(..., min_length=2, max_length=128)
    sector: str = Field(..., min_length=2, max_length=64)
    lat: float = Field(12.8465, ge=-90.0, le=90.0)
    lng: float = Field(74.8624, ge=-180.0, le=180.0)
    water_level_m: float = Field(..., ge=0.0, le=30.0)
    rainfall_mm_hr: float = Field(0.0, ge=0.0, le=500.0)
    warning_threshold_m: float = Field(1.0, ge=0.1, le=20.0)
    danger_threshold_m: float = Field(1.4, ge=0.1, le=20.0)
    road_cutoff_threshold_m: float = Field(1.4, ge=0.1, le=20.0)
    source_type: str = Field("SIMULATED", pattern="^(HISTORICAL|LIVE_SENSOR|SIMULATED)$")
    notes: Optional[str] = Field(None, max_length=255)


# --- UAV Missions ---
class UAVMissionCreate(BaseModel):
    drone_id: str
    incident_id: Optional[str] = None
    altitude_m: float = Field(120.0, ge=10.0, le=500.0)
    sensor_mode: str = Field("OPTICAL_AND_IR_SIMULATED", max_length=32)
    is_simulated: bool = True

