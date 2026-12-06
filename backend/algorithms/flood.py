"""
Hydrological Monitoring & Trend Extrapolation Helper.
Explicitly separates HISTORICAL, LIVE_SENSOR, SIMULATED, and MODEL_PREDICTION records.
"""

import datetime
from typing import Any, Dict, List
import numpy as np


def compute_flood_forecast(
    readings: List[Dict[str, Any]],
    horizon_hours: int = 6,
) -> Dict[str, Any]:
    """
    Compute a linear/damped trend forecast from time-ordered readings for a single station.
    Clearly labels the forecast as linear trend extrapolation rather than a validated
    physical hydrological model (HEC-RAS/SWMM).
    """
    if not readings:
        return {
            "trend_m_per_hr": 0.0,
            "current_level_m": 0.0,
            "source_types_used": [],
            "predictions": [],
            "method": "Insufficient data for trend computation",
        }

    ordered = sorted(readings, key=lambda r: r["recorded_at"])
    t0 = ordered[0]["recorded_at"]
    xs = []
    ys = []
    sources = sorted({r["source_type"] for r in ordered})

    for r in ordered:
        dt_hrs = (r["recorded_at"] - t0).total_seconds() / 3600.0
        xs.append(dt_hrs)
        ys.append(float(r["water_level_m"]))

    current_level = ys[-1]
    latest_time = ordered[-1]["recorded_at"]
    danger_thresh = float(ordered[-1].get("danger_threshold_m", 1.4))
    cutoff_thresh = float(ordered[-1].get("road_cutoff_threshold_m", 1.4))

    if len(xs) >= 2 and (xs[-1] - xs[0]) > 0.01:
        slope, _ = np.polyfit(np.array(xs), np.array(ys), 1)
        slope = float(slope)
    else:
        # Fallback instant slope from rainfall rate if single point
        rain = float(ordered[-1].get("rainfall_mm_hr", 0.0))
        slope = round(rain * 0.004, 3)

    # Dampen runaway extrapolation over multi-hour window
    predictions = []
    for h in range(1, horizon_hours + 1):
        damped_delta = slope * h * (0.92 ** (h - 1))
        pred_lvl = round(max(0.0, current_level + damped_delta), 3)
        pred_time = latest_time + datetime.timedelta(hours=h)
        predictions.append({
            "hours_ahead": h,
            "timestamp": pred_time.isoformat(),
            "predicted_water_level_m": pred_lvl,
            "exceeds_danger": pred_lvl >= danger_thresh,
            "exceeds_road_cutoff": pred_lvl >= cutoff_thresh,
            "source_type": "MODEL_PREDICTION",
        })

    return {
        "trend_m_per_hr": round(slope, 3),
        "current_level_m": round(current_level, 3),
        "danger_threshold_m": danger_thresh,
        "road_cutoff_threshold_m": cutoff_thresh,
        "road_inundated": current_level >= cutoff_thresh,
        "source_types_used": sources,
        "predictions": predictions,
        "method": "Damped Ordinary Least-Squares Trend Extrapolation (Demonstration Model — not a calibrated hydraulic simulation)",
    }

