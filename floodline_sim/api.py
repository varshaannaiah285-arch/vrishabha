"""FastAPI application and Simulation Lab API contracts for FLOODLINE."""

from __future__ import annotations

from typing import Optional
from fastapi import FastAPI, HTTPException, Query

from .maintenance import MaintenanceWorkflowError
from .network_sim import simulate_network_propagation
from .scenario_engine import run_scenario
from .schemas import (
    AssignMaintenanceTaskRequest,
    CitizenReportInput,
    CreateMaintenanceTaskRequest,
    MaintenanceTask,
    NetworkSimulationResult,
    ScenarioRunResult,
    ScenarioType,
    SensorHealthState,
    SensorReading,
    SensorlessIncidentResult,
    SimulationEvent,
    TriggerScenarioRequest,
    UploadAfterPhotoRequest,
    VerifyMaintenanceTaskRequest,
)
from .sensorless import assess_sensorless_citizen_report
from .store import SimulationBackendStore

app = FastAPI(
    title="FLOODLINE IoT Simulation & Scenario Engine",
    description=(
        "Simulated IoT drainage sensors, sensor health diagnostics, Simulation Lab "
        "scenarios, sensorless citizen risk assessment, before-and-after maintenance "
        "workflow, and simplified NetworkX propagation demo."
    ),
    version="1.0.0",
)

store = SimulationBackendStore()


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok", "service": "floodline-iot-simulation"}


@app.get("/api/v1/simulation/scenarios")
def list_scenarios() -> dict[str, list[str]]:
    """List Simulation Lab scenarios and fault modes for frontend dropdowns."""
    return {
        "scenarios": [s.value for s in ScenarioType],
        "sensor_fault_modes": [
            SensorHealthState.DISCONNECTED.value,
            SensorHealthState.MISSING_READINGS.value,
            SensorHealthState.STUCK.value,
            SensorHealthState.ABNORMAL.value,
        ],
    }


@app.post("/api/v1/simulation/trigger", response_model=ScenarioRunResult)
def trigger_simulation(request: TriggerScenarioRequest) -> ScenarioRunResult:
    """Trigger a repeatable Simulation Lab scenario and store readings + events."""
    result = run_scenario(request)
    store.save_scenario_run(result)
    return result


@app.get("/api/v1/simulation/runs/{scenario_run_id}", response_model=ScenarioRunResult)
def get_scenario_run(scenario_run_id: str) -> ScenarioRunResult:
    if scenario_run_id not in store.scenario_runs:
        raise HTTPException(status_code=404, detail=f"Scenario run '{scenario_run_id}' not found.")
    return store.scenario_runs[scenario_run_id]


@app.get("/api/v1/readings", response_model=list[SensorReading])
def get_stored_readings(
    drain_id: Optional[str] = Query(default=None),
    limit: int = Query(default=200, ge=1, le=2000),
) -> list[SensorReading]:
    return store.get_readings(drain_id=drain_id, limit=limit)


@app.get("/api/v1/events", response_model=list[SimulationEvent])
def get_stored_events(
    drain_id: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=1000),
) -> list[SimulationEvent]:
    return store.get_events(drain_id=drain_id, limit=limit)


@app.post("/api/v1/sensorless/reports", response_model=SensorlessIncidentResult)
def submit_sensorless_report(report: CitizenReportInput) -> SensorlessIncidentResult:
    """Assess a citizen blockage report at a sensorless drain without fake readings."""
    incident = assess_sensorless_citizen_report(report)
    store.save_sensorless_incident(incident)
    return incident


@app.post("/api/v1/maintenance/tasks", response_model=MaintenanceTask)
def create_maintenance_task(payload: CreateMaintenanceTaskRequest) -> MaintenanceTask:
    try:
        return store.maintenance.create_task(
            drain_id=payload.drain_id,
            has_sensor=payload.has_sensor,
            sensor_id=payload.sensor_id,
            before_photo_uri=payload.before_photo_uri,
            uploaded_by=payload.uploaded_by,
            caption=payload.caption,
            notes=payload.notes,
        )
    except MaintenanceWorkflowError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/v1/maintenance/tasks", response_model=list[MaintenanceTask])
def list_maintenance_tasks() -> list[MaintenanceTask]:
    return store.maintenance.list_tasks()


@app.get("/api/v1/maintenance/tasks/{task_id}", response_model=MaintenanceTask)
def get_maintenance_task(task_id: str) -> MaintenanceTask:
    try:
        return store.maintenance.get_task(task_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/v1/maintenance/tasks/{task_id}/assign", response_model=MaintenanceTask)
def assign_maintenance_task(task_id: str, payload: AssignMaintenanceTaskRequest) -> MaintenanceTask:
    try:
        return store.maintenance.assign_task(task_id, payload.assigned_to)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except MaintenanceWorkflowError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/v1/maintenance/tasks/{task_id}/start", response_model=MaintenanceTask)
def start_maintenance_task(task_id: str) -> MaintenanceTask:
    try:
        return store.maintenance.start_task(task_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except MaintenanceWorkflowError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/v1/maintenance/tasks/{task_id}/after-photo", response_model=MaintenanceTask)
def upload_after_photo(task_id: str, payload: UploadAfterPhotoRequest) -> MaintenanceTask:
    """Upload after-cleaning photo. Does NOT auto-verify the task."""
    try:
        return store.maintenance.upload_after_photo(
            task_id=task_id,
            after_photo_uri=payload.after_photo_uri,
            uploaded_by=payload.uploaded_by,
            caption=payload.caption,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except MaintenanceWorkflowError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/v1/maintenance/tasks/{task_id}/submit", response_model=MaintenanceTask)
def submit_maintenance_for_verification(task_id: str) -> MaintenanceTask:
    try:
        return store.maintenance.submit_for_verification(task_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except MaintenanceWorkflowError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/v1/maintenance/tasks/{task_id}/verify", response_model=MaintenanceTask)
def verify_maintenance_task(task_id: str, payload: VerifyMaintenanceTaskRequest) -> MaintenanceTask:
    try:
        return store.maintenance.review_and_decide(
            task_id=task_id,
            reviewer_id=payload.reviewer_id,
            approved=payload.approved,
            comments=payload.comments,
            reviewer_role=payload.reviewer_role,
            visual_clearance_score=payload.visual_clearance_score,
            intelligence_notes=payload.intelligence_notes,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except MaintenanceWorkflowError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/v1/network/simulate", response_model=NetworkSimulationResult)
def simulate_drainage_network(
    blocked_segment_id: str = Query(default="DRAIN-M1"),
    blockage_factor: float = Query(default=0.70, ge=0.0, le=1.0),
    rainfall_mm_hr: float = Query(default=28.0, ge=0.0, le=250.0),
) -> NetworkSimulationResult:
    """Run simplified NetworkX drainage propagation demo (not a real hydraulic model)."""
    return simulate_network_propagation(
        blocked_segment_id=blocked_segment_id,
        blockage_factor=blockage_factor,
        rainfall_mm_hr=rainfall_mm_hr,
    )
