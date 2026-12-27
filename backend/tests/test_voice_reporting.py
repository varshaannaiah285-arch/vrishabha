import importlib
import sys
from pathlib import Path
import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))


def _make_sample_png() -> bytes:
    img = np.zeros((32, 32, 3), dtype=np.uint8)
    img[5:25, 5:25] = (45, 70, 80)
    cv2.line(img, (2, 2), (28, 28), (220, 220, 220), 2)
    ok, buf = cv2.imencode(".png", img)
    assert ok
    return buf.tobytes()


TINY_PNG = _make_sample_png()


@pytest.fixture()
def client(tmp_path, monkeypatch):
    db_path = tmp_path / "test_voice_reporting.db"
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


def _login(client, email: str, password: str) -> dict[str, str]:
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_multilingual_voice_understanding_and_readback_all_five_languages(client):
    cases = [
        ("en", "There is water accumulating near Market Square because the drain is blocked"),
        ("kn", "ಮಾರುಕಟ್ಟೆ ಬಳಿ ರಸ್ತೆಯಲ್ಲಿ ನೀರು ತುಂಬಿದೆ ಮತ್ತು ಚರಂಡಿ ಕಟ್ಟಿದೆ"),
        ("hi", "स्टेशन रोड पर नाला जाम है और सड़क पर पानी भरा हुआ है"),
        ("te", "మార్కెట్ దగ్గర రోడ్డుపై నీరు నిలిచింది డ్రెయిన్ అడ్డంకి ఉంది"),
        ("ta", "மார்க்கெட் அருகே தெருவில் தண்ணீர் தேங்கியுள்ளது வடிகால் அடைப்பு உள்ளது"),
    ]
    for expected_lang, spoken in cases:
        res = client.post(
            "/api/assistant/understand-report",
            json={"transcript": spoken, "language": "en"},
        )
        assert res.status_code == 200
        data = res.json()
        assert data["valid"] is True
        assert data["detected_language"] == expected_lang
        assert data["transcript"] == spoken
        assert expected_lang in data["speech_locale"]
        assert len(data["repeat_back_speech"]) > 15
        assert spoken in data["repeat_back_speech"]
        assert len(data["next_steps_speech"]) > 20

    # Empty / inaudible transcript must honestly return valid=False
    empty_res = client.post(
        "/api/assistant/understand-report",
        json={"transcript": " ", "language": "kn"},
    )
    assert empty_res.status_code == 200
    assert empty_res.json()["valid"] is False
    assert len(empty_res.json()["error"]) > 10


def test_citizen_vs_staff_permissions_multi_image_duplicate_guard_and_followup(client):
    citizen_headers = _login(client, "citizen@vrishabha.city", "Citizen@2026")
    operator_headers = _login(client, "operator@vrishabha.city", "Vrishabha@2026")
    admin_headers = _login(client, "admin@vrishabha.city", "Admin@2026")

    # 1. Citizen CAN attach photo evidence when submitting a drainage report
    citizen_photo_rep = client.post(
        "/api/reports",
        headers=citizen_headers,
        data={
            "location_text": "Market Square Gate",
            "description": "Water accumulating near corner drain with visible plastic waste",
            "issue_type": "surface_waterlogging",
            "severity_reported": "high",
            "language": "en",
        },
        files={"photo": ("test.png", TINY_PNG, "image/png")},
    )
    assert citizen_photo_rep.status_code == 201
    c_photo_data = citizen_photo_rep.json()["report"]
    assert c_photo_data["photo_url"] is not None
    assert len(c_photo_data["image_urls"]) == 1

    # 2. Citizen CAN submit voice report in Kannada with audio & GPS coordinates
    kn_transcript = "ನಮ್ಮ ಬೀದಿಯಲ್ಲಿ ನೀರು ತುಂಬಿದೆ, ಚರಂಡಿ ಕಟ್ಟಿದೆ"
    citizen_rep = client.post(
        "/api/reports",
        headers=citizen_headers,
        data={
            "location_text": "Market Square Ward 12",
            "latitude": "12.9716",
            "longitude": "77.5946",
            "description": kn_transcript,
            "voice_transcript": kn_transcript,
            "normalised_description": "Waterlogging & blocked drain near Market Square",
            "issue_type": "surface_waterlogging",
            "severity_reported": "high",
            "language": "kn",
        },
        files={"audio": ("kn_report.webm", b"DEMO_WEBM", "audio/webm")},
    )
    assert citizen_rep.status_code == 201
    c_data = citizen_rep.json()["report"]
    assert c_data["voice_transcript"] == kn_transcript
    assert c_data["language"] == "kn"
    assert c_data["status"] == "Submitted"
    assert c_data["submitted_by_user_id"] is not None

    # 3. Duplicate submission within 20s is rejected with HTTP 409
    dup = client.post(
        "/api/reports",
        headers=citizen_headers,
        data={
            "location_text": "Market Square Ward 12",
            "description": kn_transcript,
            "issue_type": "surface_waterlogging",
            "severity_reported": "high",
            "language": "kn",
        },
    )
    assert dup.status_code == 409

    # 4. Citizen only sees their OWN reports on GET /api/reports
    citizen_list = client.get("/api/reports", headers=citizen_headers).json()
    assert len(citizen_list) == 2
    assert {item["id"] for item in citizen_list} == {c_photo_data["id"], c_data["id"]}

    # 5. Authorised Staff CAN upload multiple photos with OpenCV supporting evidence analysis
    staff_rep = client.post(
        "/api/reports",
        headers=operator_headers,
        data={
            "location_text": "Station Road Subway",
            "drain_id": "DRN-002",
            "description": "Plastic clogging subway inlet",
            "issue_type": "visible_trash_clog",
            "severity_reported": "high",
            "language": "en",
        },
        files=[
            ("photos", ("img1.png", TINY_PNG, "image/png")),
            ("photos", ("img2.png", TINY_PNG, "image/png")),
        ],
    )
    assert staff_rep.status_code == 201
    s_data = staff_rep.json()["report"]
    assert len(s_data["image_urls"]) == 2
    assert s_data["image_analysis"]["requires_human_verification"] is True
    assert s_data["image_analysis"]["is_definitive_proof"] is False

    # Citizen cannot view Staff's other report directly
    assert client.get(f"/api/reports/{s_data['id']}", headers=citizen_headers).status_code == 403

    # 6. Admin acknowledges Citizen's report, Citizen checks status via AI Assistant in Kannada
    ack = client.patch(
        f"/api/reports/{c_data['id']}/status",
        headers=admin_headers,
        json={"status": "Acknowledged", "note": "Field check queued"},
    )
    assert ack.status_code == 200

    ai_status = client.post(
        "/api/assistant/query",
        headers=citizen_headers,
        json={"message": "ನನ್ನ ವರದಿ ಸ್ಥಿತಿ ಏನು?", "language": "kn"},
    )
    assert ai_status.status_code == 200
    ai_body = ai_status.json()
    assert ai_body["language"] == "kn"
    assert ai_body["detected_intent"] == "report_ctx"
    assert c_data["report_code"] in ai_body["reply"]
    assert "Acknowledged" in ai_body["reply"]

    # Explicit RPT-XXXX code query in English resolves report_ctx directly and cites Admin acknowledgement
    explicit_q = client.post(
        "/api/assistant/query",
        headers=admin_headers,
        json={"message": f"What is the status of report {c_data['report_code']}?", "language": "en"},
    )
    assert explicit_q.status_code == 200
    exp_body = explicit_q.json()
    assert exp_body["detected_intent"] == "report_ctx"
    assert "Vikram Menon (System Admin)" in exp_body["reply"]


