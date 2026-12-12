"""Comprehensive pytest suite for FLOODLINE IoT Simulation & Scenario Engine."""

from __future__ import annotations

from fastapi.testclient import TestClient
import pytest

from floodline_sim.api import app, store
from floodline_sim.maintenance import MaintenanceWorkflowError, MaintenanceWorkflowManager
from floodline_sim.network_sim import simulate_network_propagation
from floodline_sim.scenario_engine import run_scenario
from floodline_sim.schemas import (
    CitizenReportInput,
    DrainagePattern,
    EventClassification,
    MaintenanceState,
    ScenarioType,
    SensorHealthState,
    TriggerScenarioRequest,
)
from floodline_sim.sensor_health import assess_sensor_health, inject_sensor_fault
from floodline_sim.sensor_simulator import get_drain_location, simulate_sensor_series
from floodline_sim.sensorless import assess_sensorless_citizen_report


@pytest.fixture(autouse=True)
def _clean_store():
    store.clear()
    yield
    store.clear()


def test_normal_readings_simulated_and_repeatable() -> None:
    drain = get_drain_location("DRAIN-A1")
    run1 = simulate_sensor_series(drain, DrainagePattern.NORMAL, steps=24, seed=42)
    run2 = simulate_sensor_series(drain, DrainagePattern.NORMAL, steps=24, seed=42)

    assert len(run1) == 24
    assert run1 == run2
    for r in run1:
        assert r.is_simulated is True
        assert r.data_source == "iot_simulation"
        assert r.simulation_tag == "SIMULATED"
        assert r.water_level_cm is not None and 15.0 <= r.water_level_cm <= 35.0
        assert r.flow_rate_lps is not None and 30.0 <= r.flow_rate_lps <= 50.0


def test_gradual_water_level_rise() -> None:
    drain = get_drain_location("DRAIN-A1")
    series = simulate_sensor_series(drain, DrainagePattern.GRADUAL_RISE, steps=24, seed=42)
    first_quarter = sum(r.water_level_cm for r in series[:4]) / 4
    last_quarter = sum(r.water_level_cm for r in series[-4:]) / 4
    assert last_quarter - first_quarter > 35.0


def test_reduced_flow_scenario() -> None:
    res = run_scenario(TriggerScenarioRequest(scenario=ScenarioType.REDUCED_FLOW, steps=24, seed=42))
    assert res.events[0].early_warning_detected is True
    assert res.events[0].classification == EventClassification.EARLY_WARNING
    first_flow = res.readings[0].flow_rate_lps
    last_flow = res.readings[-1].flow_rate_lps
    assert first_flow is not None and last_flow is not None
    assert last_flow < first_flow * 0.55


def test_heavy_rainfall_high_flow_distinguished_from_blockage() -> None:
    res = run_scenario(TriggerScenarioRequest(scenario=ScenarioType.HEAVY_RAINFALL, steps=24, seed=42))
    assert res.events[0].classification == EventClassification.HEAVY_RAINFALL_LOAD
    max_rain = max(r.rainfall_mm_hr for r in res.readings if r.rainfall_mm_hr is not None)
    max_flow = max(r.flow_rate_lps for r in res.readings if r.flow_rate_lps is not None)
    assert max_rain > 60.0
    assert max_flow > 75.0  # Unblocked drain carries high storm flow


def test_severe_blockage_and_network_propagation() -> None:
    res = run_scenario(
        TriggerScenarioRequest(scenario=ScenarioType.SEVERE_BLOCKAGE, drain_id="DRAIN-B2", steps=24, seed=42)
    )
    evt = res.events[0]
    assert evt.classification == EventClassification.SEVERE_BLOCKAGE
    assert evt.severity == "critical"
    assert res.summary_stats["peak_water_level_cm"] > res.drain_locations[0].max_capacity_cm * 0.70
    assert res.summary_stats["min_flow_rate_lps"] < 10.0

    assert res.network_simulation is not None
    assert (
        res.network_simulation.simulation_label
        == "SIMPLIFIED_SIMULATION_NOT_REAL_HYDRAULIC_MODEL"
    )
    assert "DRAIN-C3" in res.network_simulation.affected_downstream_segments
    downstream = next(s for s in res.network_simulation.segments if s.segment_id == "DRAIN-C3")
    assert downstream.status == "starved_downstream"
    assert downstream.downstream_flow_deficit_lps > 0


