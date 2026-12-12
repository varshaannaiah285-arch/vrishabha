import importlib
import sys
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))


@pytest.fixture()
def client(tmp_path, monkeypatch):
    db_path = tmp_path / "test_restoration.db"
    monkeypatch.setenv("FLOODLINE_DATABASE_URL", f"sqlite:///{db_path.as_posix()}")

    import app.config as config
    import app.database as database
    import app.models.entities as entities
    import app.models as models
    import app.services.auth as auth_svc
    import app.services.seed as seed
    import app.main as main_mod

    importlib.reload(config)
    importlib.reload(database)
    importlib.reload(entities)
    importlib.reload(models)
    importlib.reload(auth_svc)
    importlib.reload(seed)
    importlib.reload(main_mod)

    with TestClient(main_mod.app) as test_client:
        yield test_client


def _login_headers(client, email: str, password: str) -> dict[str, str]:
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_admin_only_report_workflow_and_rbac_enforcement(client):
    op_headers = _login_headers(client, "operator@vrishabha.city", "Vrishabha@2026")
    admin_headers = _login_headers(client, "admin@vrishabha.city", "Admin@2026")

    # Submit citizen report with audio attachment
    rep = client.post(
        "/api/reports",
        data={
            "reporter_name": "Ramesh K.",
            "location_text": "Market Square Corner",
            "drain_id": "DRN-001",
            "issue_type": "visible_trash_clog",
            "severity_reported": "high",
            "description": "Plastic waste blocking side culvert.",
            "voice_transcript": "Plastic waste blocking culvert",
            "language": "kn",
        },
        files={"audio": ("note.webm", b"WEBM_DEMO_BYTES", "audio/webm")},
    )
    assert rep.status_code == 201
    report_data = rep.json()["report"]
    rid = report_data["id"]
    assert report_data["status"] == "Submitted"
    assert report_data["audio_url"].startswith("/uploads/audio/")

    # Non-admin MUST receive 403 Forbidden
    forbidden = client.patch(
        f"/api/reports/{rid}/status",
        headers=op_headers,
        json={"status": "Acknowledged"},
    )
    assert forbidden.status_code == 403

    # Admin acknowledges, assigns (creating task), marks In Progress, and resolves
    ack = client.patch(
        f"/api/reports/{rid}/status",
        headers=admin_headers,
        json={"status": "Acknowledged", "note": "Verified priority"},
    )
    assert ack.status_code == 200
    assert ack.json()["acknowledged_by"] == "Vikram Menon (System Admin)"

    assigned = client.patch(
        f"/api/reports/{rid}/status",
        headers=admin_headers,
        json={"status": "Assigned", "assigned_authority": "Crew Alpha", "create_maintenance_task": True},
    )
    assert assigned.status_code == 200
    assert assigned.json()["assigned_authority"] == "Crew Alpha"

    resolved = client.patch(
        f"/api/reports/{rid}/status",
        headers=admin_headers,
        json={"status": "Resolved", "resolution_notes": "Cleared plastic debris."},
    )
    assert resolved.status_code == 200
    body = resolved.json()
    assert body["status"] == "Resolved"
    assert body["resolved_by"] == "Vikram Menon (System Admin)"
    assert len(body["audit_logs"]) == 4


def test_custom_scenario_simulation_analytics_and_tick(client):
    sim = client.post(
        "/api/simulation/custom",
        json={
            "rainfall_mm_hr": 65.0,
            "duration_hrs": 4.0,
            "water_level_increase_cm": 35.0,
            "flow_rate_reduction_pct": 55.0,
            "blockage_severity": "high",
            "target_zone": "ALL",
        },
    )
    assert sim.status_code == 200
    sdata = sim.json()
    assert sdata["is_scenario_prediction"] is True
    assert sdata["simulated_risk_pct"] > sdata["baseline_risk_pct"]
    assert sdata["percentage_point_change"] > 0
    assert len(sdata["increased_locations"]) >= 1

    tick = client.post("/api/simulation/tick")
    assert tick.status_code == 200
    assert tick.json()["readings_emitted"] >= 4

    series = client.get("/api/intelligence/analytics/series?drain_id=DRN-001")
    assert series.status_code == 200
    pts = series.json()["points"]
    assert len(pts) >= 1
    assert {"date", "time", "drain_id", "rainfall_mm_hr", "water_level_cm", "risk_pct", "incident_occurred"} <= set(pts[0].keys())


