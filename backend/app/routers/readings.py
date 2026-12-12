from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Drain, SensorReading
from app.schemas import RiskAssessmentOut, SensorReadingCreate, SensorReadingOut
from app.services.intelligence import assess_drain
from app.services.serializers import serialize_assessment, serialize_reading

router = APIRouter(prefix="/api/readings", tags=["Sensor Readings"])


@router.post("", status_code=status.HTTP_201_CREATED)
def ingest_reading(payload: SensorReadingCreate, db: Session = Depends(get_db)):
    drain = db.query(Drain).filter(Drain.id == payload.drain_id).first()
    if not drain:
        raise HTTPException(status_code=404, detail=f"Drain '{payload.drain_id}' was not found.")

    now = datetime.now(timezone.utc)
    if not drain.has_sensor:
        drain.has_sensor = True
        drain.sensor_id = drain.sensor_id or f"SIM-IOT-{drain.id}"
    drain.sensor_online = True
    drain.updated_at = now

    reading = SensorReading(
        drain_id=drain.id,
        water_level_cm=payload.water_level_cm,
        flow_rate_lps=payload.flow_rate_lps,
        turbidity_ntu=payload.turbidity_ntu,
        rainfall_mm_hr=payload.rainfall_mm_hr,
        battery_pct=payload.battery_pct,
        is_simulated=payload.is_simulated,
        data_source=payload.data_source,
        scenario_tag=payload.scenario_tag,
        recorded_at=now,
    )
    db.add(reading)
    db.flush()

    assessment = assess_drain(db, drain, sync_alerts=True)
    db.commit()
    db.refresh(reading)
    db.refresh(assessment)

    return {
        "reading": serialize_reading(reading).model_dump(),
        "risk_assessment": serialize_assessment(assessment).model_dump(),
    }


@router.get("/latest")
def get_latest_readings(db: Session = Depends(get_db)):
    drains = db.query(Drain).filter(Drain.has_sensor.is_(True)).order_by(Drain.id.asc()).all()
    items = []
    for drain in drains:
        latest = (
            db.query(SensorReading)
            .filter(SensorReading.drain_id == drain.id)
            .order_by(desc(SensorReading.recorded_at), desc(SensorReading.id))
            .first()
        )
        items.append(
            {
                "drain_id": drain.id,
                "drain_name": drain.name,
                "zone": drain.zone,
                "sensor_id": drain.sensor_id,
                "sensor_online": drain.sensor_online,
                "is_simulated": latest.is_simulated if latest else True,
                "simulated_badge": "SIMULATED IOT DATA" if (not latest or latest.is_simulated) else "MANUAL TEST READING",
                "reading": serialize_reading(latest).model_dump() if latest else None,
            }
        )
    return items