@pytest.mark.parametrize(
    "fault_mode",
    [
        SensorHealthState.DISCONNECTED,
        SensorHealthState.MISSING_READINGS,
        SensorHealthState.STUCK,
        SensorHealthState.ABNORMAL,
    ],
)
def test_sensor_failure_classified_as_fault_never_blockage(fault_mode: SensorHealthState) -> None:
    drain = get_drain_location("DRAIN-A1")
    clean = simulate_sensor_series(drain, DrainagePattern.NORMAL, steps=24, seed=42)
    faulty = inject_sensor_fault(clean, fault_state=fault_mode, seed=42)
    assessment = assess_sensor_health(faulty, drain)

    assert assessment.health_state == fault_mode
    assert assessment.classification == EventClassification.SENSOR_FAULT
    assert assessment.is_sensor_fault is True
    assert assessment.is_drainage_blockage is False

    # Also verify via Simulation Lab trigger
    sim_res = run_scenario(
        TriggerScenarioRequest(
            scenario=ScenarioType.SENSOR_FAILURE,
            drain_id="DRAIN-A1",
            fault_mode=fault_mode,
            seed=42,
        )
    )
    assert sim_res.events[0].classification == EventClassification.SENSOR_FAULT
    assert sim_res.events[0].is_sensor_fault is True


def test_sensorless_incident_never_generates_fake_readings() -> None:
    sensorless_drain = get_drain_location("DRAIN-SL1")
    assert sensorless_drain.has_sensor is False
    with pytest.raises(ValueError, match="no physical sensor"):
        simulate_sensor_series(sensorless_drain, DrainagePattern.NORMAL)

    report = CitizenReportInput(
        drain_id="DRAIN-SL1",
        location_name="Old Bazaar Lane Open Drain",
        latitude=12.9695,
        longitude=77.6104,
        photo_uri="uploads/citizen/bazaar-blocked.jpg",
        description="Drain grate completely blocked with plastic debris and standing water.",
        rainfall_mm_hr=42.0,
        historical_blockage_count=4,
        days_since_last_cleaning=65,
    )
    result = assess_sensorless_citizen_report(report)
    assert result.has_sensor is False
    assert result.sensor_id is None
    assert result.sensor_readings == []
    assert result.risk_score >= 0.70
    assert result.risk_level in {"high", "critical"}

    sim_res = run_scenario(TriggerScenarioRequest(scenario=ScenarioType.SENSORLESS_CITIZEN_REPORT))
    assert sim_res.readings == []
    assert len(sim_res.sensorless_incidents) == 1
    assert sim_res.sensorless_incidents[0].sensor_readings == []


