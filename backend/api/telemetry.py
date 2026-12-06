"""
Flood Intelligence & Modular UAV Reconnaissance Endpoints.
Strictly separates HISTORICAL, LIVE_SENSOR, SIMULATED, and MODEL_PREDICTION data.
"""

import datetime
import uuid
from pathlib import Path
from typing import Dict, List

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from backend.algorithms import analyze_disaster_image, compute_flood_forecast
from backend.core.config import settings
from backend.core.security import Role, get_current_user, require_roles
from backend.database.session import get_db
from backend.models.domain import FloodReading, RescueResource, TelemetryRecord, UAVMission, User
from backend.schemas.schemas import FloodReadingCreate, UAVMissionCreate
from backend.services.audit import log_audit_event
from backend.services.uav_adapter import uav_adapter
from backend.services.ws_manager import ws_manager

router = APIRouter(prefix="/api/v1", tags=["Flood Intelligence & UAV"])

OPS_ROLES = (Role.SYSTEM_ADMIN, Role.INCIDENT_COMMANDER, Role.OPERATIONS_OFFICER, Role.FIELD_RESPONDER)


@router.get("/flood/readings")
def get_flood_intelligence(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    rows = db.query(FloodReading).order_by(FloodReading.recorded_at.asc()).all()

    by_station: Dict[str, List[dict]] = {}
    historical = []
    live_sensor = []
    simulated = []

    for r in rows:
        item = {
            "id": r.id,
            "station_name": r.station_name,
            "sector": r.sector,
            "lat": r.lat,
            "lng": r.lng,
            "water_level_m": r.water_level_m,
            "rainfall_mm_hr": r.rainfall_mm_hr,
            "warning_threshold_m": r.warning_threshold_m,
            "danger_threshold_m": r.danger_threshold_m,
            "road_cutoff_threshold_m": r.road_cutoff_threshold_m,
            "source_type": r.source_type,
            "notes": r.notes,
            "recorded_at": r.recorded_at,
        }
        by_station.setdefault(r.station_name, []).append(item)
        if r.source_type == "HISTORICAL":
            historical.append(item)
        elif r.source_type == "LIVE_SENSOR":
            live_sensor.append(item)
        else:
            simulated.append(item)

    forecasts = {
        station: compute_flood_forecast(station_rows, horizon_hours=6)
        for station, station_rows in by_station.items()
    }

    return {
        "historical": historical,
        "live_sensor": live_sensor,
        "simulated": simulated,
        "forecasts_by_station": forecasts,
    }


@router.post("/flood/readings", status_code=status.HTTP_201_CREATED)
async def add_flood_reading(
    payload: FloodReadingCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*OPS_ROLES)),
):
    row = FloodReading(
        station_name=payload.station_name,
        sector=payload.sector,
        lat=payload.lat,
        lng=payload.lng,
        water_level_m=payload.water_level_m,
        rainfall_mm_hr=payload.rainfall_mm_hr,
        warning_threshold_m=payload.warning_threshold_m,
        danger_threshold_m=payload.danger_threshold_m,
        road_cutoff_threshold_m=payload.road_cutoff_threshold_m,
        source_type=payload.source_type,
        notes=payload.notes,
        recorded_at=datetime.datetime.now(datetime.timezone.utc),
    )
    db.add(row)
    log_audit_event(
        db,
        event_type="FLOOD_READING_LOGGED",
        entity_type="FLOOD_GAUGE",
        entity_id=payload.station_name,
        actor_id=current_user.id,
        actor_username=current_user.username,
        actor_role=current_user.role,
        summary=f"Logged {payload.source_type} reading {payload.water_level_m}m at {payload.station_name}.",
    )
    db.commit()
    db.refresh(row)
    await ws_manager.broadcast("flood_reading", {"station": row.station_name, "level_m": row.water_level_m})
    return row


