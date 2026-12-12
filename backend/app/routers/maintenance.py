import json
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.config import MAINTENANCE_UPLOADS_DIR
from app.database import get_db
from app.models import CitizenReport, Drain, MaintenanceTask, RiskAssessment
from app.routers.reports import _save_uploaded_photo
from app.schemas import (
    MaintenanceTaskCreate,
    MaintenanceTaskOut,
    MaintenanceTaskUpdate,
    PriorityItemOut,
)
from app.services.intelligence import (
    assess_drain,
    build_score_breakdown,
    evaluate_task_before_after_evidence,
    recommended_action_for,
)
from app.services.serializers import serialize_task

router = APIRouter(prefix="/api/maintenance", tags=["Maintenance"])


@router.get("/priority", response_model=list[PriorityItemOut])
def get_cleaning_priority(db: Session = Depends(get_db)):
    drains = db.query(Drain).order_by(Drain.id.asc()).all()
    items: list[PriorityItemOut] = []
    created_any = False

    for drain in drains:
        assess = (
            db.query(RiskAssessment)
            .filter(RiskAssessment.drain_id == drain.id)
            .order_by(desc(RiskAssessment.assessed_at), desc(RiskAssessment.id))
            .first()
        )
        if not assess:
            assess = assess_drain(db, drain, sync_alerts=True)
            created_any = True

        reports_count = (
            db.query(CitizenReport)
            .filter(
                CitizenReport.drain_id == drain.id,
                CitizenReport.status.in_(["open", "Submitted", "Under Review", "Acknowledged", "Assigned", "In Progress", "verified"]),
            )
            .count()
        )
        items.append(
            PriorityItemOut(
                drain_id=drain.id,
                drain_name=drain.name,
                zone=drain.zone,
                has_sensor=drain.has_sensor,
                sensor_online=drain.sensor_online,
                monitoring_mode=assess.monitoring_mode,
                risk_status=assess.risk_status,
                risk_score=assess.risk_score,
                evidence_status=assess.evidence_status,
                cleaning_priority_score=assess.cleaning_priority_score,
                priority_tier=assess.priority_tier,
                confidence=assess.confidence,
                explanation_summary=assess.explanation_summary,
                recommended_action=recommended_action_for(assess),
                score_breakdown=build_score_breakdown(drain, assess, reports_count),
            )
        )

    if created_any:
        db.commit()

    items.sort(key=lambda x: x.cleaning_priority_score, reverse=True)
    return items