def test_maintenance_before_and_after_workflow() -> None:
    mgr = MaintenanceWorkflowManager()

    # 1 & 2: Capture before photo & create task ID
    task = mgr.create_task(
        drain_id="DRAIN-A1",
        has_sensor=True,
        sensor_id="SENS-A1-01",
        before_photo_uri="uploads/mnt/a1-before.jpg",
    )
    assert task.state == MaintenanceState.PENDING
    assert task.before_photo is not None

    # 3: Assign -> In Progress
    mgr.assign_task(task.task_id, "crew-north-02")
    assert task.state == MaintenanceState.ASSIGNED
    mgr.start_task(task.task_id)
    assert task.state == MaintenanceState.IN_PROGRESS

    # 4: Upload after photo -> MUST NOT auto-verify!
    mgr.upload_after_photo(task.task_id, "uploads/mnt/a1-after.jpg")
    assert task.state == MaintenanceState.IN_PROGRESS
    assert task.after_photo is not None

    # 5: Attach before & after sensor readings (only because sensor exists)
    drain = get_drain_location("DRAIN-A1")
    before_readings = simulate_sensor_series(drain, DrainagePattern.PARTIAL_BLOCKAGE, steps=6, seed=10)
    after_readings = simulate_sensor_series(drain, DrainagePattern.NORMAL, steps=6, seed=11)
    mgr.attach_sensor_snapshots(task.task_id, before_readings=before_readings, after_readings=after_readings)
    assert task.before_sensor_snapshot is not None
    assert task.after_sensor_snapshot is not None

    # 6: Submit for verification -> Awaiting Verification
    mgr.submit_for_verification(task.task_id)
    assert task.state == MaintenanceState.AWAITING_VERIFICATION

    # 7: Intelligence + authorized human reviewer -> Verified
    verified = mgr.review_and_decide(
        task.task_id,
        reviewer_id="insp-ravi-09",
        approved=True,
        comments="Visual inspection and post-cleaning telemetry confirm restored flow.",
        visual_clearance_score=0.95,
    )
    assert verified.state == MaintenanceState.VERIFIED
    assert verified.intelligence_assessment is not None
    assert verified.intelligence_assessment.hydraulic_recovery_score is not None
    assert verified.human_review is not None and verified.human_review.approved is True

    # Also test rejection + sensorless maintenance guard
    sl_task = mgr.create_task(
        drain_id="DRAIN-SL1",
        has_sensor=False,
        before_photo_uri="uploads/mnt/sl1-before.jpg",
    )
    mgr.start_task(sl_task.task_id)
    mgr.upload_after_photo(sl_task.task_id, "uploads/mnt/sl1-after.jpg")
    with pytest.raises(MaintenanceWorkflowError, match="sensorless"):
        mgr.attach_sensor_snapshots(sl_task.task_id, before_readings=before_readings)
    mgr.submit_for_verification(sl_task.task_id)
    rejected = mgr.review_and_decide(
        sl_task.task_id,
        reviewer_id="insp-ravi-09",
        approved=False,
        comments="Silt still visible near outlet grate; re-clean required.",
        visual_clearance_score=0.40,
    )
    assert rejected.state == MaintenanceState.REJECTED


def test_multiple_simultaneous_incidents_and_fastapi_endpoints() -> None:
    client = TestClient(app)

    scenarios_resp = client.get("/api/v1/simulation/scenarios")
    assert scenarios_resp.status_code == 200
    assert "multiple_simultaneous_incidents" in scenarios_resp.json()["scenarios"]

    trigger_resp = client.post(
        "/api/v1/simulation/trigger",
        json={"scenario": "multiple_simultaneous_incidents", "steps": 16, "seed": 99},
    )
    assert trigger_resp.status_code == 200
    body = trigger_resp.json()
    assert body["is_simulated"] is True
    assert len(body["events"]) == 4
    assert body["summary_stats"]["sensor_faults_detected"] == 1
    assert body["summary_stats"]["sensorless_incidents"] == 1
    assert body["network_simulation"] is not None

    # Verify stored readings and events via API
    readings_resp = client.get("/api/v1/readings?limit=100")
    assert readings_resp.status_code == 200
    assert len(readings_resp.json()) == len(body["readings"])

    events_resp = client.get("/api/v1/events?limit=50")
    assert events_resp.status_code == 200
    assert len(events_resp.json()) == 4

    # Network simulation endpoint
    net_resp = client.get("/api/v1/network/simulate?blocked_segment_id=DRAIN-M1&blockage_factor=0.75")
    assert net_resp.status_code == 200
    assert net_resp.json()["simulation_label"] == "SIMPLIFIED_SIMULATION_NOT_REAL_HYDRAULIC_MODEL"