def test_multilingual_ai_assistant_all_five_languages(client):
    for lang in ["en", "kn", "hi", "te", "ta"]:
        res = client.post(
            "/api/assistant/query",
            json={"message": "Which areas currently have high flood risk?", "language": lang},
        )
        assert res.status_code == 200
        body = res.json()
        assert body["language"] == lang
        assert len(body["reply"]) > 15
        assert body["grounded_data_summary"]["total_drains"] >= 8

    # Without OPENAI_API_KEY, transcribe honestly returns unavailable fallback
    stt = client.post(
        "/api/assistant/transcribe",
        data={"language": "kn"},
        files={"audio": ("q.webm", b"123", "audio/webm")},
    )
    assert stt.status_code == 200
    assert stt.json()["available"] is False


def test_settings_persistence_and_admin_user_management(client):
    op_headers = _login_headers(client, "operator@vrishabha.city", "Vrishabha@2026")
    admin_headers = _login_headers(client, "admin@vrishabha.city", "Admin@2026")

    upd = client.put(
        "/api/settings",
        headers=op_headers,
        json={"language": "kn", "theme_mode": "light", "map_default_view": "city"},
    )
    assert upd.status_code == 200
    assert upd.json()["language"] == "kn"
    assert upd.json()["theme_mode"] == "light"

    fetched = client.get("/api/settings", headers=op_headers)
    assert fetched.status_code == 200
    assert fetched.json()["map_default_view"] == "city"

    # Non-admin blocked from admin user list
    assert client.get("/api/admin/users", headers=op_headers).status_code == 403

    users = client.get("/api/admin/users", headers=admin_headers)
    assert users.status_code == 200
    assert len(users.json()) >= 2


def test_localized_scenario_and_context_aware_assistant(client):
    # 1. Localized custom scenario responses across all 5 languages
    for lang in ["en", "kn", "hi", "te", "ta"]:
        sim = client.post(
            "/api/simulation/custom",
            json={
                "rainfall_mm_hr": 55.0,
                "duration_hrs": 3.0,
                "water_level_increase_cm": 30.0,
                "flow_rate_reduction_pct": 50.0,
                "blockage_severity": "high",
                "target_zone": "ALL",
                "language": lang,
            },
        )
        assert sim.status_code == 200
        sdata = sim.json()
        assert sdata["language"] == lang
        assert len(sdata["recommended_actions"]) >= 1
        assert len(sdata["prediction_disclaimer"]) > 10

    # 2. Context-aware assistant explaining active scenario in Kannada
    kn_scen = client.post(
        "/api/assistant/query",
        json={
            "message": "ಈ ಸನ್ನಿವೇಶದಲ್ಲಿ ಏನು ಬದಲಾಗಿದೆ?",
            "language": "en",
            "current_view": "simulation",
            "active_scenario": {
                "baseline_risk_pct": 35.0,
                "simulated_risk_pct": 78.0,
                "percentage_point_change": 43.0,
                "simulated_category": "Critical",
                "rainfall_mm_hr": 65.0,
                "water_level_increase_cm": 35.0,
                "flow_rate_reduction_pct": 55.0,
                "blockage_severity": "high",
                "increased_locations": [{"name": "VRB Drain", "simulated_risk_pct": 85}],
            },
        },
    )
    assert kn_scen.status_code == 200
    kn_body = kn_scen.json()
    assert kn_body["language"] == "kn"
    assert "35" in kn_body["reply"] and "78" in kn_body["reply"]

    # 3. Auto-detect Hindi / Telugu / Tamil scripts and drain focus
    script_queries = [
        ("hi", "यहाँ बाढ़ का खतरा क्यों है?"),
        ("te", "ఇక్కడ మురుగునీటి అడ్డంకి ఎక్కడ ఉంది?"),
        ("ta", "முதலில் என்ன பராமரிப்பு செய்ய வேண்டும்?"),
    ]
    for expected_lang, q in script_queries:
        res = client.post(
            "/api/assistant/query",
            json={"message": q, "language": "en", "drain_id": "DRN-001", "current_view": "overview"},
        )
        assert res.status_code == 200
        assert res.json()["language"] == expected_lang
        assert len(res.json()["reply"]) > 20

