# FLOODLINE – System Architecture (METANOIA 2026 Hackathon Prototype)

## 1. Overview
**FLOODLINE** is an Intelligent Urban Drainage Monitoring, Blockage Detection, and Early-Warning prototype designed to surface drainage blockages and waterlogging hazards *before* street-level flooding occurs.

Because real-world urban drainage networks rarely have 100% IoT sensor coverage, FLOODLINE explicitly supports **dual-mode monitoring** and **unknown-state safety**:
1. **Sensor-Based Monitoring (`sensor_based`)**: Evaluates simulated IoT telemetry (water level, flow rate, turbidity, rainfall, battery) with explicit `is_simulated: true` indicators.
2. **Sensorless Monitoring (`sensorless`)**: Evaluates drains lacking active sensors using citizen reports (with uploaded photo evidence), zone rainfall intensity, historical incident frequency, elevation susceptibility, and spatial correlation with nearby downstream/upstream drains.
3. **Hybrid Monitoring (`hybrid`)**: Fuses simulated sensor telemetry with citizen reports when both are present.
4. **Insufficient Evidence Guard (`insufficient_evidence`)**: Locations with neither active sensor readings nor citizen reports (and no decisive local evidence) are **never** classified as safe/zero-risk. They are assigned `risk_status: "unknown"`, `risk_score: null`, and flagged for field inspection (`priority_tier: "inspect_to_verify"`).

> **Honesty & Prototype Scope Notice**: All IoT telemetry and demonstration drainage locations in this prototype are simulated/synthetic (`is_simulated=true`, `is_demo_location=true`). The blockage detection and priority scoring engine uses transparent, deterministic rule-based heuristics and spatial interpolation—not a trained machine learning model.

---

## 2. High-Level Architecture

```
+-------------------------------------------------------------------+
|                   Frontend Dashboard (frontend/)                   |
|  - Interactive City Drain Map & Mode Badges (Sensor / Sensorless) |
|  - Explainable Risk Cards & Unknown-Evidence Indicators           |
|  - Citizen Report Submission (Photo Upload + Geolocation/Drain)   |
|  - Cleaning Priority Queue (0-100) & Before/After Task Evidence   |
|  - Simulation Scenario Controller & Historical Analytics Charts   |
+---------------------------------+---------------------------------+
                                  | REST / JSON + Multipart Form
                                  v
+-------------------------------------------------------------------+
|                     FastAPI Backend (backend/app/)                |
|  +-----------------+  +-------------------+  +-----------------+  |
|  | Routers (API)   |  | Intelligence      |  | Simulation      |  |
|  | - drains        |->| Service           |<-| Engine          |  |
|  | - readings      |  | - Sensor rules    |  | - Scenarios     |  |
|  | - reports       |  | - Sensorless rules|  | - Synthetic IoT |  |
|  | - intelligence  |  | - Priority 0-100  |  | - Rainfall wave |  |
|  | - maintenance   |  | - Explainability  |  +-----------------+  |
|  | - alerts        |  +---------+---------+                       |
|  | - simulation    |            |                                 |
|  +--------+--------+            v                                 |
|           |          +-------------------+                        |
|           +--------->| SQLite +          |  +------------------+  |
|                      | SQLAlchemy ORM    |  | Local File Store |  |
|                      | (floodline.db)    |  | backend/uploads/ |  |
|                      +-------------------+  +------------------+  |
+-------------------------------------------------------------------+
```

---

## 3. Folder Structure

```text
The Floodline/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI app, CORS, static uploads & frontend mount, lifespan seed
│   │   ├── config.py            # Environment & path settings
│   │   ├── database.py          # SQLAlchemy engine, SessionLocal, Base, get_db
│   │   ├── models/              # SQLAlchemy ORM tables
│   │   ├── schemas/             # Pydantic v2 request/response contracts
│   │   ├── routers/             # Modular FastAPI routers matching API_CONTRACT.md
│   │   ├── services/            # Intelligence engine, maintenance priority, alert lifecycle, seed data
│   │   └── simulation/          # Synthetic IoT & weather scenario engine
│   ├── uploads/                 # Persistent uploaded citizen & before/after maintenance photos
│   ├── tests/                   # Pytest API & domain logic integration tests
│   └── requirements.txt
├── frontend/                    # Integrated HTML5/CSS3/ES6 modular dashboard
├── docs/
│   ├── API_CONTRACT.md
│   ├── DATABASE_SCHEMA.md
│   └── SYSTEM_ARCHITECTURE.md
└── README.md
```

---

## 4. Module Responsibilities
1. **Backend Core (`database.py`, `models/`, `schemas/`, `routers/`)**: Persistent SQLite storage, strict Pydantic validation, CORS support, standardized error responses, multipart file uploads.
2. **Intelligence Engine (`services/intelligence.py`)**:
   - Computes explainable blockage detection using sensor level-vs-flow divergence (`high water level + low flow rate = likely clog`), turbidity spikes, rainfall stress, citizen reports, historical hotspots, and nearby drain propagation.
   - Enforces the **Missing Evidence Policy**: never returns `low`/`safe` or `risk_score: 0` when evidence is absent.
   - Calculates a **Cleaning Priority Score (0–100)** with itemized factor contributions.
3. **IoT Simulation Module (`simulation/engine.py`)**:
   - Generates realistic, clearly labeled simulated readings (`is_simulated=True`) across named hackathon demo scenarios (`normal_baseline`, `monsoon_surge`, `localized_plastic_clog`, `sensor_outage_sensorless_test`, `post_maintenance_recovery`).
4. **Frontend (`frontend/`)**:
   - Single-page operational command center consuming the documented REST APIs, displaying simulated-data banners, sensorless vs. sensor-based indicators, unknown-evidence warnings, explainable blockage reasoning, and before/after maintenance verification.
