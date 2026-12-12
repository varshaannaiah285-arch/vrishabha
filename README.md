# FLOODLINE — Intelligent Urban Drainage Monitoring, Blockage Detection & Early-Warning System

Built for the **METANOIA 2026 Hackathon**.

FLOODLINE identifies urban drainage blockages and waterlogging risks *before* street-level flooding occurs. It operates across **both** IoT sensor-equipped drains (using simulated telemetry) and sensorless drains (using citizen photo reports, rainfall context, historical incidents, and spatial correlation with nearby drains).

> **Prototype & Simulation Transparency**
> - All IoT sensor readings (`is_simulated: true`) and drainage locations (`is_demo_location: true`) are **simulated/demonstration data** for the hackathon prototype.
> - Risk scoring and blockage detection use **transparent, rule-based hydraulic heuristics, spatial fusion, and basic OpenCV photo comparison**—no unverified claims of live hardware deployment or trained ML models.
> - **Safety Policy on Missing Evidence**: A location without active sensor readings or citizen reports is **never** assumed safe; it is classified as `unknown` / `insufficient_evidence` with `risk_score: null` and surfaced for field verification.

---

## Repository Modules

1. **Integrated Backend & Dashboard (`backend/`, `frontend/`, `docs/`)**
   - FastAPI + SQLite/SQLAlchemy backend (`backend/app/main.py`)
   - Modular AI & Drainage Intelligence Layer (`backend/app/intelligence/`) using Pandas, NumPy, and OpenCV
   - Integrated Operations Dashboard (`frontend/`) served directly at `/`
   - Architecture, DB Schema, API Contract, and Intelligence docs (`docs/`)

2. **Standalone IoT Simulation & Sensor Health Engine (`floodline_sim/`, `scripts/`, `sample_outputs/`, `tests/`)**
   - Repeatable AR(1) + trend telemetry simulator (`floodline_sim/sensor_simulator.py`)
   - Sensor fault vs. blockage separation (`floodline_sim/sensor_health.py`)
   - Simulation Lab 9-scenario engine (`floodline_sim/scenario_engine.py`)
   - Maintenance state-machine & optional NetworkX propagation demo (`floodline_sim/maintenance.py`, `floodline_sim/network_sim.py`)

---

## Installation & Running Locally (Windows PowerShell)

1. **Install dependencies into `backend\.venv`:**
   ```powershell
   python -m venv backend\.venv
   backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
   ```

2. **Start the integrated FLOODLINE server (Dashboard + REST API):**
   ```powershell
   cd backend
   .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
   ```

3. **Open in browser:**
   - **Dashboard UI**: `http://127.0.0.1:8000/`
   - **Interactive API Docs (Swagger)**: `http://127.0.0.1:8000/docs`
   - **Health Check**: `http://127.0.0.1:8000/api/health`

*(Optional) To run the standalone `floodline_sim` simulation microservice separately:*
```powershell
pip install -r requirements.txt
uvicorn floodline_sim.api:app --reload --port 8001
```

---

## Running Automated Tests

From `backend/`:
```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

---

## Documentation
- [API Contract](docs/API_CONTRACT.md)
- [Database Schema](docs/DATABASE_SCHEMA.md)
- [Intelligence Module](docs/INTELLIGENCE_MODULE.md)
- [System Architecture](docs/SYSTEM_ARCHITECTURE.md)
