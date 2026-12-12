import sys
from pathlib import Path
import cv2
import numpy as np
import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.intelligence import (
    CAUSE_CATEGORIES,
    PROVISIONAL_WEIGHTS,
    classify_suspected_cause,
    compare_before_after_photos,
    compute_cleaning_priority,
    evaluate_sensor_risk,
    evaluate_sensorless_risk,
)


def test_sensor_trend_normal_warning_and_critical_cases():
    # Normal drainage: low level, healthy flow, stable trend
    normal = evaluate_sensor_risk(
        readings=[
            {"water_level_cm": 32.0, "flow_rate_lps": 22.0, "turbidity_ntu": 35.0, "rainfall_mm_hr": 8.0, "is_simulated": True, "recorded_at": "2026-12-12T08:00:00Z"},
            {"water_level_cm": 33.0, "flow_rate_lps": 21.5, "turbidity_ntu": 38.0, "rainfall_mm_hr": 8.0, "is_simulated": True, "recorded_at": "2026-12-12T09:00:00Z"},
        ],
        depth_cm=150.0,
        warning_level_cm=95.0,
        critical_level_cm=125.0,
        has_sensor=True,
        sensor_online=True,
    )
    assert normal["available"] is True
    assert normal["status"] == "low"
    assert "normal_drainage" in normal["detected_patterns"]

    # Warning case: abnormal water-level increase + reduced flow trend even below critical level
    warning = evaluate_sensor_risk(
        readings=[
            {"water_level_cm": 48.0, "flow_rate_lps": 16.0, "turbidity_ntu": 80.0, "rainfall_mm_hr": 14.0, "is_simulated": True, "recorded_at": "2026-12-12T08:00:00Z"},
            {"water_level_cm": 74.0, "flow_rate_lps": 10.0, "turbidity_ntu": 120.0, "rainfall_mm_hr": 14.0, "is_simulated": True, "recorded_at": "2026-12-12T08:30:00Z"},
            {"water_level_cm": 97.0, "flow_rate_lps": 6.2, "turbidity_ntu": 160.0, "rainfall_mm_hr": 14.0, "is_simulated": True, "recorded_at": "2026-12-12T09:00:00Z"},
        ],
        depth_cm=150.0,
        warning_level_cm=95.0,
        critical_level_cm=125.0,
        has_sensor=True,
        sensor_online=True,
    )
    assert warning["status"] in {"high", "moderate"}
    assert warning["water_level_trend"]["abnormal_increase"] is True
    assert warning["flow_trend"]["reduced_flow"] is True
    assert "possible_blockage_pattern" in warning["detected_patterns"]

    # Critical case
    critical = evaluate_sensor_risk(
        readings=[
            {"water_level_cm": 85.0, "flow_rate_lps": 7.0, "turbidity_ntu": 190.0, "rainfall_mm_hr": 38.0, "is_simulated": True, "recorded_at": "2026-12-12T08:00:00Z"},
            {"water_level_cm": 131.0, "flow_rate_lps": 1.8, "turbidity_ntu": 285.0, "rainfall_mm_hr": 42.0, "is_simulated": True, "recorded_at": "2026-12-12T09:00:00Z"},
        ],
        depth_cm=150.0,
        warning_level_cm=95.0,
        critical_level_cm=125.0,
        has_sensor=True,
        sensor_online=True,
    )
    assert critical["status"] == "critical"
    assert "critical_water_level" in critical["detected_patterns"]


def test_sensorless_no_report_does_not_mean_no_risk():
    # Case 1: No report and no indirect hotspot -> insufficient evidence (unknown, NEVER low/0)
    blind_spot = evaluate_sensorless_risk(
        reports=[],
        rainfall_mm_hr=5.0,
        rainfall_24h_mm=10.0,
        historical_incidents=0,
        elevation_m=18.0,
        days_since_cleaned=20,
        nearby_hazards=[],
        open_tasks_count=0,
        photo_inspections=[],
    )
    assert blind_spot["available"] is False
    assert blind_spot["status"] == "unknown"
    assert blind_spot["score"] is None

    # Case 2: No direct report, BUT heavy rain + nearby flooding drain + chronic history -> sensorless risk!
    indirect = evaluate_sensorless_risk(
        reports=[],
        rainfall_mm_hr=38.0,
        rainfall_24h_mm=85.0,
        historical_incidents=4,
        elevation_m=10.2,
        days_since_cleaned=50,
        nearby_hazards=[{"drain_id": "DRN-002", "risk_status": "critical", "distance_km": 0.45}],
        open_tasks_count=1,
        photo_inspections=[],
    )
    assert indirect["available"] is True
    assert indirect["status"] in {"moderate", "high", "critical"}
    assert indirect["score"] > 35.0
    assert indirect["evidence_status"] == "partial"


