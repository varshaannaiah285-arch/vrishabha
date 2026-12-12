from datetime import datetime, timezone
from pathlib import Path
import uuid
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.config import (
    ALLOWED_AUDIO_EXTENSIONS,
    ALLOWED_IMAGE_EXTENSIONS,
    AUDIO_UPLOADS_DIR,
    MAX_UPLOAD_BYTES,
    REPORTS_UPLOADS_DIR,
)
from app.database import get_db
from app.models import (
    CitizenReport,
    Drain,
    MaintenanceTask,
    ReportAuditLog,
    RiskAssessment,
    User,
)
from app.schemas import (
    CitizenReportCreateResponse,
    CitizenReportOut,
    ReportAuditLogOut,
    ReportStatusUpdateRequest,
)
from app.services.auth import require_admin
from app.services.intelligence import assess_all_drains, assess_drain, find_nearest_drain
from app.services.serializers import serialize_assessment

router = APIRouter(prefix="/api/reports", tags=["Citizen Reports"])

VALID_ISSUE_TYPES = {
    "surface_waterlogging",
    "visible_trash_clog",
    "overflowing_grate",
    "foul_odor_stagnation",
    "structural_damage",
}
VALID_SEVERITIES = {"low", "moderate", "high", "critical"}
VALID_REPORT_STATUSES = {
    "Submitted",
    "Under Review",
    "Acknowledged",
    "Assigned",
    "In Progress",
    "Resolved",
    "Rejected",
}


async def _save_uploaded_file(
    upload: UploadFile | None,
    dest_dir: Path,
    url_prefix: str,
    allowed_exts: set[str],
    label: str,
) -> str | None:
    if upload is None or not upload.filename:
        return None
    ext = Path(upload.filename).suffix.lower()
    if ext not in allowed_exts:
        raise HTTPException(
            status_code=422,
            detail=f"Unsupported {label} extension '{ext}'. Allowed: {sorted(allowed_exts)}",
        )
    content = await upload.read()
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=422, detail=f"Uploaded {label} exceeds 8 MB limit.")
    dest_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid.uuid4().hex}{ext}"
    (dest_dir / filename).write_bytes(content)
    return f"{url_prefix}/{filename}"


async def _save_uploaded_photo(photo: UploadFile | None, dest_dir: Path, url_prefix: str) -> str | None:
    return await _save_uploaded_file(photo, dest_dir, url_prefix, ALLOWED_IMAGE_EXTENSIONS, "photo")


def _serialize_report(db: Session, report: CitizenReport) -> CitizenReportOut:
    drain = report.drain
    linked_risk_level = report.severity_reported
    linked_risk_score = None
    if drain:
        latest_assess = (
            db.query(RiskAssessment)
            .filter(RiskAssessment.drain_id == drain.id)
            .order_by(desc(RiskAssessment.assessed_at), desc(RiskAssessment.id))
            .first()
        )
        if latest_assess:
            linked_risk_level = latest_assess.risk_status
            linked_risk_score = latest_assess.risk_score

    logs = (
        db.query(ReportAuditLog)
        .filter(ReportAuditLog.report_id == report.id)
        .order_by(ReportAuditLog.created_at.asc(), ReportAuditLog.id.asc())
        .all()
    )
    return CitizenReportOut(
        id=report.id,
        report_code=report.report_code or f"RPT-{report.id:04d}",
        drain_id=report.drain_id,
        drain_name=drain.name if drain else None,
        zone=drain.zone if drain else None,
        linked_risk_level=linked_risk_level,
        linked_risk_score=linked_risk_score,
        reporter_name=report.reporter_name,
        location_text=report.location_text,
        latitude=report.latitude,
        longitude=report.longitude,
        issue_type=report.issue_type,
        severity_reported=report.severity_reported,
        description=report.description,
        voice_transcript=report.voice_transcript,
        photo_url=report.photo_url,
        audio_url=report.audio_url,
        language=report.language or "en",
        status=report.status,
        assigned_authority=report.assigned_authority,
        acknowledged_by=report.acknowledged_by,
        acknowledged_at=report.acknowledged_at,
        resolved_by=report.resolved_by,
        resolved_at=report.resolved_at,
        resolution_notes=report.resolution_notes,
        rejection_reason=report.rejection_reason,
        is_demo_data=report.is_demo_data,
        created_at=report.created_at,
        audit_logs=[ReportAuditLogOut.model_validate(l) for l in logs],
    )


