# FLOODLINE – Intelligence Layer Guide & Integration Contract

## 1. Overview & Honesty Notice
The FLOODLINE intelligence layer lives in `backend/app/intelligence/` and is decoupled from FastAPI route handlers.

- **Algorithms**: Deterministic rule-based hydraulic trend heuristics (Pandas + NumPy), spatial/report sensorless fusion, keyword + metadata cause attribution, provisional weighted priority scoring, and basic OpenCV pixel/edge comparison.
- **No Unverified ML Claims**: No supervised machine learning model is trained or claimed, and no fabricated accuracy metrics are reported.
- **Missing Evidence Safety Policy**: Missing sensor readings or missing citizen reports never default to safe (`0` risk); unavailable signals remain `null` and unmonitored blind spots return `unknown` / `insufficient_evidence`.

---

## 2. Reusable Modules (`backend/app/intelligence/`)

| Module | Function | Responsibility |
|---|---|---|
| `sensor_analyzer.py` | `evaluate_sensor_risk(...)` | Multi-reading trend analysis (`water_level_trend`, `flow_trend`), abnormal rise, reduced flow, blockage pattern detection |
| `sensorless_analyzer.py` | `evaluate_sensorless_risk(...)` | Evaluates citizen reports, descriptions, basic photo checks, rainfall, historical incidents, nearby drains, and maintenance lag |
| `cause_classifier.py` | `classify_suspected_cause(...)` | Classifies 7 material categories while preventing sensor-only material claims and separating user-selected vs. image metrics |
| `priority_scorer.py` | `compute_cleaning_priority(...)` | Computes 0–100 priority using provisional weights (25/20/20/15/10/10) with explicit missing-information tracking |
| `evidence_analyzer.py` | `inspect_single_photo(...)`, `compare_before_after_photos(...)` | Basic OpenCV visual inspection & before/after comparison returning `Improvement detected`, `No clear improvement`, or `Manual verification required` |

Orchestration bridge to SQLAlchemy resides in `backend/app/services/intelligence.py` (`assess_drain`, `assess_all_drains`, `evaluate_task_before_after_evidence`).

---

## 3. Suspected Blockage Cause Categories
1. `plastic_waste` — Plastic waste
2. `organic_waste` — Organic waste, leaves and branches
3. `silt_sediment` — Silt, sediment, mud and sand
4. `construction_debris` — Construction debris
5. `mixed_solid_waste` — Mixed solid waste
6. `structural_obstruction` — Structural obstruction
7. `unknown_or_insufficient_evidence` — Unknown or insufficient evidence

> **Rule**: Sensor telemetry alone (water level, flow rate, turbidity) never proves which material is blocking a drain. Without descriptive report text or maintenance observations, suspected cause defaults to `unknown_or_insufficient_evidence`.

---

## 4. Provisional Cleaning Priority Weights
- **Blockage severity**: 25%
- **Water-level trend**: 20%
- **Rainfall exposure**: 20%
- **Nearby population / critical infrastructure**: 15%
- **Time since last inspection**: 10%
- **Evidence confidence**: 10%

> **Disclaimer**: These weights are provisional demonstration values, not scientifically validated thresholds.

---

## 5. Example Output (`GET /api/drains/DRN-002` -> `risk_assessment`)

```json
{
  "drain_id": "DRN-002",
  "monitoring_mode": "hybrid",
  "risk_status": "high",
  "risk_score": 71.4,
  "sensor_risk": {
    "available": true,
    "status": "high",
    "score": 73.2,
    "water_level_trend": {
      "direction": "rising_rapidly",
      "rate_cm_per_hr": 24.5,
      "delta_cm": 24.5,
      "latest_cm": 96.0,
      "abnormal_increase": true
    },
    "flow_trend": {
      "direction": "declining",
      "rate_lps_per_hr": -2.1,
      "latest_lps": 4.8,
      "reduced_flow": true
    },
    "detected_patterns": ["warning_water_level", "abnormal_water_level_increase", "reduced_flow", "possible_blockage_pattern"]
  },
  "sensorless_risk": {
    "available": true,
    "status": "high",
    "score": 68.5,
    "signals_used": ["citizen_reports", "historical_incidents", "inspection_and_maintenance_records"]
  },
  "combined_risk": {
    "status": "high",
    "score": 71.4,
    "method": "hybrid_sensor_and_sensorless_fusion"
  },
  "evidence_confidence": {
    "score": 0.89,
    "level": "high"
  },
  "missing_evidence": ["No citizen field photographs"],
  "suspected_cause": {
    "category": "unknown_or_insufficient_evidence",
    "label": "Unknown or insufficient evidence"
  },
  "priority_breakdown": {
    "total_score": 74,
    "urgency": "high"
  }
}
```

---

## 6. Direct Integration Example (Python Service Call)

```python
from app.intelligence import (
    evaluate_sensor_risk,
    classify_suspected_cause,
    compare_before_after_photos,
)

sensor_res = evaluate_sensor_risk(
    readings=[
        {"water_level_cm": 50.0, "flow_rate_lps": 14.0, "turbidity_ntu": 70.0, "rainfall_mm_hr": 12.0, "is_simulated": True, "recorded_at": "2026-12-12T09:00:00Z"},
        {"water_level_cm": 98.0, "flow_rate_lps": 3.5, "turbidity_ntu": 210.0, "rainfall_mm_hr": 15.0, "is_simulated": True, "recorded_at": "2026-12-12T09:30:00Z"},
    ],
    depth_cm=140.0,
    warning_level_cm=85.0,
    critical_level_cm=115.0,
    has_sensor=True,
    sensor_online=True,
)
```
