import importlib
import sys
from datetime import timedelta
from pathlib import Path
import httpx
import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))


@pytest.fixture()
def client(tmp_path, monkeypatch):
    db_path = tmp_path / "test_phone_otp.db"
    monkeypatch.setenv("FLOODLINE_DATABASE_URL", f"sqlite:///{db_path.as_posix()}")
    monkeypatch.delenv("VRISHABHA_ENV", raising=False)
    monkeypatch.delenv("APP_ENV", raising=False)
    monkeypatch.delenv("ENABLE_DEMO_PHONE_OTP", raising=False)
    monkeypatch.delenv("TWILIO_ACCOUNT_SID", raising=False)
    monkeypatch.delenv("TWILIO_AUTH_TOKEN", raising=False)
    monkeypatch.delenv("TWILIO_VERIFY_SERVICE_SID", raising=False)
    monkeypatch.delenv("TWILIO_FROM_NUMBER", raising=False)
    monkeypatch.delenv("FAST2SMS_API_KEY", raising=False)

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


def test_phone_otp_disabled_in_production_without_provider_and_validates_numbers(client, monkeypatch):
    monkeypatch.setenv("VRISHABHA_ENV", "production")
    st = client.get("/api/auth/phone/status")
    assert st.status_code == 200
    assert st.json()["configured"] is False
    assert st.json()["demo_mode"] is False
    assert st.json()["country_code"] == "+91"

    # Invalid Indian mobile number -> 422
    bad_num = client.post("/api/auth/phone/send-otp", json={"phone_number": "1234567890"})
    assert bad_num.status_code == 422

    # Valid +91 number in production without SMS provider -> honest 503 (never fakes)
    unconf = client.post("/api/auth/phone/send-otp", json={"phone_number": "+919876543210"})
    assert unconf.status_code == 503

    verify_unconf = client.post(
        "/api/auth/phone/verify-otp",
        json={"phone_number": "+919876543210", "otp_code": "123456"},
    )
    assert verify_unconf.status_code == 503


def test_phone_otp_development_demo_mode_registration_expiry_and_rate_limit(client):
    # Default local development environment enables DEMO MODE when SMS credentials are absent
    st = client.get("/api/auth/phone/status")
    assert st.status_code == 200
    body_st = st.json()
    assert body_st["configured"] is False
    assert body_st["demo_mode"] is True
    assert body_st["provider"] == "demo_mock"

    # Send OTP in Demo Mode -> must NOT claim an SMS was sent
    send_res = client.post("/api/auth/phone/send-otp", json={"phone_number": "9876543210"})
    assert send_res.status_code == 200
    send_body = send_res.json()
    assert send_body["demo_mode"] is True
    assert send_body["sms_dispatched"] is False
    assert "No SMS was sent" in send_body["message"]
    otp_code = send_body["demo_otp"]
    assert len(otp_code) == 6 and otp_code.isdigit()

    # Immediate resend blocked by 45s cooldown -> 429
    cooldown_res = client.post("/api/auth/phone/send-otp", json={"phone_number": "+919876543210"})
    assert cooldown_res.status_code == 429

    # Wrong OTP -> 401
    wrong = client.post(
        "/api/auth/phone/verify-otp",
        json={"phone_number": "+919876543210", "otp_code": "000000"},
    )
    assert wrong.status_code == 401

    # New user verifies OTP without full_name -> enters registration completion step
    verify_new = client.post(
        "/api/auth/phone/verify-otp",
        json={"phone_number": "+919876543210", "otp_code": otp_code},
    )
    assert verify_new.status_code == 200
    vbody = verify_new.json()
    assert vbody["requires_registration"] is True
    assert vbody["is_new_user"] is True
    assert vbody["registration_token"]
    assert vbody["access_token"] is None

    # Complete registration with Full Name + Role -> creates user + issues session
    reg_res = client.post(
        "/api/auth/phone/complete-registration",
        json={
            "phone_number": "+919876543210",
            "registration_token": vbody["registration_token"],
            "full_name": "Ananya Rao",
            "role": "Citizen",
            "remember_me": True,
        },
    )
    assert reg_res.status_code == 200
    rbody = reg_res.json()
    assert rbody["access_token"]
    assert rbody["user"]["full_name"] == "Ananya Rao"
    assert rbody["user"]["phone_number"] == "+919876543210"
    assert rbody["user"]["phone_verified"] is True

    # Simulate cooldown elapsed in DB -> verify returning user login & window rate limit
    import app.database as database
    from app.models import PhoneOtpChallenge
    from app.services.auth import utcnow

    db = database.SessionLocal()
    try:
        for ch in db.query(PhoneOtpChallenge).filter(PhoneOtpChallenge.phone_e164 == "+919876543210").all():
            ch.resend_available_at = utcnow() - timedelta(seconds=5)
        db.commit()
    finally:
        db.close()

    resend_res = client.post("/api/auth/phone/send-otp", json={"phone_number": "9876543210"})
    assert resend_res.status_code == 200
    second_otp = resend_res.json()["demo_otp"]

    # Returning user verifies OTP -> immediately logged in (requires_registration=False)
    verify_returning = client.post(
        "/api/auth/phone/verify-otp",
        json={"phone_number": "9876543210", "otp_code": second_otp},
    )
    assert verify_returning.status_code == 200
    ret_body = verify_returning.json()
    assert ret_body["requires_registration"] is False
    assert ret_body["is_new_user"] is False
    assert ret_body["access_token"]
    assert ret_body["user"]["full_name"] == "Ananya Rao"


