import importlib
import sys
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))


@pytest.fixture()
def client(tmp_path, monkeypatch):
    db_path = tmp_path / "test_auth.db"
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


def test_dashboard_requires_authentication(client):
    unauth_me = client.get("/api/auth/me")
    assert unauth_me.status_code == 401

    unauth_dash = client.get("/api/dashboard/summary")
    assert unauth_dash.status_code == 401


def test_register_login_protected_dashboard_and_logout(client):
    # Weak password rejected
    bad_pw = client.post(
        "/api/auth/register",
        json={
            "full_name": "Meera Rao",
            "email": "meera@vrishabha.city",
            "password": "short",
            "confirm_password": "short",
            "role": "Administrator",
        },
    )
    assert bad_pw.status_code == 422

    # Valid registration
    reg = client.post(
        "/api/auth/register",
        json={
            "full_name": "Meera Rao",
            "email": "meera@vrishabha.city",
            "password": "Password123",
            "confirm_password": "Password123",
            "role": "Municipal Authority",
        },
    )
    assert reg.status_code == 201
    reg_data = reg.json()
    assert reg_data["user"]["email"] == "meera@vrishabha.city"
    assert reg_data["user"]["role"] == "Municipal Authority"
    assert "password_hash" not in reg_data["user"]
    token = reg_data["access_token"]

    # Duplicate email rejected
    dup = client.post(
        "/api/auth/register",
        json={
            "full_name": "Meera Two",
            "email": "meera@vrishabha.city",
            "password": "Password123",
            "confirm_password": "Password123",
            "role": "Administrator",
        },
    )
    assert dup.status_code == 409

    # Protected endpoints succeed with Bearer token
    headers = {"Authorization": f"Bearer {token}"}
    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["full_name"] == "Meera Rao"

    dash = client.get("/api/dashboard/summary", headers=headers)
    assert dash.status_code == 200
    body = dash.json()
    assert body["metrics"]["total_drains"] >= 8
    assert "risk_overview" in body
    assert "charts" in body

    # Logout revokes token
    out = client.post("/api/auth/logout", headers=headers)
    assert out.status_code == 200

    after_logout = client.get("/api/dashboard/summary", headers=headers)
    assert after_logout.status_code == 401

    # Demo operator login works
    demo_login = client.post(
        "/api/auth/login",
        json={
            "email": "operator@vrishabha.city",
            "password": "Vrishabha@2026",
            "remember_me": True,
        },
    )
    assert demo_login.status_code == 200
    assert demo_login.json()["user"]["role"] == "Monitoring Operator"