@router.get("", response_model=list[CitizenReportOut])
def list_reports(
    drain_id: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    risk_level: str | None = Query(default=None),
    location: str | None = Query(default=None),
    date_from: str | None = Query(default=None),
    date_to: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    query = db.query(CitizenReport).order_by(desc(CitizenReport.created_at), desc(CitizenReport.id))
    if drain_id:
        query = query.filter(CitizenReport.drain_id == drain_id)
    if status_filter:
        query = query.filter(CitizenReport.status == status_filter)
    reports = [_serialize_report(db, r) for r in query.all()]

    if risk_level:
        rl = risk_level.lower()
        reports = [r for r in reports if (r.linked_risk_level or r.severity_reported).lower() == rl]
    if location:
        loc_q = location.strip().lower()
        reports = [
            r
            for r in reports
            if loc_q in r.location_text.lower()
            or (r.zone and loc_q in r.zone.lower())
            or (r.drain_name and loc_q in r.drain_name.lower())
        ]
    if date_from:
        reports = [r for r in reports if r.created_at.date().isoformat() >= date_from]
    if date_to:
        reports = [r for r in reports if r.created_at.date().isoformat() <= date_to]
    return reports


@router.get("/{report_id}", response_model=CitizenReportOut)
def get_report_detail(report_id: int, db: Session = Depends(get_db)):
    report = db.query(CitizenReport).filter(CitizenReport.id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail=f"Report {report_id} was not found.")
    return _serialize_report(db, report)


@router.post("", response_model=CitizenReportCreateResponse, status_code=status.HTTP_201_CREATED)
async def create_report(
    location_text: str = Form(..., min_length=2, max_length=200),
    description: str = Form(..., min_length=3),
    issue_type: str = Form(default="surface_waterlogging"),
    severity_reported: str = Form(default="moderate"),
    reporter_name: str = Form(default="Anonymous Citizen"),
    drain_id: str | None = Form(default=None),
    latitude: float | None = Form(default=None),
    longitude: float | None = Form(default=None),
    voice_transcript: str | None = Form(default=None),
    language: str = Form(default="en"),
    photo: UploadFile | None = File(default=None),
    audio: UploadFile | None = File(default=None),
    db: Session = Depends(get_db),
):
    if issue_type not in VALID_ISSUE_TYPES:
        raise HTTPException(status_code=422, detail=f"Invalid issue_type '{issue_type}'.")
    if severity_reported not in VALID_SEVERITIES:
        raise HTTPException(status_code=422, detail=f"Invalid severity_reported '{severity_reported}'.")

    matched_drain: Drain | None = None
    matching_note = "No drain matched; report logged for manual triage."

    if drain_id:
        matched_drain = db.query(Drain).filter(Drain.id == drain_id).first()
        if not matched_drain:
            raise HTTPException(status_code=404, detail=f"Drain '{drain_id}' was not found.")
        matching_note = f"Linked directly to {matched_drain.id} ({matched_drain.name})."
    elif latitude is not None and longitude is not None:
        matched_drain, dist = find_nearest_drain(db, latitude, longitude, max_km=1.5)
        if matched_drain:
            matching_note = f"Auto-matched to nearest drain {matched_drain.id} ({dist:.2f} km away)."
        else:
            matching_note = "Coordinates outside 1.5 km radius of registered drains; logged unmatched."

    photo_url = await _save_uploaded_photo(photo, REPORTS_UPLOADS_DIR, "/uploads/reports")
    audio_url = await _save_uploaded_file(audio, AUDIO_UPLOADS_DIR, "/uploads/audio", ALLOWED_AUDIO_EXTENSIONS, "audio")

    now = datetime.now(timezone.utc)
    report = CitizenReport(
        drain_id=matched_drain.id if matched_drain else None,
        reporter_name=reporter_name.strip() or "Anonymous Citizen",
        location_text=location_text.strip(),
        latitude=latitude if latitude is not None else (matched_drain.latitude if matched_drain else None),
        longitude=longitude if longitude is not None else (matched_drain.longitude if matched_drain else None),
        issue_type=issue_type,
        severity_reported=severity_reported,
        description=description.strip(),
        voice_transcript=voice_transcript.strip() if voice_transcript else None,
        photo_url=photo_url,
        audio_url=audio_url,
        language=language or "en",
        status="Submitted",
        is_demo_data=False,
        created_at=now,
    )
    db.add(report)
    db.flush()
    report.report_code = f"RPT-{report.id:04d}"

    db.add(
        ReportAuditLog(
            report_id=report.id,
            actor_user_id=None,
            actor_name=report.reporter_name,
            actor_role="Citizen / Reporter",
            previous_status="New",
            new_status="Submitted",
            note=matching_note,
            created_at=now,
        )
    )
    db.flush()

    updated_assessment = None
    if matched_drain is not None:
        assess_all_drains(db)
        assessment = assess_drain(db, matched_drain, sync_alerts=True)
        updated_assessment = serialize_assessment(assessment)

    db.commit()
    db.refresh(report)

    return CitizenReportCreateResponse(
        report=_serialize_report(db, report),
        matched_drain_id=matched_drain.id if matched_drain else None,
        matching_note=matching_note,
        updated_risk_assessment=updated_assessment,
    )


@router.patch("/{report_id}/status", response_model=CitizenReportOut)
def update_report_status_admin_only(
    report_id: int,
    payload: ReportStatusUpdateRequest,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """
    Strictly Admin-only report workflow management with full audit logging.
    Non-admin roles receive HTTP 403 Forbidden.
    """
    report = db.query(CitizenReport).filter(CitizenReport.id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail=f"Report {report_id} was not found.")

    new_status = payload.status
    if new_status == "Rejected" and not (payload.rejection_reason or payload.note):
        raise HTTPException(status_code=422, detail="A rejection_reason is required when rejecting a report.")
    if new_status == "Assigned" and not (payload.assigned_authority or report.assigned_authority):
        raise HTTPException(status_code=422, detail="assigned_authority is required when assigning a report.")

    prev_status = report.status
    now = datetime.now(timezone.utc)
    report.status = new_status

    if new_status == "Acknowledged":
        report.acknowledged_by = admin_user.full_name
        report.acknowledged_at = now
    elif new_status == "Assigned":
        report.assigned_authority = payload.assigned_authority or report.assigned_authority
        if not report.acknowledged_by:
            report.acknowledged_by = admin_user.full_name
            report.acknowledged_at = now
        if payload.create_maintenance_task and report.drain_id:
            db.add(
                MaintenanceTask(
                    drain_id=report.drain_id,
                    report_id=report.id,
                    title=f"Investigate Report {report.report_code or report.id}: {report.issue_type.replace('_', ' ')}",
                    description=report.description,
                    priority_score_at_creation=70,
                    status="pending",
                    assigned_team=report.assigned_authority or "Assigned Crew",
                    before_notes=f"Assigned by Admin {admin_user.full_name} from report {report.report_code or report.id}.",
                    created_at=now,
                    updated_at=now,
                )
            )
    elif new_status == "In Progress":
        if payload.assigned_authority:
            report.assigned_authority = payload.assigned_authority
    elif new_status == "Resolved":
        report.resolved_by = admin_user.full_name
        report.resolved_at = now
        report.resolution_notes = payload.resolution_notes or payload.note or "Verified and resolved by Administrator."
        if report.drain_id:
            drain = db.query(Drain).filter(Drain.id == report.drain_id).first()
            if drain:
                db.flush()
                assess_drain(db, drain, sync_alerts=True)
    elif new_status == "Rejected":
        report.rejection_reason = payload.rejection_reason or payload.note
        report.resolved_by = admin_user.full_name
        report.resolved_at = now
        if report.drain_id:
            drain = db.query(Drain).filter(Drain.id == report.drain_id).first()
            if drain:
                db.flush()
                assess_drain(db, drain, sync_alerts=True)

    audit_note = payload.note or payload.resolution_notes or payload.rejection_reason or (
        f"Assigned to {report.assigned_authority}" if new_status == "Assigned" else None
    )
    db.add(
        ReportAuditLog(
            report_id=report.id,
            actor_user_id=admin_user.id,
            actor_name=admin_user.full_name,
            actor_role=admin_user.role,
            previous_status=prev_status,
            new_status=new_status,
            note=audit_note,
            created_at=now,
        )
    )
    db.commit()
    db.refresh(report)
    return _serialize_report(db, report)
