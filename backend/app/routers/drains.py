from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Drain, RiskAssessment
from app.schemas import DrainCreate, DrainDetailOut, DrainSummaryOut
from app.services.intelligence import assess_drain
from app.services.serializers import serialize_drain_detail, serialize_drain_summary

router = APIRouter(prefix="/api/drains", tags=["Drains"])


@router.get("", response_model=list[DrainSummaryOut])
def list_drains(
    zone: str | None = Query(default=None),
    monitoring_mode: str | None = Query(default=None),
    risk_status: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    query = db.query(Drain).order_by(Drain.id.asc())
    if zone:
        query = query.filter(Drain.zone == zone)
    drains = query.all()

    summaries = [serialize_drain_summary(db, d) for d in drains]
    if monitoring_mode:
        summaries = [
            s for s in summaries if s.risk_assessment and s.risk_assessment.monitoring_mode == monitoring_mode
        ]
    if risk_status:
        summaries = [
            s for s in summaries if s.risk_assessment and s.risk_assessment.risk_status == risk_status
        ]
    return summaries


@router.post("", response_model=DrainSummaryOut, status_code=status.HTTP_201_CREATED)
def create_drain(payload: DrainCreate, db: Session = Depends(get_db)):
    if payload.critical_level_cm <= payload.warning_level_cm:
        raise HTTPException(
            status_code=422,
            detail="critical_level_cm must be greater than warning_level_cm.",
        )

    drain_id = payload.id
    if not drain_id:
        existing_count = db.query(Drain).count() + 1
        drain_id = f"DRN-{existing_count:03d}"
        while db.query(Drain).filter(Drain.id == drain_id).first() is not None:
            existing_count += 1
            drain_id = f"DRN-{existing_count:03d}"
    elif db.query(Drain).filter(Drain.id == drain_id).first() is not None:
        raise HTTPException(status_code=409, detail=f"Drain '{drain_id}' already exists.")

    now = datetime.now(timezone.utc)
    drain = Drain(
        id=drain_id,
        name=payload.name,
        zone=payload.zone,
        latitude=payload.latitude,
        longitude=payload.longitude,
        drain_type=payload.drain_type,
        depth_cm=payload.depth_cm,
        warning_level_cm=payload.warning_level_cm,
        critical_level_cm=payload.critical_level_cm,
        has_sensor=payload.has_sensor,
        sensor_id=payload.sensor_id,
        sensor_online=payload.sensor_online if payload.has_sensor else False,
        is_demo_location=payload.is_demo_location,
        historical_incidents=payload.historical_incidents,
        elevation_m=payload.elevation_m,
        population_impact_score=payload.population_impact_score,
        critical_infra_note=payload.critical_infra_note,
        created_at=now,
        updated_at=now,
    )
    db.add(drain)
    db.flush()

    assess_drain(db, drain, sync_alerts=True)
    db.commit()
    db.refresh(drain)
    return serialize_drain_summary(db, drain)


@router.get("/{drain_id}", response_model=DrainDetailOut)
def get_drain(drain_id: str, db: Session = Depends(get_db)):
    drain = db.query(Drain).filter(Drain.id == drain_id).first()
    if not drain:
        raise HTTPException(status_code=404, detail=f"Drain '{drain_id}' was not found.")

    latest_assess = (
        db.query(RiskAssessment)
        .filter(RiskAssessment.drain_id == drain.id)
        .order_by(desc(RiskAssessment.assessed_at), desc(RiskAssessment.id))
        .first()
    )
    if not latest_assess:
        assess_drain(db, drain, sync_alerts=True)
        db.commit()

    return serialize_drain_detail(db, drain)
