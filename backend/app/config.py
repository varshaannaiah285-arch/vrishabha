from pathlib import Path
import os
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BASE_DIR.parent

# Load environment variables safely from .env files without overriding platform/shell env vars
load_dotenv(BASE_DIR / ".env", override=False)
load_dotenv(PROJECT_ROOT / ".env", override=False)


def _resolve_data_dir() -> Path:
    """Resolve persistent storage root (Render Persistent Disk or local backend/)."""
    for env_key in ("VRISHABHA_DATA_DIR", "DATA_DIR", "RENDER_DISK_PATH"):
        raw = (os.getenv(env_key) or "").strip()
        if raw:
            p = Path(raw).expanduser().resolve()
            p.mkdir(parents=True, exist_ok=True)
            return p
    return BASE_DIR


DATA_DIR = _resolve_data_dir()
FRONTEND_DIR = PROJECT_ROOT / "frontend"

_custom_uploads = (os.getenv("VRISHABHA_UPLOADS_DIR") or "").strip()
UPLOADS_DIR = Path(_custom_uploads).expanduser().resolve() if _custom_uploads else (DATA_DIR / "uploads")
REPORTS_UPLOADS_DIR = UPLOADS_DIR / "reports"
AUDIO_UPLOADS_DIR = UPLOADS_DIR / "audio"
MAINTENANCE_UPLOADS_DIR = UPLOADS_DIR / "maintenance"

DEFAULT_DB_PATH = DATA_DIR / "floodline.db"


def _resolve_database_url() -> str:
    raw = (os.getenv("FLOODLINE_DATABASE_URL") or os.getenv("DATABASE_URL") or "").strip()
    if raw:
        if raw.startswith("postgres://"):
            return "postgresql://" + raw[len("postgres://"):]
        return raw
    return f"sqlite:///{DEFAULT_DB_PATH.as_posix()}"


DATABASE_URL = _resolve_database_url()


def get_cors_origins() -> list[str]:
    """Parse allowed CORS origins from env (defaults to '*' for flexible demo deployments)."""
    raw = (os.getenv("CORS_ORIGINS") or os.getenv("ALLOWED_ORIGINS") or "*").strip()
    if not raw or raw == "*":
        return ["*"]
    origins = [o.strip().rstrip("/") for o in raw.split(",") if o.strip()]
    return origins or ["*"]


ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
ALLOWED_AUDIO_EXTENSIONS = {".webm", ".wav", ".mp3", ".ogg", ".m4a"}
MAX_UPLOAD_BYTES = 8 * 1024 * 1024  # 8 MB


def ensure_directories() -> None:
    """Ensure persistent database parent directory and upload directories exist."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    AUDIO_UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    MAINTENANCE_UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
