"""
Modular UAV Hardware/Simulator Adapter Architecture.
Clearly separates simulated development telemetry from future hardware MAVLink/RTSP adapters.
"""

import math
import datetime
from typing import Any, Dict, Protocol


class UAVAdapter(Protocol):
    def poll_telemetry(self, drone_id: str, mission_id: str, base_lat: float, base_lng: float, tick: int) -> Dict[str, Any]:
        ...


class SimulatedUAVAdapter:
    """
    Generates deterministic orbital survey telemetry around a target coordinate.
    Always flags `source_type = 'SIMULATED'` and `is_simulated = True`.
    """

    def poll_telemetry(
        self,
        drone_id: str,
        mission_id: str,
        base_lat: float,
        base_lng: float,
        tick: int,
    ) -> Dict[str, Any]:
        angle = (tick * 25) % 360
        rad = math.radians(angle)
        offset_lat = 0.0018 * math.sin(rad)
        offset_lng = 0.0018 * math.cos(rad)
        return {
            "drone_id": drone_id,
            "mission_id": mission_id,
            "lat": round(base_lat + offset_lat, 6),
            "lng": round(base_lng + offset_lng, 6),
            "altitude_m": 124.0,
            "speed_kmh": 44.5,
            "heading_deg": float(angle),
            "source_type": "SIMULATED",
            "is_simulated": True,
            "payload": {
                "adapter": "SimulatedUAVAdapter",
                "link_quality": "SIMULATED_OK",
                "camera_notice": "No live hardware thermal stream connected; simulated survey pattern.",
            },
            "recorded_at": datetime.datetime.now(datetime.timezone.utc),
        }


uav_adapter = SimulatedUAVAdapter()

