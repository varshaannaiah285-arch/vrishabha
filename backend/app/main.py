from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.config import FRONTEND_DIR, UPLOADS_DIR, ensure_directories
from app.database import Base, SessionLocal, engine
from app.routers import alerts, drains, intelligence, maintenance, readings, reports, simulation
from app.services.seed import seed_initial_data


@asynccontextmanager
async def lifespan(_app: FastAPI):
    ensure_directories()
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_initial_data(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title="FLOODLINE API",
    version="1.0.0",
    description=(
        "Intelligent Urban Drainage Monitoring, Blockage Detection and Early-Warning System "
        "(METANOIA 2026 Hackathon Prototype). Simulated IoT telemetry and rule-based heuristics."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(HTTPException)
async def http_exception_handler(_request: Request, exc: HTTPException):
    code_map = {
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
    return {
        "status": "ok",
        "service": "FLOODLINE API",
        "prototype_notice": (
            "Hackathon prototype with simulated IoT telemetry, demonstration locations, "
            "and transparent rule-based blockage heuristics."
        ),
    }


app.include_router(drains.router)
app.include_router(readings.router)
app.include_router(reports.router)
app.include_router(intelligence.router)
app.include_router(maintenance.router)
app.include_router(alerts.router)
app.include_router(simulation.router)

ensure_directories()
app.mount("/uploads", StaticFiles(directory=str(UPLOADS_DIR)), name="uploads")

if FRONTEND_DIR.exists():
    app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIR)), name="frontend-assets")

    @app.get("/", include_in_schema=False)
    def serve_frontend():
        return FileResponse(str(FRONTEND_DIR / "index.html"))