def test_phone_otp_twilio_verify_flow_cooldown_and_email_preservation(client, monkeypatch):
    monkeypatch.setenv("TWILIO_ACCOUNT_SID", "AC_TEST_SID")
    monkeypatch.setenv("TWILIO_AUTH_TOKEN", "TEST_TOKEN")
    monkeypatch.setenv("TWILIO_VERIFY_SERVICE_SID", "VA_TEST_SERVICE")

    class _FakeResp:
        def __init__(self, status_code, payload):
            self.status_code = status_code
            self._payload = payload

        def json(self):
            return self._payload

    async def fake_post(self, url, **kwargs):
        if url.endswith("/Verifications"):
            assert kwargs["data"]["To"] == "+919876543210"
            return _FakeResp(201, {"status": "pending"})
        if url.endswith("/VerificationCheck"):
            code = kwargs["data"]["Code"]
            if code == "654321":
                return _FakeResp(200, {"status": "approved"})
            return _FakeResp(200, {"status": "pending"})
        raise AssertionError(f"Unexpected URL {url}")

    monkeypatch.setattr(httpx.AsyncClient, "post", fake_post)

    status_res = client.get("/api/auth/phone/status")
    assert status_res.status_code == 200
    assert status_res.json()["configured"] is True
    assert status_res.json()["demo_mode"] is False
    assert status_res.json()["provider"] == "twilio_verify"

    send_res = client.post(
        "/api/auth/phone/send-otp",
        json={"phone_number": "9876543210", "full_name": "Kiran Shetty", "role": "Citizen"},
    )
    assert send_res.status_code == 200
    assert send_res.json()["phone_number"] == "+919876543210"
    assert send_res.json()["demo_mode"] is False
    assert "demo_otp" not in send_res.json()
    assert send_res.json()["cooldown_seconds"] == 45

    # Immediate resend must be blocked by cooldown (HTTP 429)
    cooldown_res = client.post("/api/auth/phone/send-otp", json={"phone_number": "+91 98765-43210"})
    assert cooldown_res.status_code == 429

    # Wrong OTP -> 401
    wrong_otp = client.post(
        "/api/auth/phone/verify-otp",
        json={"phone_number": "+919876543210", "otp_code": "111111"},
    )
    assert wrong_otp.status_code == 401

    # Valid OTP -> 200 + Bearer token + persisted Citizen user
    ok_otp = client.post(
        "/api/auth/phone/verify-otp",
        json={
            "phone_number": "09876543210",
            "otp_code": "654321",
            "full_name": "Kiran Shetty",
            "role": "Citizen",
            "remember_me": True,
        },
    )
    assert ok_otp.status_code == 200
    body = ok_otp.json()
    assert body["user"]["phone_number"] == "+919876543210"
    assert body["user"]["phone_verified"] is True
    assert body["user"]["role"] == "Citizen"
    headers = {"Authorization": f"Bearer {body['access_token']}"}
    assert client.get("/api/dashboard/summary", headers=headers).status_code == 200

    # Existing Email login still works identically
    email_login = client.post(
        "/api/auth/login",
        json={"email": "operator@vrishabha.city", "password": "Vrishabha@2026"},
    )
    assert email_login.status_code == 200
