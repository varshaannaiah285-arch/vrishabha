import importlib
import sys
from pathlib import Path
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent
sys.path.insert(0, str(BACKEND_DIR))


def test_required_runtime_packages_listed_and_importable():
    req_text = (BACKEND_DIR / "requirements.txt").read_text(encoding="utf-8").lower()
    for pkg in (
        "fastapi",
        "uvicorn",
        "sqlalchemy",
        "pydantic",
        "python-multipart",
        "python-dotenv",
        "httpx",
        "numpy",
        "pandas",
        "networkx",
        "opencv-python-headless",
    ):
        assert pkg in req_text, f"Missing {pkg} in backend/requirements.txt"

    for mod_name in ("fastapi", "uvicorn", "sqlalchemy", "pydantic", "dotenv", "httpx", "numpy", "pandas", "networkx", "cv2"):
        assert importlib.import_module(mod_name) is not None


def test_data_dir_persistence_cors_and_health(tmp_path, monkeypatch):
    data_dir = tmp_path / "persistent_disk"
    monkeypatch.delenv("FLOODLINE_DATABASE_URL", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("VRISHABHA_DATA_DIR", str(data_dir))
    monkeypatch.setenv("CORS_ORIGINS", "https://vrishabha.example.com, https://admin.vrishabha.example.com/")

    import app.config as config
    import app.database as database
    import app.models.entities as entities
    import app.models as models
    import app.services.seed as seed
    import app.main as main_mod

    importlib.reload(config)
    importlib.reload(database)
    importlib.reload(entities)
    importlib.reload(models)
    importlib.reload(seed)
    importlib.reload(main_mod)

    assert config.DATA_DIR == data_dir.resolve()
    assert config.DEFAULT_DB_PATH.parent == data_dir.resolve()
    assert config.UPLOADS_DIR.parent == data_dir.resolve()
    assert config.get_cors_origins() == [
        "https://vrishabha.example.com",
        "https://admin.vrishabha.example.com",
    ]

    with TestClient(main_mod.app) as client:
        res = client.get("/api/health")
        assert res.status_code == 200
        body = res.json()
        assert body["status"] == "ok"
        assert body["database_connected"] is True
        assert body["uploads_ready"] is True
        assert body["frontend_bundle_present"] is True
        assert (data_dir / "floodline.db").exists()
        assert (data_dir / "uploads" / "reports").exists()
        assert (data_dir / "uploads" / "audio").exists()
        assert (data_dir / "uploads" / "maintenance").exists()

        # Verify SPA deep links work when served cleanly on Render
        for route in ("/", "/login", "/register", "/org-login", "/org-dashboard", "/dashboard"):
            page = client.get(route)
            assert page.status_code == 200, f"SPA route failed: {route}"


def test_postgres_url_normalization_and_no_hardcoded_localhost_api_urls(monkeypatch):
    monkeypatch.delenv("FLOODLINE_DATABASE_URL", raising=False)
    monkeypatch.setenv("DATABASE_URL", "postgres://user:pass@db.example.com:5432/vrishabha")
    import app.config as config
    importlib.reload(config)
    assert config.DATABASE_URL.startswith("postgresql://")

    api_js = (PROJECT_ROOT / "frontend" / "src" / "services" / "api.js").read_text(encoding="utf-8")
    assert "VITE_API_BASE_URL" in api_js
    assert "127.0.0.1" not in api_js
    assert "localhost" not in api_js
