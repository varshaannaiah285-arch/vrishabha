# FLOODLINE – Database Schema (SQLite + SQLAlchemy)

Database file: `backend/floodline.db` (configurable via `FLOODLINE_DATABASE_URL`).

## Entity Relationship Summary

```text
drains (1) ──────< (N) sensor_readings
  │
  ├──────< (N) citizen_reports
  │
  ├──────< (N) risk_assessments
  │
  ├──────< (N) alerts
  │
  └──────< (N) maintenance_tasks

weather_snapshots (zone-level / citywide rainfall records)
simulation_state  (singleton row id=1 tracking active simulation scenario)
```

---

## Tables

### 1. `drains`
Stores monitored and unmonitored demonstration drainage locations.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | `String(32)` | PK | Unique drain ID (e.g., `DRN-001`) |
| `name` | `String(120)` | Not Null | Descriptive location name (clearly labeled demo) |
| `zone` | `String(80)` | Not Null, Indexed | Urban district / catchment zone |
| `latitude` | `Float` | Not Null | Latitude coordinate |
| `longitude` | `Float` | Not Null | Longitude coordinate |
| `drain_type` | `String(40)` | Not Null | `storm_grate`, `box_culvert`, `open_channel`, `junction_chamber` |
| `depth_cm` | `Float` | Not Null | Physical channel depth in cm |
| `warning_level_cm` | `Float` | Not Null | Water level threshold for warning |
| `critical_level_cm` | `Float` | Not Null | Water level threshold for critical overflow risk |
| `has_sensor` | `Boolean` | Not Null, Default `False` | Whether an IoT sensor node is assigned |
| `sensor_id` | `String(64)` | Nullable | Simulated IoT node identifier |
| `sensor_online` | `Boolean` | Not Null, Default `False` | Current online/offline status of sensor |
| `is_demo_location` | `Boolean` | Not Null, Default `True` | Explicitly marks hackathon demo location |
| `historical_incidents` | `Integer` | Not Null, Default `0` | Count of historical blockage/waterlogging incidents |
| `elevation_m` | `Float` | Not Null, Default `15.0` | Relative elevation for low-lying risk context |
| `population_impact_score` | `Float` | Not Null, Default `60.0` | Demonstration population/critical-infrastructure index (0–100) |
| `critical_infra_note` | `String(160)` | Nullable | Nearby critical infrastructure description |
| `last_cleaned_at` | `DateTime` | Nullable | Timestamp of most recent completed cleaning |
| `created_at` | `DateTime` | Not Null | Record creation timestamp (UTC) |
| `updated_at` | `DateTime` | Not Null | Last update timestamp (UTC) |

### 2. `sensor_readings`
Time-series telemetry from simulated IoT nodes.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | `Integer` | PK, Autoincrement | Reading ID |
| `drain_id` | `String(32)` | FK `drains.id`, Indexed | Target drain |
| `water_level_cm` | `Float` | Not Null | Water height in drain channel |
| `flow_rate_lps` | `Float` | Not Null | Flow rate in liters/sec |
| `turbidity_ntu` | `Float` | Not Null | Suspended solids / debris proxy |
| `rainfall_mm_hr` | `Float` | Not Null | Local rainfall rate |
| `battery_pct` | `Float` | Not Null | Simulated sensor battery % |
| `is_simulated` | `Boolean` | Not Null, Default `True` | Mandatory simulated-data flag |
| `data_source` | `String(40)` | Not Null, Default `simulated_iot` | `simulated_iot` or `manual_input` |
| `scenario_tag` | `String(64)` | Nullable | Scenario active when generated |
| `recorded_at` | `DateTime` | Not Null, Indexed | UTC timestamp |

### 3. `citizen_reports`
Field observations submitted by citizens with optional uploaded photo evidence.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | `Integer` | PK, Autoincrement | Report ID |
| `drain_id` | `String(32)` | FK `drains.id`, Nullable, Indexed | Linked or auto-matched drain |
| `reporter_name` | `String(80)` | Not Null | Reporter display name |
| `location_text` | `String(200)` | Not Null | Street/landmark description |
| `latitude` | `Float` | Nullable | Reported latitude |
| `longitude` | `Float` | Nullable | Reported longitude |
| `issue_type` | `String(50)` | Not Null | `surface_waterlogging`, `visible_trash_clog`, `overflowing_grate`, `foul_odor_stagnation`, `structural_damage` |
| `severity_reported` | `String(20)` | Not Null | `low`, `moderate`, `high`, `critical` |
| `description` | `Text` | Not Null | Qualitative report details |
| `photo_url` | `String(255)` | Nullable | Relative path to uploaded photo (`/uploads/reports/...`) |
| `status` | `String(20)` | Not Null, Default `open` | `open`, `verified`, `resolved` |
| `is_demo_data` | `Boolean` | Not Null, Default `False` | Marks pre-seeded demonstration reports |
| `created_at` | `DateTime` | Not Null, Indexed | UTC timestamp |

### 4. `weather_snapshots`
Zone or citywide rainfall observations used for sensorless and hybrid assessments.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | `Integer` | PK, Autoincrement | Snapshot ID |
| `zone` | `String(80)` | Not Null, Indexed | Zone name or `CITYWIDE` |
| `rainfall_mm_hr` | `Float` | Not Null | Rainfall intensity (mm/hr) |
| `rainfall_24h_mm` | `Float` | Not Null | Rolling 24h accumulation (mm) |
| `forecast_intensity` | `String(30)` | Not Null | `dry`, `light`, `moderate`, `heavy`, `extreme` |
| `is_simulated` | `Boolean` | Not Null, Default `True` | Simulated weather indicator |
| `recorded_at` | `DateTime` | Not Null, Indexed | UTC timestamp |