@router.get("/uav/missions")
def list_uav_missions(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    missions = db.query(UAVMission).order_by(UAVMission.updated_at.desc()).all()
    telemetry = (
        db.query(TelemetryRecord)
        .order_by(TelemetryRecord.recorded_at.desc())
        .limit(25)
        .all()
    )
    return {"missions": missions, "recent_telemetry": telemetry}


@router.post("/uav/missions", status_code=status.HTTP_201_CREATED)
def create_uav_mission(
    payload: UAVMissionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*OPS_ROLES)),
):
    drone = db.query(RescueResource).filter(RescueResource.id == payload.drone_id).first()
    if not drone or drone.category != "uav_recon":
        raise HTTPException(status_code=404, detail="Valid UAV resource not found.")

    mission = UAVMission(
        id=f"UAV-MSN-{uuid.uuid4().hex[:6].upper()}",
        drone_id=drone.id,
        incident_id=payload.incident_id,
        mission_status="LAUNCHED",
        lat=drone.lat,
        lng=drone.lng,
        altitude_m=payload.altitude_m,
        battery_pct=drone.fuel_battery_pct,
        progress_pct=5.0,
        sensor_mode=payload.sensor_mode,
        is_simulated=payload.is_simulated,
        detection_results={"source": "SIMULATED_TELEMETRY" if payload.is_simulated else "LIVE_ADAPTER"},
    )
    db.add(mission)
    log_audit_event(
        db,
        event_type="UAV_MISSION_CREATED",
        entity_type="UAV_MISSION",
        entity_id=mission.id,
        actor_id=current_user.id,
        actor_username=current_user.username,
        actor_role=current_user.role,
        summary=f"Created UAV mission {mission.id} (simulated={mission.is_simulated}).",
    )
    db.commit()
    db.refresh(mission)
    return mission


@router.post("/uav/missions/{mission_id}/tick")
def step_uav_telemetry(
    mission_id: str,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(*OPS_ROLES)),
):
    """Advance simulated drone survey orbit and log telemetry record."""
    mission = db.query(UAVMission).filter(UAVMission.id == mission_id).first()
    if not mission:
        raise HTTPException(status_code=404, detail="UAV mission not found.")

    tick = int(mission.progress_pct // 10) + 1
    tel = uav_adapter.poll_telemetry(
        drone_id=mission.drone_id,
        mission_id=mission.id,
        base_lat=mission.lat,
        base_lng=mission.lng,
        tick=tick,
    )
    mission.lat = tel["lat"]
    mission.lng = tel["lng"]
    mission.progress_pct = min(100.0, mission.progress_pct + 10.0)
    mission.battery_pct = max(15.0, round(mission.battery_pct - 1.5, 1))
    mission.mission_status = "COMPLETED" if mission.progress_pct >= 100.0 else "SURVEYING"

    rec = TelemetryRecord(
        drone_id=mission.drone_id,
        mission_id=mission.id,
        lat=tel["lat"],
        lng=tel["lng"],
        altitude_m=tel["altitude_m"],
        speed_kmh=tel["speed_kmh"],
        battery_pct=mission.battery_pct,
        heading_deg=tel["heading_deg"],
        source_type="SIMULATED",
        payload=tel["payload"],
        recorded_at=tel["recorded_at"],
    )
    db.add(rec)
    db.commit()
    db.refresh(mission)
    return {"mission": mission, "telemetry": rec}


@router.post("/uav/missions/{mission_id}/analyze-upload")
async def upload_uav_imagery(
    mission_id: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*OPS_ROLES)),
):
    """Upload real UAV/aerial image and analyze with deterministic OpenCV feature detector."""
    mission = db.query(UAVMission).filter(UAVMission.id == mission_id).first()
    if not mission:
        raise HTTPException(status_code=404, detail="UAV mission not found.")

    ext = Path(file.filename or "uav.jpg").suffix.lower()
    if ext not in {".jpg", ".jpeg", ".png", ".bmp", ".webp"}:
        raise HTTPException(status_code=400, detail="Unsupported image format.")

    upload_dir = Path(settings.UPLOAD_DIR)
    upload_dir.mkdir(parents=True, exist_ok=True)
    saved_path = upload_dir / f"uav_{mission.id}_{uuid.uuid4().hex[:6]}{ext}"
    saved_path.write_bytes(await file.read())

    analysis = analyze_disaster_image(str(saved_path))
    mission.uploaded_image_path = str(saved_path)
    mission.is_simulated = False
    mission.detection_results = {
        "source": "UPLOADED_IMAGE_OPENCV",
        "filename": saved_path.name,
        **analysis,
    }
    log_audit_event(
        db,
        event_type="UAV_IMAGE_ANALYZED",
        entity_type="UAV_MISSION",
        entity_id=mission.id,
        actor_id=current_user.id,
        actor_username=current_user.username,
        actor_role=current_user.role,
        summary=f"Analyzed uploaded aerial image on {mission.id} via OpenCV.",
    )
    db.commit()
    db.refresh(mission)
    return {"mission": mission, "analysis": analysis}

