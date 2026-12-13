from collections.abc import Generator
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker, Session

from app.config import DATABASE_URL


class Base(DeclarativeBase):
    pass


def _build_engine(db_url: str):
    connect_args = {"check_same_thread": False} if db_url.startswith("sqlite") else {}
    eng = create_engine(db_url, connect_args=connect_args, future=True)

    if db_url.startswith("sqlite"):
        @event.listens_for(eng, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON;")
            cursor.close()

    return eng


engine = _build_engine(DATABASE_URL)
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False, class_=Session)


def run_additive_migrations() -> None:
    """Safely add new columns to existing SQLite tables without losing existing records."""
    if not str(engine.url).startswith("sqlite"):
        return

    report_alter_cols = [
        ("report_code", "VARCHAR(32)"),
        ("voice_transcript", "TEXT"),
        ("normalised_description", "TEXT"),
        ("audio_url", "VARCHAR(255)"),
        ("image_analysis_json", "TEXT"),
        ("language", "VARCHAR(16) NOT NULL DEFAULT 'en'"),
        ("submitted_by_user_id", "INTEGER"),
        ("assigned_authority", "VARCHAR(120)"),
        ("acknowledged_by", "VARCHAR(120)"),
        ("acknowledged_at", "DATETIME"),
        ("resolved_by", "VARCHAR(120)"),
        ("resolved_at", "DATETIME"),
        ("resolution_notes", "TEXT"),
        ("rejection_reason", "TEXT"),
    ]
    task_alter_cols = [
        ("report_id", "INTEGER"),
    ]

    with engine.begin() as conn:
        existing_tables = {
            row[0]
            for row in conn.execute(text("SELECT name FROM sqlite_master WHERE type='table'")).fetchall()
        }
        if "citizen_reports" in existing_tables:
            existing_cols = {
                row[1] for row in conn.execute(text("PRAGMA table_info(citizen_reports)")).fetchall()
            }
            for col_name, col_def in report_alter_cols:
                if col_name not in existing_cols:
                    conn.execute(text(f"ALTER TABLE citizen_reports ADD COLUMN {col_name} {col_def}"))
            conn.execute(text("UPDATE citizen_reports SET status = 'Submitted' WHERE status = 'open'"))
            conn.execute(text("UPDATE citizen_reports SET status = 'Resolved' WHERE status = 'resolved'"))
            conn.execute(text("UPDATE citizen_reports SET report_code = 'RPT-' || printf('%04d', id) WHERE report_code IS NULL"))

        if "maintenance_tasks" in existing_tables:
            existing_cols = {
                row[1] for row in conn.execute(text("PRAGMA table_info(maintenance_tasks)")).fetchall()
            }
            for col_name, col_def in task_alter_cols:
                if col_name not in existing_cols:
                    conn.execute(text(f"ALTER TABLE maintenance_tasks ADD COLUMN {col_name} {col_def}"))

        if "users" in existing_tables:
            user_cols = {
                row[1] for row in conn.execute(text("PRAGMA table_info(users)")).fetchall()
            }
            if "phone_number" not in user_cols:
                conn.execute(text("ALTER TABLE users ADD COLUMN phone_number VARCHAR(20)"))
            if "phone_verified" not in user_cols:
                conn.execute(text("ALTER TABLE users ADD COLUMN phone_verified BOOLEAN NOT NULL DEFAULT 0"))
            conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS ix_users_phone_number ON users (phone_number)"))


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency providing a scoped SQLAlchemy session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
