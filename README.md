# FLOODLINE — Intelligent Urban Drainage Monitoring, Blockage Detection & Early-Warning System

Built for the **METANOIA 2026 Hackathon**.

FLOODLINE identifies urban drainage blockages and waterlogging risks *before* street-level flooding occurs. It operates across **both** IoT sensor-equipped drains (using simulated telemetry) and sensorless drains (using citizen photo reports, rainfall context, historical incidents, and spatial correlation with nearby drains).

> **Prototype & Simulation Transparency**
> - All IoT sensor readings (`is_simulated: true`) and drainage locations (`is_demo_location: true`) are **simulated/demonstration data** for the hackathon prototype.
> - Risk scoring and blockage detection use **transparent, rule-based hydraulic heuristics and spatial fusion**—no unverified claims of live hardware deployment or trained ML models.
> - **Safety Policy on Missing Evidence**: A location without active sensor readings or citizen reports is **never** assumed safe; it is classified as `unknown` / `insufficient_evidence` with `risk_score: null` and surfaced for field verification.

---

## Folder Structure

```text
The Floodline/
├── backend/
│   ├── app/
│   │   ├── main.py             # FastAPI app, CORS, static uploads & frontend mount
│   │   ├── config.py           # Paths, DB URL, upload validation settings
│   │   ├── database.py         # SQLAlchemy engine & SQLite session management
│   │   ├── models/             # ORM tables (drains, readings, reports, risks, alerts, tasks, sim)
│   │   ├── schemas/            # Pydantic v2 contracts
│   │   ├── routers/            # REST API routers
│   │   ├── services/           # Intelligence engine, serializers, initial demo seed
│   │   └── simulation/         # Scenario-based synthetic IoT & rainfall generator
│   ├── uploads/                # Persistent uploaded citizen & before/after maintenance photos
│   ├── tests/                  # Automated pytest suite
│   └── requirements.txt
├── frontend/                   # Integrated HTML/CSS/ES6 dashboard served at `/`
├── docs/
│   ├── API_CONTRACT.md
│   ├── DATABASE_SCHEMA.md
│   └── SYSTEM_ARCHITECTURE.md
└── README.md
```

---

## Installation & Running Locally (Windows PowerShell)

1. **Create and activate virtual environment (from repo root):**
   ```powershell
   python -m venv backend\.venv
   backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
   ```

2. **Start the integrated FLOODLINE backend + frontend server:**
   ```powershell
   cd backend
   .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
   ```

3. **Open in browser:**
   - Dashboard UI: `http://127.0.0.1:8000/`
   - Interactive OpenAPI Docs (Swagger): `http://127.0.0.1:8000/docs`
   - Health Check: `http://127.0.0.1:8000/api/health`

---

## Running Automated Tests

From the `backend/` directory:
```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

Expected output: all 7 integration tests in `tests/test_floodline.py` pass, verifying:
- Health check and integrated frontend HTML serving
- Missing-evidence safety policy (`unknown` / `insufficient_evidence`, `risk_score: null`)
- Sensor-based blockage detection (`SIMULATED IOT DATA` indicator + explainable factors)
- Sensorless citizen report submission with photo upload and nearest-drain coordinate matching
- Simulation scenario switching (`monsoon_surge`, `sensor_outage_sensorless_test`, `post_maintenance_recovery`)
- Maintenance priority ranking (`0–100`) and before-and-after photo evidence workflow
- Standardized 404/422 error responses

---

## Documentation
- [API Contract](docs/API_CONTRACT.md)
- [Database Schema](docs/DATABASE_SCHEMA.md)
- [System Architecture](docs/SYSTEM_ARCHITECTURE.md)
