# FLOODLINE – IoT Simulation, Sensor Health, Maintenance & Scenario Engine

Repeatable Python + FastAPI simulation engine for **FLOODLINE**, built to demonstrate how urban drainage conditions evolve over time, how early warnings are detected, how sensor faults are separated from real blockages, how sensorless locations rely on citizen & rainfall evidence, and how before-and-after maintenance verification works.

## Features Implemented

1. **Simulated IoT Sensors (`floodline_sim/sensor_simulator.py`)**
   - Physically coherent, seeded AR(1) + trend time-series for `water_level_cm`, `flow_rate_lps`, and `rainfall_mm_hr`.
   - Patterns: `normal`, `gradual_rise`, `reduced_flow`, `partial_blockage`, `severe_blockage`, `heavy_rainfall`, `rapid_water_rise`.
   - Every reading is explicitly tagged with `is_simulated: true`, `data_source: "iot_simulation"`, and `simulation_tag: "SIMULATED"`.
   - Refuses to generate sensor readings for sensorless drains (`has_sensor=False`).

2. **Sensor Health Simulation (`floodline_sim/sensor_health.py`)**
   - Fault modes: `normal`, `disconnected`, `missing_readings`, `stuck`, `abnormal`.
   - Always classifies faulty telemetry as `sensor_fault` (`is_sensor_fault: true`, `is_drainage_blockage: false`), never as a drainage blockage.

3. **Simulation Lab Scenario Engine (`floodline_sim/scenario_engine.py`)**
   - Repeatable scenarios (deterministic via `seed` and `start_time`):
     - `normal`
     - `partial_blockage`
     - `severe_blockage`
     - `heavy_rainfall`
     - `rapid_water_rise`
     - `reduced_flow`
     - `sensor_failure`
     - `sensorless_citizen_report`
     - `multiple_simultaneous_incidents`

4. **Sensorless Citizen Report Engine (`floodline_sim/sensorless.py`)**
   - Combines citizen photo URI, geolocation, description cues, rainfall intensity, historical blockage count, and days since last cleaning.
   - Guarantees `has_sensor: false`, `sensor_id: null`, and `sensor_readings: []` (never fabricates readings).

5. **Before-and-After Maintenance Workflow (`floodline_sim/maintenance.py`)**
   - Enforces exact states: `Pending` → `Assigned` → `In Progress` → `Awaiting Verification` → `Verified` / `Rejected`.
   - Uploading an after-cleaning photo keeps the task in `In Progress` (never auto-verifies).
   - Attaches before/after sensor snapshots only when `has_sensor=True`.
   - Requires intelligence assessment + authorized human reviewer decision to reach `Verified` or `Rejected`.

6. **Optional Simplified NetworkX Drainage Propagation (`floodline_sim/network_sim.py`)**
   - Models connected upstream/downstream drain segments using `networkx.DiGraph`.
   - Explicitly labeled `SIMPLIFIED_SIMULATION_NOT_REAL_HYDRAULIC_MODEL` (demonstration only, not a municipal SWMM/hydraulic model).

7. **FastAPI Integration (`floodline_sim/api.py` & `floodline_sim/schemas.py`)**
   - Ready-to-integrate Pydantic contracts and REST endpoints for frontend Simulation Lab controls, AI team DataFrame/JSON outputs, and backend event/reading storage (`floodline_sim/store.py`).

## Installation

```powershell
cd "C:\Users\mahis\OneDrive\Desktop\THE FLOODLINE"
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Running the FastAPI Server

```powershell
uvicorn floodline_sim.api:app --reload --port 8000
```

Interactive API docs will be available at `http://127.0.0.1:8000/docs`.

### Key API Endpoints

- `GET /health` — Service health check
- `GET /api/v1/simulation/scenarios` — List Simulation Lab scenarios and sensor fault modes
- `POST /api/v1/simulation/trigger` — Trigger a repeatable scenario and persist readings + events
- `GET /api/v1/readings` — Query stored simulated readings
- `GET /api/v1/events` — Query stored scenario events
- `POST /api/v1/sensorless/reports` — Assess a sensorless citizen report
- `POST /api/v1/maintenance/tasks` — Create maintenance task with before-cleaning photo
- `POST /api/v1/maintenance/tasks/{task_id}/assign` — Assign task
- `POST /api/v1/maintenance/tasks/{task_id}/start` — Mark task `In Progress`
- `POST /api/v1/maintenance/tasks/{task_id}/after-photo` — Upload after-cleaning photo (does not auto-verify)
- `POST /api/v1/maintenance/tasks/{task_id}/submit` — Move to `Awaiting Verification`
- `POST /api/v1/maintenance/tasks/{task_id}/verify` — Intelligence + human reviewer decision (`Verified` / `Rejected`)
- `GET /api/v1/network/simulate` — Simplified NetworkX blockage propagation demo

## Generating Sample Scenario Outputs

```powershell
python scripts/generate_sample_outputs.py
```

This populates `sample_outputs/` with JSON outputs for all 9 scenarios, a summary index, and a completed maintenance workflow trace.

## Running Tests

```powershell
pytest -v
```