def test_suspected_cause_categories_and_sensor_only_guard():
    # Sensor blockage alone must NOT guess material
    sensor_only = classify_suspected_cause(
        reports=[],
        maintenance_notes=[],
        photo_inspections=[],
        sensor_blockage_detected=True,
    )
    assert sensor_only["category"] == "unknown_or_insufficient_evidence"
    assert "cannot prove" in sensor_only["explanation"].lower()

    # Specific material causes
    assert classify_suspected_cause(
        reports=[{"issue_type": "visible_trash_clog", "description": "Plastic bags and bottles blocking grate"}],
        maintenance_notes=[],
        photo_inspections=[],
        sensor_blockage_detected=True,
    )["category"] == "plastic_waste"

    assert classify_suspected_cause(
        reports=[{"issue_type": "visible_trash_clog", "description": "Fallen leaves and tree branches piled on inlet"}],
        maintenance_notes=[],
        photo_inspections=[],
        sensor_blockage_detected=False,
    )["category"] == "organic_waste"

    assert classify_suspected_cause(
        reports=[],
        maintenance_notes=["Heavy silt and mud accumulation inside culvert"],
        photo_inspections=[],
        sensor_blockage_detected=True,
    )["category"] == "silt_sediment"

    assert classify_suspected_cause(
        reports=[{"issue_type": "overflowing_grate", "description": "Cement rubble and broken bricks from construction site"}],
        maintenance_notes=[],
        photo_inspections=[],
        sensor_blockage_detected=False,
    )["category"] == "construction_debris"

    assert classify_suspected_cause(
        reports=[{"issue_type": "visible_trash_clog", "description": "Plastic wrappers mixed with mud and leaves"}],
        maintenance_notes=[],
        photo_inspections=[],
        sensor_blockage_detected=False,
    )["category"] == "mixed_solid_waste"

    assert classify_suspected_cause(
        reports=[{"issue_type": "structural_damage", "description": "Collapsed side wall obstructing channel"}],
        maintenance_notes=[],
        photo_inspections=[],
        sensor_blockage_detected=False,
    )["category"] == "structural_obstruction"

    assert set(CAUSE_CATEGORIES) == {
        "plastic_waste",
        "organic_waste",
        "silt_sediment",
        "construction_debris",
        "mixed_solid_waste",
        "structural_obstruction",
        "unknown_or_insufficient_evidence",
    }


def test_priority_weights_and_missing_data_handling():
    assert round(sum(PROVISIONAL_WEIGHTS.values()), 6) == 1.0

    res = compute_cleaning_priority(
        combined_risk={"status": "unknown", "score": None},
        sensor_risk={"available": False, "water_level_trend": {"direction": "unavailable"}},
        sensorless_risk={"available": False},
        rainfall_mm_hr=25.0,
        population_impact_score=80.0,
        critical_infra_note="School zone",
        days_since_cleaned=None,
        confidence_score=0.15,
        historical_incidents=2,
    )
    assert len(res["factors"]) == 6
    assert sum(f["weight_pct"] for f in res["factors"]) == 100
    assert res["urgency"] == "inspect_to_verify"
    assert len(res["missing_information"]) >= 3
    assert res["total_score"] > 35


def test_opencv_before_after_evidence_comparison(tmp_path):
    # Create synthetic images with identical gray background (~140 brightness)
    base = np.full((240, 320, 3), 140, dtype=np.uint8)

    # Cluttered "before" image with sharp debris-like edges
    before_cluttered = base.copy()
    for y in range(20, 220, 12):
        cv2.rectangle(before_cluttered, (30, y), (290, y + 5), (30, 30, 30), -1)
    before_path = tmp_path / "before.png"
    after_clean_path = tmp_path / "after_clean.png"
    after_same_path = tmp_path / "after_same.png"
    after_dark_path = tmp_path / "after_dark.png"

    cv2.imwrite(str(before_path), before_cluttered)
    cv2.imwrite(str(after_clean_path), base)
    cv2.imwrite(str(after_same_path), before_cluttered)
    cv2.imwrite(str(after_dark_path), np.full((240, 320, 3), 25, dtype=np.uint8))

    improved = compare_before_after_photos(before_path, after_clean_path)
    assert improved["verdict"] == "Improvement detected"
    assert improved["human_verification_required"] is True

    unchanged = compare_before_after_photos(before_path, after_same_path)
    assert unchanged["verdict"] == "No clear improvement"
    assert unchanged["human_verification_required"] is True

    shifted = compare_before_after_photos(before_path, after_dark_path)
    assert shifted["verdict"] == "Manual verification required"
    assert shifted["lighting_or_angle_shift_detected"] is True
