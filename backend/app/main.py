from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from app.config import DATA_DIR, FRONTEND_DIR, UPLOADS_DIR, ensure_directories, get_cors_origins
from app.database import Base, SessionLocal, engine, run_additive_migrations
from app.routers import alerts, assistant, auth, drains, intelligence, maintenance, readings, reports, settings, simulation
from app.services.phone_otp import get_phone_auth_status
from app.services.seed import seed_initial_data


@asynccontextmanager
async def lifespan(_app: FastAPI):
    ensure_directories()
    Base.metadata.create_all(bind=engine)
    run_additive_migrations()
    db = SessionLocal()
    try:
        seed_initial_data(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title="VRISHABHA API",
    version="1.0.0",
    description=(
        "Intelligent Urban Drainage Monitoring, Blockage Detection and Early-Warning System "
        "(METANOIA 2026 Hackathon Prototype). Simulated IoT telemetry and rule-based heuristics."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_cors_origins(),
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(HTTPException)
async def http_exception_handler(_request: Request, exc: HTTPException):
    code_map = {
        401: "UNAUTHORIZED",
        403: "FORBIDDEN",
        404: "NOT_FOUND",
        409: "CONFLICT",
        422: "VALIDATION_ERROR",
        400: "BAD_REQUEST",
    }
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": {
                "code": code_map.get(exc.status_code, "HTTP_ERROR"),
                "message": str(exc.detail),
            }
        },
    )


@app.get("/api/health", tags=["Health"])
def health_check():
    db_ok = False
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False

    phone_status = get_phone_auth_status()
    return {
        "status": "ok" if db_ok else "degraded",
        "service": "VRISHABHA API",
        "database_connected": db_ok,
        "uploads_ready": UPLOADS_DIR.exists(),
        "data_dir": str(DATA_DIR),
        "environment": phone_status.get("environment", "development"),
        "phone_auth_demo_mode": phone_status.get("demo_mode", False),
        "frontend_bundle_present": (FRONTEND_DIR / "dist" / "index.html").exists(),
        "prototype_notice": (
            "Hackathon prototype with simulated IoT telemetry, demonstration locations, "
            "and transparent rule-based blockage heuristics."
        ),
    }


app.include_router(auth.router)
app.include_router(assistant.router)
app.include_router(settings.router)
app.include_router(drains.router)
app.include_router(readings.router)
app.include_router(reports.router)
app.include_router(intelligence.router)
app.include_router(maintenance.router)
app.include_router(alerts.router)
app.include_router(simulation.router)

ensure_directories()
app.mount("/uploads", StaticFiles(directory=str(UPLOADS_DIR)), name="uploads")

DIST_DIR = FRONTEND_DIR / "dist"
if DIST_DIR.exists():
    if (DIST_DIR / "assets").exists():
        app.mount("/assets", StaticFiles(directory=str(DIST_DIR / "assets")), name="frontend-assets")

    @app.get("/", include_in_schema=False)
    @app.get("/login", include_in_schema=False)
    @app.get("/register", include_in_schema=False)
    @app.get("/forgot-password", include_in_schema=False)
    @app.get("/org-login", include_in_schema=False)
    @app.get("/org-dashboard", include_in_schema=False)
    @app.get("/org-dashboard/{subpath:path}", include_in_schema=False)
    @app.get("/dashboard", include_in_schema=False)
    @app.get("/dashboard/{subpath:path}", include_in_schema=False)
    def serve_spa(subpath: str = ""):
        return FileResponse(str(DIST_DIR / "index.html"))

    @app.get("/hero-city.jpg", include_in_schema=False)
    @app.get("/river-then.jpg", include_in_schema=False)
    @app.get("/river-now.jpg", include_in_schema=False)
    @app.get("/journey-intel.jpg", include_in_schema=False)
    @app.get("/journey-beyond.jpg", include_in_schema=False)
    def serve_public_image(request: Request):
        fname = request.url.path.lstrip("/")
        img = DIST_DIR / fname
        if not img.exists():
            raise HTTPException(status_code=404, detail=f"Asset {fname} not found.")
        return FileResponse(str(img))
elif FRONTEND_DIR.exists():
    app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIR)), name="frontend-assets")

    @app.get("/", include_in_schema=False)
    def serve_frontend():
        return FileResponse(str(FRONTEND_DIR / "index.html"))
