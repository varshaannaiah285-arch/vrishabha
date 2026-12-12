import os
import sys
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))


@pytest.fixture()
def client(tmp_path, monkeypatch):
    db_path = tmp_path / "test_floodline.db"
    monkeypatch.setenv("FLOODLINE_DATABASE_URL", f"sqlite:///{db_path.as_posix()}")

    # Reload config/database/main with isolated test DB
    import importlib
    import app.config as config
    import app.database as database
    import app.main as main_mod

    importlib.reload(config)
    importlib.reload(database)
    import app.models.entities as entities
    importlib.reload(entities)
    import app.models as models
    importlib.reload(models)
    import app.services.intelligence as intelligence
    importlib.reload(intelligence)
    import app.simulation.engine as sim_engine
    importlib.reload(sim_engine)
    import app.services.seed as seed
    importlib.reload(seed)
    importlib.reload(main_mod)

    with TestClient(main_mod.app) as test_client:
        yield test_client


def test_health_and_frontend_served(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert "simulated" in body["prototype_notice"].lower()

    page = client.get("/")
    assert page.status_code == 200
    assert "VRISHABHA" in page.text or "FLOODLINE" in page.text


def test_missing_evidence_is_never_marked_safe(client):
    # Create an unmonitored drain with no sensor and no reports
    res = client.post(
        "/api/drains",
        json={
            "name": "Demo: Unmonitored Blind Spot Z9",
            "zone": "Outer Suburb",
            "latitude": 12.999,
            "longitude": 77.625,
            "drain_type": "storm_grate",
            "depth_cm": 140,
            "warning_level_cm": 85,
            "critical_level_cm": 115,
            "has_sensor": False,
            "historical_incidents": 0,
        },
    )
    assert res.status_code == 201
    drain = res.json()
    assess = drain["risk_assessment"]
    assert assess["monitoring_mode"] == "insufficient_evidence"
    assert assess["risk_status"] == "unknown"
    assert assess["risk_score"] is None
    assert assess["blockage_probability"] is None
    assert assess["evidence_status"] == "insufficient_evidence"
    assert assess["cleaning_priority_score"] >= 40
    assert assess["priority_tier"] == "inspect_to_verify"
    assert assess["sensor_risk"]["available"] is False
    assert assess["sensorless_risk"]["available"] is False
    assert assess["combined_risk"]["status"] == "unknown"
    assert assess["combined_risk"]["score"] is None
    assert assess["suspected_cause"]["category"] == "unknown_or_insufficient_evidence"
    assert len(assess["missing_evidence"]) >= 2
    assert len(assess["priority_breakdown"]["factors"]) == 6


def test_sensor_based_blockage_detection_and_simulated_badge(client):
    res = client.post(
        "/api/readings",
        json={
            "drain_id": "DRN-001",
            "water_level_cm": 128.0,
            "flow_rate_lps": 1.8,
            "turbidity_ntu": 290.0,
            "rainfall_mm_hr": 32.0,
            "battery_pct": 88.0,
            "is_simulated": True,
            "data_source": "simulated_iot",
        },
    )
    assert res.status_code == 201
    payload = res.json()
    assert payload["reading"]["is_simulated"] is True
    assert payload["reading"]["simulated_badge"] == "SIMULATED IOT DATA"
    assess = payload["risk_assessment"]
    assert assess["risk_status"] in {"high", "critical"}
    assert assess["risk_score"] >= 60.0
    assert len(assess["explanation_factors"]) >= 3
    assert assess["sensor_risk"]["available"] is True
    assert assess["sensor_risk"]["water_level_trend"]["abnormal_increase"] is True
    assert assess["sensor_risk"]["flow_trend"]["reduced_flow"] is True
    # DRN-001 has no citizen report describing material -> sensor alone MUST NOT claim material
    assert assess["suspected_cause"]["category"] == "unknown_or_insufficient_evidence"

    latest = client.get("/api/readings/latest").json()
    drn1 = next(x for x in latest if x["drain_id"] == "DRN-001")
    assert drn1["is_simulated"] is True


def test_sensorless_citizen_report_with_photo_and_auto_match(client):
    # DRN-008 starts as unknown / insufficient_evidence
    before = client.get("/api/drains/DRN-008").json()
    assert before["risk_assessment"]["risk_status"] == "unknown"

    tiny_png = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
        b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc```\x00\x00"
        b"\x00\x04\x00\x01\xf6\x178U\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    res = client.post(
        "/api/reports",
        data={
            "reporter_name": "Kavya N.",
            "location_text": "North Residential Park Gate",
            "latitude": "12.9911",
            "longitude": "77.5811",
            "issue_type": "overflowing_grate",
            "severity_reported": "high",
            "description": "Storm grate blocked by dry leaves and plastic wrappers, water pooling over sidewalk.",
        },
        files={"photo": ("clog.png", tiny_png, "image/png")},
    )
    assert res.status_code == 201
    data = res.json()
    assert data["matched_drain_id"] == "DRN-008"
    assert data["report"]["photo_url"].startswith("/uploads/reports/")
    updated = data["updated_risk_assessment"]
    assert updated["monitoring_mode"] == "sensorless"
    assert updated["risk_status"] in {"moderate", "high", "critical"}
    assert updated["risk_score"] is not None
    assert updated["suspected_cause"]["category"] == "mixed_solid_waste"
    assert updated["suspected_cause"]["user_selected_categories"] == ["overflowing_grate"]
    assert len(updated["suspected_cause"]["image_analysis_cues"]) == 1

    photo_res = client.get(data["report"]["photo_url"])
    assert photo_res.status_code == 200


def test_simulation_scenarios_and_sensor_outage_fallback(client):
    surge = client.post("/api/simulation/scenario", json={"scenario": "monsoon_surge", "advance_tick": True})
    assert surge.status_code == 200
    assert surge.json()["simulation"]["rainfall_mm_hr"] == 52.0

    overview = client.get("/api/intelligence/overview").json()
    assert overview["summary"]["critical_count"] + overview["summary"]["high_count"] >= 2

    outage = client.post(
        "/api/simulation/scenario",
        json={"scenario": "sensor_outage_sensorless_test", "advance_tick": True},
    )
    assert outage.status_code == 200
    drn1 = client.get("/api/drains/DRN-001").json()
    assert drn1["sensor_online"] is False
    assert drn1["risk_assessment"]["monitoring_mode"] in {"sensorless", "insufficient_evidence"}

    recovery = client.post(
        "/api/simulation/scenario",
        json={"scenario": "post_maintenance_recovery", "advance_tick": True},
    )
    assert recovery.status_code == 200
    drn1_after = client.get("/api/drains/DRN-001").json()
    assert drn1_after["sensor_online"] is True
    assert drn1_after["risk_assessment"]["risk_status"] == "low"


def test_maintenance_task_before_after_evidence_and_priority(client):
    priority = client.get("/api/maintenance/priority").json()
    assert len(priority) >= 8
    assert all(0 <= item["cleaning_priority_score"] <= 100 for item in priority)

    create_res = client.post(
        "/api/maintenance/tasks",
        json={
            "drain_id": "DRN-002",
            "title": "Desilt Riverside Underpass Grate",
            "description": "High blockage risk detected by simulated sensor and citizen report.",
            "assigned_team": "Crew Delta",
            "before_notes": "Grate 75% covered with plastic debris.",
            "before_water_level_cm": 96.0,
        },
    )
    assert create_res.status_code == 201
    task_id = create_res.json()["id"]

    tiny_png = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
        b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc```\x00\x00"
        b"\x00\x04\x00\x01\xf6\x178U\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    ev_before = client.post(
        f"/api/maintenance/tasks/{task_id}/evidence",
        data={"stage": "before", "notes": "Pre-cleaning debris photo", "water_level_cm": "96.0"},
        files={"photo": ("before.png", tiny_png, "image/png")},
    )
    assert ev_before.status_code == 200

    ev_after = client.post(
        f"/api/maintenance/tasks/{task_id}/evidence",
        data={
            "stage": "after",
            "notes": "Cleared debris and flushed culvert; normal outflow restored.",
            "water_level_cm": "26.0",
        },
        files={"photo": ("after.png", tiny_png, "image/png")},
    )
    assert ev_after.status_code == 200
    task_out = ev_after.json()
    assert task_out["status"] == "completed"
    assert task_out["after_photo_url"].startswith("/uploads/maintenance/")
    assert task_out["after_water_level_cm"] == 26.0
    assert task_out["evidence_comparison"] is not None
    assert task_out["evidence_comparison"]["human_verification_required"] is True
    assert task_out["evidence_comparison"]["verdict"] in {
        "Improvement detected",
        "No clear improvement",
        "Manual verification required",
    }

    direct_cmp = client.post(
        "/api/intelligence/evidence/compare",
        files={
            "before_photo": ("b.png", tiny_png, "image/png"),
            "after_photo": ("a.png", tiny_png, "image/png"),
        },
    )
    assert direct_cmp.status_code == 200
    assert direct_cmp.json()["human_verification_required"] is True

    verify_res = client.patch(f"/api/maintenance/tasks/{task_id}", json={"status": "verified"})
    assert verify_res.status_code == 200
    assert verify_res.json()["status"] == "verified"


def test_error_handling_format(client):
    missing = client.get("/api/drains/DRN-DOES-NOT-EXIST")
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "NOT_FOUND"

    bad_drain = client.post(
        "/api/drains",
        json={
            "name": "Invalid Thresholds",
            "zone": "Test",
            "latitude": 12.9,
            "longitude": 77.5,
            "depth_cm": 100,
            "warning_level_cm": 90,
            "critical_level_cm": 80,
        },
    )
    assert bad_drain.status_code == 422
