from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Alert
from app.schemas import AlertOut, AlertUpdate
from app.services.serializers import serialize_alert

router = APIRouter(prefix="/api/alerts", tags=["Alerts"])


@router.get("", response_model=list[AlertOut])
def list_alerts(
    status_filter: str | None = Query(default=None, alias="status"),
    severity: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    query = db.query(Alert).order_by(desc(Alert.created_at), desc(Alert.id))
    if status_filter:
        query = query.filter(Alert.status == status_filter)
    if severity:
        query = query.filter(Alert.severity == severity)
    return [serialize_alert(a) for a in query.all()]


@router.patch("/{alert_id}", response_model=AlertOut)
def update_alert(alert_id: int, payload: AlertUpdate, db: Session = Depends(get_db)):
    alert = db.query(Alert).filter(Alert.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail=f"Alert {alert_id} was not found.")
    alert.status = payload.status
    if payload.status == "resolved":
        alert.resolved_at = datetime.now(timezone.utc)
    else:
        alert.resolved_at = None
    db.commit()
    db.refresh(alert)
    return serialize_alert(alert)
