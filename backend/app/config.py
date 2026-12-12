from pathlib import Path
import os


BASE_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BASE_DIR.parent
FRONTEND_DIR = PROJECT_ROOT / "frontend"
UPLOADS_DIR = BASE_DIR / "uploads"
REPORTS_UPLOADS_DIR = UPLOADS_DIR / "reports"
MAINTENANCE_UPLOADS_DIR = UPLOADS_DIR / "maintenance"

DEFAULT_DB_PATH = BASE_DIR / "floodline.db"
DATABASE_URL = os.getenv("FLOODLINE_DATABASE_URL", f"sqlite:///{DEFAULT_DB_PATH.as_posix()}")

ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
MAX_UPLOAD_BYTES = 8 * 1024 * 1024  # 8 MB


def ensure_directories() -> None:
    """Ensure persistent upload directories exist."""
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    MAINTENANCE_UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
