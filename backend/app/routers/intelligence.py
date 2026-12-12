from pathlib import Path
import tempfile
from fastapi import APIRouter, Depends, File, Query, UploadFile
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.database import get_db
from app.intelligence import compare_before_after_photos
from app.models import (
    Alert,
    CitizenReport,
    Drain,
    MaintenanceTask,
    RiskAssessment,
    SensorReading,
    SimulationState,
    WeatherSnapshot,
)
from app.services.intelligence import assess_drain, recommended_action_for
from app.services.serializers import serialize_assessment

router = APIRouter(prefix="/api/intelligence", tags=["Intelligence"])


def _latest_assessment_map(db: Session) -> dict[str, RiskAssessment]:
    drains = db.query(Drain).order_by(Drain.id.asc()).all()
    mapping: dict[str, RiskAssessment] = {}
    created_any = False
    for d in drains:
        latest = (
            db.query(RiskAssessment)
            .filter(RiskAssessment.drain_id == d.id)
            .order_by(desc(RiskAssessment.assessed_at), desc(RiskAssessment.id))
            .first()
        )
        if not latest:
            latest = assess_drain(db, d, sync_alerts=True)
            created_any = True
        mapping[d.id] = latest
    if created_any:
        db.commit()
    return mapping


@router.get("/overview")
def get_intelligence_overview(db: Session = Depends(get_db)):
    drains = db.query(Drain).order_by(Drain.id.asc()).all()
    assess_map = _latest_assessment_map(db)

    mode_counts = {
        "sensor_based": 0,
        "sensorless": 0,
        "hybrid": 0,
        "insufficient_evidence": 0,
    }
    risk_counts = {
        "critical": 0,
        "high": 0,
        "moderate": 0,
        "low": 0,
        "unknown": 0,
    }

    priority_rows = []
    zone_incidents: dict[str, dict] = {}
    for drain in drains:
        assess = assess_map[drain.id]
        mode_counts[assess.monitoring_mode] = mode_counts.get(assess.monitoring_mode, 0) + 1
        risk_counts[assess.risk_status] = risk_counts.get(assess.risk_status, 0) + 1

        z = zone_incidents.setdefault(
            drain.zone,
            {"zone": drain.zone, "drains": 0, "historical_incidents": 0, "high_or_critical": 0, "unknown": 0},
        )
        z["drains"] += 1
        z["historical_incidents"] += drain.historical_incidents
        if assess.risk_status in {"high", "critical"}:
            z["high_or_critical"] += 1
        if assess.risk_status == "unknown":
            z["unknown"] += 1

        priority_rows.append(
            {
                "drain_id": drain.id,
                "drain_name": drain.name,
                "zone": drain.zone,
                "monitoring_mode": assess.monitoring_mode,
                "risk_status": assess.risk_status,
                "risk_score": assess.risk_score,
                "cleaning_priority_score": assess.cleaning_priority_score,
                "priority_tier": assess.priority_tier,
                "recommended_action": recommended_action_for(assess),
            }
        )

    priority_rows.sort(key=lambda r: r["cleaning_priority_score"], reverse=True)

    weather = (
        db.query(WeatherSnapshot)
        .order_by(desc(WeatherSnapshot.recorded_at), desc(WeatherSnapshot.id))
        .first()
    )
    sim_state = db.query(SimulationState).filter(SimulationState.id == 1).first()

    # Recent simulated telemetry trend across sensor-equipped drains
    recent_readings = (
        db.query(SensorReading)
        .order_by(desc(SensorReading.recorded_at), desc(SensorReading.id))
        .limit(24)
        .all()
    )
    trend = [
        {
            "drain_id": r.drain_id,
            "water_level_cm": r.water_level_cm,
            "flow_rate_lps": r.flow_rate_lps,
            "turbidity_ntu": r.turbidity_ntu,
            "rainfall_mm_hr": r.rainfall_mm_hr,
            "is_simulated": r.is_simulated,
            "recorded_at": r.recorded_at.isoformat(),
        }
        for r in reversed(recent_readings)
    ]

    active_alerts_count = db.query(Alert).filter(Alert.status.in_(["active", "acknowledged"])).count()
    open_reports_count = db.query(CitizenReport).filter(CitizenReport.status.in_(["open", "verified"])).count()
    pending_tasks_count = db.query(MaintenanceTask).filter(MaintenanceTask.status.in_(["pending", "in_progress"])).count()

    return {
        "summary": {
            "total_drains": len(drains),
            "sensor_based_count": mode_counts["sensor_based"],
            "sensorless_count": mode_counts["sensorless"],
            "hybrid_count": mode_counts["hybrid"],
            "unknown_evidence_count": mode_counts["insufficient_evidence"],
            "critical_count": risk_counts["critical"],
            "high_count": risk_counts["high"],
            "moderate_count": risk_counts["moderate"],
            "low_count": risk_counts["low"],
            "active_alerts_count": active_alerts_count,
            "open_reports_count": open_reports_count,
            "pending_tasks_count": pending_tasks_count,
        },
        "weather": {
            "zone": weather.zone if weather else "CITYWIDE",
            "rainfall_mm_hr": weather.rainfall_mm_hr if weather else 0.0,
            "rainfall_24h_mm": weather.rainfall_24h_mm if weather else 0.0,
            "forecast_intensity": weather.forecast_intensity if weather else "dry",
            "is_simulated": weather.is_simulated if weather else True,
        },
        "simulation": {
            "active_scenario": sim_state.active_scenario if sim_state else "normal_baseline",
            "tick_count": sim_state.tick_count if sim_state else 1,
            "is_simulated": True,
        },
        "top_priorities": priority_rows[:5],
        "historical_analytics": {
            "risk_distribution": risk_counts,
            "mode_distribution": mode_counts,
            "incidents_by_zone": list(zone_incidents.values()),
            "telemetry_trend": trend,
        },
        "methodology_notice": (
            "Prototype intelligence uses transparent rule-based hydraulic heuristics (level-vs-flow divergence, "
            "turbidity, rainfall stress) and sensorless spatial/report fusion. Missing evidence is always marked "
            "as 'unknown' / 'insufficient_evidence' and never as safe."
        ),
    }