def test_stt_placeholder_env_ignored(client, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "your_openai_key")
    monkeypatch.setenv("GEMINI_API_KEY", "your_gemini_key")
    meta = client.get("/api/assistant/languages")
    assert meta.status_code == 200
    assert meta.json()["speech_backend_configured"] is False


def test_reverse_geocode_endpoint_handles_valid_and_invalid_coords(client, monkeypatch):
    class _FakeResp:
        status_code = 200

        def json(self):
            return {
                "display_name": "Kasturba Road, Shanthala Nagar, Bengaluru, Karnataka",
                "address": {
                    "road": "Kasturba Road",
                    "suburb": "Shanthala Nagar",
                    "city": "Bengaluru",
                },
            }

    class _FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def get(self, *args, **kwargs):
            return _FakeResp()

    import app.routers.assistant as assistant_router
    monkeypatch.setattr(assistant_router.httpx, "AsyncClient", _FakeClient)

    res = client.get("/api/assistant/reverse-geocode?lat=12.9716&lon=77.5946")
    assert res.status_code == 200
    body = res.json()
    assert body["resolved"] is True
    assert "Kasturba Road" in body["short_label"]
    assert body["latitude"] == 12.9716
    assert body["longitude"] == 77.5946

    bad = client.get("/api/assistant/reverse-geocode?lat=999&lon=77.5")
    assert bad.status_code == 422


def test_transcribe_supports_groq_and_gemini_and_reports_missing_keys(client, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)

    none_res = client.post(
        "/api/assistant/transcribe",
        data={"language": "kn"},
        files={"audio": ("voice.webm", b"DEMO", "audio/webm")},
    )
    assert none_res.status_code == 200
    assert none_res.json()["available"] is False
    assert "GROQ_API_KEY" in none_res.json()["message"]

    class _FakeSttResp:
        def __init__(self, text_val):
            self.status_code = 200
            self._text = text_val

        def json(self):
            return {"text": self._text}

    class _FakeSttClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def post(self, url, **kwargs):
            if "groq.com" in url:
                return _FakeSttResp("ಚರಂಡಿ ಕಟ್ಟಿದೆ")
            return _FakeSttResp("")

    import app.routers.assistant as assistant_router
    monkeypatch.setenv("GROQ_API_KEY", "test_groq_key")
    monkeypatch.setattr(assistant_router.httpx, "AsyncClient", _FakeSttClient)

    groq_res = client.post(
        "/api/assistant/transcribe",
        data={"language": "kn"},
        files={"audio": ("voice.webm", b"DEMO", "audio/webm")},
    )
    assert groq_res.status_code == 200
    assert groq_res.json()["available"] is True
    assert groq_res.json()["provider"] == "groq_whisper"
    assert groq_res.json()["transcript"] == "ಚರಂಡಿ ಕಟ್ಟಿದೆ"
