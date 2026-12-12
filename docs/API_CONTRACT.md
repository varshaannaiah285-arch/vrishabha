# FLOODLINE – API Contract (v1.0)

Base URL: `http://localhost:8000`
Content-Type: `application/json` (except file upload endpoints using `multipart/form-data`).
All timestamps are ISO-8601 UTC strings.

---

## Core Conventions & Safety Semantics
1. **Simulated Data Transparency**: Sensor reading endpoints always include `is_simulated` (`boolean`) and `data_source` (`"simulated_iot"` or `"manual_input"`). Drain records include `is_demo_location` (`boolean`).
2. **Missing Evidence Policy**: When a drain has neither active sensor telemetry nor citizen reports (and insufficient local proxy evidence), endpoints return:
   - `monitoring_mode`: `"insufficient_evidence"`
   - `risk_status`: `"unknown"`
   - `risk_score`: `null` (never `0`)
   - `evidence_status`: `"insufficient_evidence"`
3. **Standard Error Format**:
   ```json
   {
     "error": {
       "code": "NOT_FOUND",
       "message": "Drain DRN-999 was not found."
     }
   }
   ```

---

## Endpoints

### 1. Health Check
- **`GET /api/health`**
  - **Response `200`**:
    ```json
    {
      "status": "ok",
      "service": "FLOODLINE API",
      "prototype_notice": "Hackathon prototype with simulated IoT telemetry and rule-based risk heuristics."
    }
    ```

### 2. Drainage Locations
- **`GET /api/drains`**
  - **Query params**: `zone` (optional), `monitoring_mode` (optional), `risk_status` (optional)
  - **Response `200`**: List of drains enriched with latest reading (if any) and latest risk assessment.
- **`POST /api/drains`**
  - **Body**: `{ "id"?: "DRN-009", "name": "...", "zone": "...", "latitude": 12.97, "longitude": 77.59, "drain_type": "storm_grate", "depth_cm": 150, "warning_level_cm": 95, "critical_level_cm": 125, "has_sensor": false, "sensor_id"?: null, "historical_incidents": 0, "elevation_m": 14.5 }`
  - **Response `201`**: Created drain + initial risk assessment (if no sensor/reports, automatically assessed as `unknown` / `insufficient_evidence`).
- **`GET /api/drains/{drain_id}`**
  - **Response `200`**: Full drain detail including `latest_reading`, `recent_readings`, `reports`, `risk_assessment`, `active_alerts`, `maintenance_tasks`.
  - **Response `404`**: Drain not found.

### 3. Sensor Readings (Simulated IoT)
- **`POST /api/readings`**
  - **Body**: `{ "drain_id": "DRN-001", "water_level_cm": 112.0, "flow_rate_lps": 4.2, "turbidity_ntu": 210.0, "rainfall_mm_hr": 38.0, "battery_pct": 88.0, "is_simulated": true, "data_source": "simulated_iot" }`
  - **Side effect**: Automatically recomputes the drain's risk assessment and updates alerts.
  - **Response `201`**: Stored reading with `is_simulated` flag and updated `risk_assessment`.
- **`GET /api/readings/latest`**
  - **Response `200`**: Latest reading per sensor-equipped drain, including `is_simulated`, `sensor_online`, and `simulated_badge` text.

### 4. Citizen Reports (Sensorless & Hybrid Evidence)
- **`POST /api/reports`**
  - **Accepts**: `multipart/form-data` (recommended when attaching a photo) OR `application/json` (via `/api/reports/json` or JSON body if no file). Standard `POST /api/reports` accepts `multipart/form-data` fields:
    - `drain_id` (optional string; if omitted and `latitude`/`longitude` provided, auto-matches nearest drain within 1.5 km)
    - `reporter_name` (optional string, default `"Anonymous Citizen"`)
    - `location_text` (required string)
    - `latitude` (optional float)
    - `longitude` (optional float)
    - `issue_type` (`surface_waterlogging` | `visible_trash_clog` | `overflowing_grate` | `foul_odor_stagnation` | `structural_damage`)
    - `severity_reported` (`low` | `moderate` | `high` | `critical`)
    - `description` (required string)
    - `photo` (optional image file: `.jpg`, `.jpeg`, `.png`, `.webp`)
  - **Side effect**: Saves uploaded photo under `backend/uploads/reports/`, recomputes risk assessment for matched drain (and nearby drains via spatial correlation), and generates alerts if needed.
  - **Response `201`**: Created report + `matched_drain_id` + updated `risk_assessment`.
- **`GET /api/reports`**
  - **Query params**: `drain_id` (optional), `status` (optional)
  - **Response `200`**: List of citizen reports newest-first with `photo_url`.