### 5. `risk_assessments`
Latest and historical explainable risk assessments per drain.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | `Integer` | PK, Autoincrement | Assessment ID |
| `drain_id` | `String(32)` | FK `drains.id`, Indexed | Target drain |
| `monitoring_mode` | `String(32)` | Not Null | `sensor_based`, `sensorless`, `hybrid`, `insufficient_evidence` |
| `risk_status` | `String(24)` | Not Null | `low`, `moderate`, `high`, `critical`, `unknown` |
| `risk_score` | `Float` | Nullable | `0-100`; **NULL when `risk_status == "unknown"`** |
| `blockage_probability` | `Float` | Nullable | `0.0-1.0`; **NULL when `risk_status == "unknown"`** |
| `confidence` | `Float` | Not Null | Evidence confidence `0.0-1.0` |
| `evidence_status` | `String(32)` | Not Null | `sufficient`, `partial`, `insufficient_evidence` |
| `cleaning_priority_score` | `Integer` | Not Null | `0-100` operational maintenance/inspection priority |
| `priority_tier` | `String(24)` | Not Null | `immediate`, `high`, `scheduled`, `inspect_to_verify`, `routine` |
| `explanation_summary` | `Text` | Not Null | Plain-English explanation of risk and evidence |
| `explanation_factors_json` | `Text` | Not Null | JSON array of structured evidence factors |
| `assessment_payload_json` | `Text` | Not Null | Full structured intelligence payload (`sensor_risk`, `sensorless_risk`, `combined_risk`, `suspected_cause`, `priority_breakdown`, `risk_explanation`) |
| `assessment_method` | `String(64)` | Not Null | Heuristic rule engine identifier |
| `assessed_at` | `DateTime` | Not Null, Indexed | UTC timestamp |

### 6. `alerts`
Early-warning alerts generated from sensor anomalies, sensorless hazards, or critical evidence gaps.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | `Integer` | PK, Autoincrement | Alert ID |
| `drain_id` | `String(32)` | FK `drains.id`, Indexed | Target drain |
| `alert_type` | `String(40)` | Not Null | `blockage_detected`, `waterlogging_imminent`, `sensorless_hazard`, `evidence_gap_inspection`, `sensor_offline` |
| `severity` | `String(20)` | Not Null | `info`, `warning`, `high`, `critical` |
| `title` | `String(160)` | Not Null | Short alert title |
| `message` | `Text` | Not Null | Detailed alert explanation |
| `monitoring_mode` | `String(32)` | Not Null | Mode that triggered the alert |
| `status` | `String(20)` | Not Null, Default `active` | `active`, `acknowledged`, `resolved` |
| `is_simulated_trigger` | `Boolean` | Not Null, Default `False` | Whether triggered by simulated telemetry |
| `created_at` | `DateTime` | Not Null, Indexed | UTC timestamp |
| `resolved_at` | `DateTime` | Nullable | Resolution timestamp |

### 7. `maintenance_tasks`
Work orders with before-and-after maintenance evidence.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | `Integer` | PK, Autoincrement | Task ID |
| `drain_id` | `String(32)` | FK `drains.id`, Indexed | Target drain |
| `title` | `String(160)` | Not Null | Task summary |
| `description` | `Text` | Not Null | Instructions / context |
| `priority_score_at_creation` | `Integer` | Not Null | Snapshot of cleaning priority score |
| `status` | `String(20)` | Not Null, Default `pending` | `pending`, `in_progress`, `completed`, `verified` |
| `assigned_team` | `String(80)` | Not Null | Crew identifier |
| `before_notes` | `Text` | Nullable | Pre-cleaning condition notes |
| `before_photo_url` | `String(255)` | Nullable | Pre-cleaning photo URL |
| `before_water_level_cm` | `Float` | Nullable | Pre-cleaning water level |
| `after_notes` | `Text` | Nullable | Post-cleaning condition notes |
| `after_photo_url` | `String(255)` | Nullable | Post-cleaning photo URL |
| `after_water_level_cm` | `Float` | Nullable | Post-cleaning water level |
| `evidence_comparison_json` | `Text` | Nullable | Persisted OpenCV before/after photo comparison summary |
| `created_at` | `DateTime` | Not Null | UTC timestamp |
| `updated_at` | `DateTime` | Not Null | UTC timestamp |
| `completed_at` | `DateTime` | Nullable | Completion UTC timestamp |

### 8. `simulation_state`
Singleton state table (`id = 1`) for the IoT & weather scenario simulator.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | `Integer` | PK | Always `1` |
| `active_scenario` | `String(64)` | Not Null | Current scenario identifier |
| `rainfall_mm_hr` | `Float` | Not Null | Simulated citywide rainfall intensity |
| `tick_count` | `Integer` | Not Null, Default `0` | Number of simulation steps executed |
| `is_running` | `Boolean` | Not Null, Default `False` | Auto-simulation toggle |
| `last_tick_at` | `DateTime` | Not Null | Last simulation step timestamp |
| `notes` | `Text` | Not Null | Human-readable scenario description |