@router.get("/risks")
def get_intelligence_risks(
    monitoring_mode: str | None = Query(default=None),
    risk_status: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    drains = db.query(Drain).order_by(Drain.id.asc()).all()
    assess_map = _latest_assessment_map(db)

    items = []
    for drain in drains:
        assess = assess_map[drain.id]
        if monitoring_mode and assess.monitoring_mode != monitoring_mode:
            continue
        if risk_status and assess.risk_status != risk_status:
            continue
        serialized = serialize_assessment(assess).model_dump()
        serialized["drain_name"] = drain.name
        serialized["zone"] = drain.zone
        serialized["has_sensor"] = drain.has_sensor
        serialized["sensor_online"] = drain.sensor_online
        serialized["is_demo_location"] = drain.is_demo_location
        items.append(serialized)

    return items


@router.post("/evidence/compare")
async def compare_evidence_images(
    before_photo: UploadFile = File(...),
    after_photo: UploadFile = File(...),
):
    """Compare uploaded before-cleaning and after-cleaning photos using OpenCV."""
    b_bytes = await before_photo.read()
    a_bytes = await after_photo.read()
    b_ext = Path(before_photo.filename or "before.png").suffix or ".png"
    a_ext = Path(after_photo.filename or "after.png").suffix or ".png"

    with tempfile.TemporaryDirectory() as tmpdir:
        b_path = Path(tmpdir) / f"before{b_ext}"
        a_path = Path(tmpdir) / f"after{a_ext}"
        b_path.write_bytes(b_bytes)
        a_path.write_bytes(a_bytes)
        return compare_before_after_photos(b_path, a_path)


@router.get("/analytics/series")
def get_analytics_series(
    zone: str | None = Query(default=None),
    drain_id: str | None = Query(default=None),
    risk_level: str | None = Query(default=None),
    date_from: str | None = Query(default=None),
    date_to: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    """
    Return interactive time-series and comparison analytics with full per-point
    event metadata (date, time, location, rainfall, water level, risk %, incident/report links).
    """
    drains = db.query(Drain).order_by(Drain.id.asc()).all()
    if zone:
        drains = [d for d in drains if d.zone == zone]
    if drain_id:
        drains = [d for d in drains if d.id == drain_id]

    assess_map = _latest_assessment_map(db)
    if risk_level:
        drains = [d for d in drains if assess_map[d.id].risk_status == risk_level]

    drain_lookup = {d.id: d for d in drains}
    target_ids = list(drain_lookup.keys())

    reports_by_drain: dict[str, CitizenReport] = {}
    for rep in db.query(CitizenReport).order_by(desc(CitizenReport.created_at)).all():
        if rep.drain_id and rep.drain_id not in reports_by_drain:
            reports_by_drain[rep.drain_id] = rep

    readings_query = db.query(SensorReading).order_by(SensorReading.recorded_at.asc(), SensorReading.id.asc())
    if target_ids:
        readings_query = readings_query.filter(SensorReading.drain_id.in_(target_ids))
    else:
        readings_query = readings_query.filter(SensorReading.drain_id == "__NONE__")

    points = []
    for r in readings_query.all():
        iso_date = r.recorded_at.date().isoformat()
        if date_from and iso_date < date_from:
            continue
        if date_to and iso_date > date_to:
            continue

        d = drain_lookup[r.drain_id]
        assess = assess_map[r.drain_id]
        rep = reports_by_drain.get(r.drain_id)
        fill_ratio = r.water_level_cm / max(d.depth_cm, 1.0)
        est_risk = round(min(99.0, max(8.0, fill_ratio * 65.0 + (18.0 if r.flow_rate_lps <= 6.0 else 0.0) + (r.rainfall_mm_hr / 55.0) * 16.0)), 1)
        incident_occurred = r.water_level_cm >= d.warning_level_cm or (r.flow_rate_lps <= 6.0 and fill_ratio >= 0.48)

        points.append(
            {
                "id": r.id,
                "timestamp": r.recorded_at.isoformat(),
                "date": iso_date,
                "time": r.recorded_at.strftime("%H:%M UTC"),
                "drain_id": d.id,
                "drain_name": d.name,
                "zone": d.zone,
                "rainfall_mm_hr": r.rainfall_mm_hr,
                "water_level_cm": r.water_level_cm,
                "flow_rate_lps": r.flow_rate_lps,
                "turbidity_ntu": r.turbidity_ntu,
                "risk_pct": est_risk,
                "risk_status": assess.risk_status,
                "incident_occurred": incident_occurred,
                "related_report_id": rep.report_code or f"RPT-{rep.id:04d}" if rep else None,
                "related_report_summary": rep.description if rep else None,
                "is_simulated": r.is_simulated,
            }
        )

    # Keep latest 40 filtered points for crisp chart readability
    points = points[-40:]

    comparison = []
    for d in drains:
        a = assess_map[d.id]
        latest_r = (
            db.query(SensorReading)
            .filter(SensorReading.drain_id == d.id)
            .order_by(desc(SensorReading.recorded_at), desc(SensorReading.id))
            .first()
        )
        comparison.append(
            {
                "drain_id": d.id,
                "drain_name": d.name,
                "zone": d.zone,
                "risk_pct": a.risk_score if a.risk_score is not None else 0,
                "risk_status": a.risk_status,
                "water_level_cm": latest_r.water_level_cm if latest_r else 0,
                "flow_rate_lps": latest_r.flow_rate_lps if latest_r else 0,
                "historical_incidents": d.historical_incidents,
                "priority_score": a.cleaning_priority_score,
                "is_simulated": latest_r.is_simulated if latest_r else True,
            }
        )

    risk_dist = {"low": 0, "moderate": 0, "high": 0, "critical": 0, "unknown": 0}
    for d in drains:
        st = assess_map[d.id].risk_status
        risk_dist[st] = risk_dist.get(st, 0) + 1

    return {
        "points": points,
        "drain_comparison": comparison,
        "risk_distribution": risk_dist,
        "available_zones": sorted({d.zone for d in db.query(Drain).all()}),
        "available_drains": [{"id": d.id, "name": d.name, "zone": d.zone} for d in db.query(Drain).order_by(Drain.id.asc()).all()],
        "is_simulated": True,
    }