### 5. AI / Rule-Based Intelligence & Explainable Risk
- **`GET /api/intelligence/overview`**
  - **Response `200`**:
    - `summary`: `{ total_drains, sensor_based_count, sensorless_count, hybrid_count, unknown_evidence_count, critical_count, high_count, active_alerts_count, open_reports_count, pending_tasks_count }`
    - `weather`: current simulated rainfall context
    - `top_priorities`: top 5 drains by `cleaning_priority_score`
    - `historical_analytics`: `{ risk_distribution, mode_distribution, incident_by_zone, telemetry_trend }`
    - `methodology_notice`: explicit statement that scoring uses explainable rule-based heuristics and spatial correlation on simulated/demo data.
- **`GET /api/intelligence/risks`**
  - **Query params**: `monitoring_mode` (optional), `risk_status` (optional)
  - **Response `200`**: List of explainable risk assessments for every drain, including `sensor_risk`, `sensorless_risk`, `combined_risk`, `evidence_confidence`, `missing_evidence`, `suspected_cause`, `priority_breakdown`, `risk_explanation`, `recommended_action`, `explanation_summary`, and `explanation_factors`.
- **`POST /api/intelligence/evidence/compare`**
  - **Accepts**: `multipart/form-data` with `before_photo` and `after_photo` image files.
  - **Response `200`**: OpenCV visual comparison result containing `verdict` (`"Improvement detected"` | `"No clear improvement"` | `"Manual verification required"`), `human_verification_required: true`, `lighting_or_angle_shift_detected`, `metrics`, and `caveats`.

### 6. Maintenance Priority & Tasks (Before/After Evidence)
- **`GET /api/maintenance/priority`**
  - **Response `200`**: All drains ranked descending by `cleaning_priority_score` (`0–100`), including `priority_tier`, `risk_status`, `monitoring_mode`, `score_breakdown`, and `recommended_action`.
- **`GET /api/maintenance/tasks`**
  - **Query params**: `status` (optional), `drain_id` (optional)
  - **Response `200`**: List of maintenance tasks with `before_*` and `after_*` evidence fields.
- **`POST /api/maintenance/tasks`**
  - **Body**: `{ "drain_id": "DRN-002", "title": "...", "description": "...", "assigned_team": "Crew Alpha", "before_notes"?: "...", "before_water_level_cm"?: 118.0 }`
  - **Response `201`**: Created task.
- **`PATCH /api/maintenance/tasks/{task_id}`**
  - **Body**: Partial update `{ "status"?: "in_progress"|"completed"|"verified", "assigned_team"?: "...", "before_notes"?: "...", "before_photo_url"?: "...", "before_water_level_cm"?: 118.0, "after_notes"?: "...", "after_photo_url"?: "...", "after_water_level_cm"?: 22.0 }`
  - **Side effect**: When marked `completed` or `verified`, updates `drain.last_cleaned_at`, resolves open citizen reports / active blockage alerts if appropriate, and triggers risk reassessment.
  - **Response `200`**: Updated task.
- **`POST /api/maintenance/tasks/{task_id}/evidence`**
  - **Accepts**: `multipart/form-data` with `stage` (`"before"` | `"after"`), `notes` (optional), `water_level_cm` (optional), `photo` (optional image file).
  - **Response `200`**: Updated task with stored `/uploads/maintenance/...` photo URL.

### 7. Alerts
- **`GET /api/alerts`**
  - **Query params**: `status` (optional: `active` | `acknowledged` | `resolved`), `severity` (optional)
  - **Response `200`**: List of alerts newest-first with drain name and zone.
- **`PATCH /api/alerts/{alert_id}`**
  - **Body**: `{ "status": "acknowledged" | "resolved" }`
  - **Response `200`**: Updated alert.

### 8. IoT & Weather Simulation
- **`GET /api/simulation/status`**
  - **Response `200`**: Current `active_scenario`, `available_scenarios`, `rainfall_mm_hr`, `tick_count`, `is_running`, `last_tick_at`, `notes`, and explicit `is_simulated: true`.
- **`POST /api/simulation/scenario`**
  - **Body**: `{ "scenario": "normal_baseline" | "monsoon_surge" | "localized_plastic_clog" | "sensor_outage_sensorless_test" | "post_maintenance_recovery", "advance_tick"?: true }`
  - **Side effect**: Applies scenario conditions, generates new simulated readings (`is_simulated=True`), updates sensor online/offline states if applicable, updates rainfall snapshots, recomputes all drain risk assessments, and updates alerts.
  - **Response `200`**: Updated simulation status + summary of recalculated drain risks and generated alerts.