@router.get("/tasks", response_model=list[MaintenanceTaskOut])
def list_tasks(
    status_filter: str | None = Query(default=None, alias="status"),
    drain_id: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    query = db.query(MaintenanceTask).order_by(desc(MaintenanceTask.created_at), desc(MaintenanceTask.id))
    if status_filter:
        query = query.filter(MaintenanceTask.status == status_filter)
    if drain_id:
        query = query.filter(MaintenanceTask.drain_id == drain_id)
    return [serialize_task(t) for t in query.all()]


@router.post("/tasks", response_model=MaintenanceTaskOut, status_code=status.HTTP_201_CREATED)
def create_task(payload: MaintenanceTaskCreate, db: Session = Depends(get_db)):
    drain = db.query(Drain).filter(Drain.id == payload.drain_id).first()
    if not drain:
        raise HTTPException(status_code=404, detail=f"Drain '{payload.drain_id}' was not found.")

    latest_assess = (
        db.query(RiskAssessment)
        .filter(RiskAssessment.drain_id == drain.id)
        .order_by(desc(RiskAssessment.assessed_at), desc(RiskAssessment.id))
        .first()
    )
    priority_snapshot = latest_assess.cleaning_priority_score if latest_assess else 50
    now = datetime.now(timezone.utc)

    task = MaintenanceTask(
        drain_id=drain.id,
        title=payload.title,
        description=payload.description,
        priority_score_at_creation=priority_snapshot,
        status="pending",
        assigned_team=payload.assigned_team,
        before_notes=payload.before_notes,
        before_water_level_cm=payload.before_water_level_cm,
        created_at=now,
        updated_at=now,
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return serialize_task(task, drain)


@router.patch("/tasks/{task_id}", response_model=MaintenanceTaskOut)
def update_task(task_id: int, payload: MaintenanceTaskUpdate, db: Session = Depends(get_db)):
    task = db.query(MaintenanceTask).filter(MaintenanceTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail=f"Maintenance task {task_id} was not found.")

    now = datetime.now(timezone.utc)
    update_data = payload.model_dump(exclude_unset=True)
    for field, val in update_data.items():
        setattr(task, field, val)
    task.updated_at = now
    if task.before_photo_url and task.after_photo_url:
        task.evidence_comparison_json = json.dumps(evaluate_task_before_after_evidence(task))

    if payload.status in {"completed", "verified"}:
        task.completed_at = task.completed_at or now
        drain = db.query(Drain).filter(Drain.id == task.drain_id).first()
        if drain:
            drain.last_cleaned_at = now
            drain.updated_at = now
            open_reports = (
                db.query(CitizenReport)
                .filter(
                    CitizenReport.drain_id == drain.id,
                    CitizenReport.status.in_(["open", "Submitted", "Under Review", "Acknowledged", "Assigned", "In Progress", "verified"]),
                )
                .all()
            )
            for rep in open_reports:
                rep.status = "Resolved"
                rep.resolved_at = now
                rep.resolution_notes = rep.resolution_notes or f"Resolved via maintenance task #{task.id}"
            db.flush()
            assess_drain(db, drain, sync_alerts=True)

    db.commit()
    db.refresh(task)
    return serialize_task(task)


@router.post("/tasks/{task_id}/evidence", response_model=MaintenanceTaskOut)
async def upload_task_evidence(
    task_id: int,
    stage: str = Form(..., pattern="^(before|after)$"),
    notes: str | None = Form(default=None),
    water_level_cm: float | None = Form(default=None),
    photo: UploadFile | None = File(default=None),
    db: Session = Depends(get_db),
):
    task = db.query(MaintenanceTask).filter(MaintenanceTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail=f"Maintenance task {task_id} was not found.")

    photo_url = await _save_uploaded_photo(photo, MAINTENANCE_UPLOADS_DIR, "/uploads/maintenance")
    now = datetime.now(timezone.utc)

    if stage == "before":
        if notes is not None:
            task.before_notes = notes
        if water_level_cm is not None:
            task.before_water_level_cm = water_level_cm
        if photo_url is not None:
            task.before_photo_url = photo_url
        if task.status == "pending":
            task.status = "in_progress"
    else:
        if notes is not None:
            task.after_notes = notes
        if water_level_cm is not None:
            task.after_water_level_cm = water_level_cm
        if photo_url is not None:
            task.after_photo_url = photo_url
        if task.status in {"pending", "in_progress"}:
            task.status = "completed"
            task.completed_at = now
            drain = db.query(Drain).filter(Drain.id == task.drain_id).first()
            if drain:
                drain.last_cleaned_at = now
                open_reports = (
                    db.query(CitizenReport)
                    .filter(
                        CitizenReport.drain_id == drain.id,
                        CitizenReport.status.in_(["open", "Submitted", "Under Review", "Acknowledged", "Assigned", "In Progress", "verified"]),
                    )
                    .all()
                )
                for rep in open_reports:
                    rep.status = "Resolved"
                    rep.resolved_at = now
                    rep.resolution_notes = rep.resolution_notes or f"Resolved via maintenance task #{task.id}"
                db.flush()
                assess_drain(db, drain, sync_alerts=True)

    task.updated_at = now
    if task.before_photo_url and task.after_photo_url:
        task.evidence_comparison_json = json.dumps(evaluate_task_before_after_evidence(task))
    db.commit()
    db.refresh(task)
    return serialize_task(task)
