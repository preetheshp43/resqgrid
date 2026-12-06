"""
OpenCV & NumPy Image Feature Extraction for Uploaded Disaster / UAV Imagery.
Strictly transparent: performs deterministic pixel-level heuristic feature measurements
(edge density, warm flame-color ratio, turbid water hue coverage, haze/smoke index, blur score).
Does NOT fabricate ML accuracy or pretend to run an external pretrained YOLO/CNN model.
"""

from pathlib import Path
from typing import Any, Dict

import cv2
import numpy as np


def analyze_disaster_image(image_path: str) -> Dict[str, Any]:
    """
    Analyze an uploaded image with OpenCV to extract measurable visual indicators.
    """
    path = Path(image_path)
    if not path.exists():
        raise FileNotFoundError(f"Image not found: {image_path}")

    img = cv2.imread(str(path))
    if img is None:
        raise ValueError("Unable to decode image file. Supported formats: JPG, PNG, BMP, WEBP.")

    height, width = img.shape[:2]
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # 1. Sharpness (Laplacian variance) & Brightness
    laplacian_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    mean_brightness = float(np.mean(gray))

    # 2. Structural edge fragmentation via Canny edge density
    edges = cv2.Canny(gray, 80, 180)
    edge_density_pct = round(float(np.count_nonzero(edges)) / edges.size * 100.0, 2)

    # 3. Fire/Flame high-saturation warm hue detection (orange/red/yellow bright pixels)
    lower_fire1 = np.array([0, 140, 140])
    upper_fire1 = np.array([25, 255, 255])
    lower_fire2 = np.array([165, 140, 140])
    upper_fire2 = np.array([179, 255, 255])
    fire_mask = cv2.bitwise_or(cv2.inRange(hsv, lower_fire1, upper_fire1), cv2.inRange(hsv, lower_fire2, upper_fire2))
    fire_ratio_pct = round(float(np.count_nonzero(fire_mask)) / fire_mask.size * 100.0, 2)

    # 4. Water / flood turbid brown-blue region heuristic (low-value or blue-cyan-brown hues)
    blue_water = cv2.inRange(hsv, np.array([85, 35, 30]), np.array([130, 255, 220]))
    muddy_water = cv2.inRange(hsv, np.array([10, 30, 40]), np.array([28, 130, 160]))
    water_mask = cv2.bitwise_or(blue_water, muddy_water)
    water_ratio_pct = round(float(np.count_nonzero(water_mask)) / water_mask.size * 100.0, 2)

    # 5. Smoke / haze ratio (low saturation, mid-to-high brightness)
    smoke_mask = cv2.inRange(hsv, np.array([0, 0, 130]), np.array([179, 45, 235]))
    smoke_ratio_pct = round(float(np.count_nonzero(smoke_mask)) / smoke_mask.size * 100.0, 2)

    observations = []
    if fire_ratio_pct >= 3.0:
        observations.append(f"High-intensity warm thermal/flame color signature ({fire_ratio_pct}% of frame).")
    if water_ratio_pct >= 20.0:
        observations.append(f"Substantial water/muddy surface coverage ({water_ratio_pct}% of frame).")
    if smoke_ratio_pct >= 25.0:
        observations.append(f"High low-saturation haze/smoke density ({smoke_ratio_pct}% of frame).")
    if edge_density_pct >= 12.0:
        observations.append(f"High structural fragmentation / edge clutter ({edge_density_pct}% edge pixels).")
    if not observations:
        observations.append("No extreme spectral anomaly exceeded threshold; human visual inspection recommended.")

    # Heuristic visual severity index derived strictly from above ratios (capped cleanly)
    visual_severity = round(
        min(95.0, max(15.0, fire_ratio_pct * 2.5 + water_ratio_pct * 0.7 + edge_density_pct * 1.6 + smoke_ratio_pct * 0.3)),
        1,
    )

    return {
        "image_dimensions": {"width": width, "height": height},
        "sharpness_laplacian": round(laplacian_var, 2),
        "mean_brightness": round(mean_brightness, 1),
        "edge_density_pct": edge_density_pct,
        "warm_flame_ratio_pct": fire_ratio_pct,
        "water_coverage_ratio_pct": water_ratio_pct,
        "smoke_haze_ratio_pct": smoke_ratio_pct,
        "heuristic_visual_severity": visual_severity,
        "observations": observations,
        "analysis_method": "Deterministic OpenCV HSV Color & Canny Edge Feature Extraction",
        "model_accuracy_claim": None,
        "disclaimer": "Deterministic pixel/edge heuristics only — NOT a trained disaster object-detection neural network. Human review required.",
    }

