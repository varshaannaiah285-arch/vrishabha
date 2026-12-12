from datetime import datetime, timezone
from pathlib import Path
import uuid
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.config import ALLOWED_IMAGE_EXTENSIONS, MAX_UPLOAD_BYTES, REPORTS_UPLOADS_DIR
from app.database import get_db
from app.models import CitizenReport, Drain
from app.schemas import CitizenReportCreateResponse, CitizenReportOut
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


async def _save_uploaded_photo(photo: UploadFile | None, dest_dir: Path, url_prefix: str) -> str | None:
    if photo is None or not photo.filename:
        return None
    ext = Path(photo.filename).suffix.lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise HTTPException(
            status_code=422,
            detail=f"Unsupported photo extension '{ext}'. Allowed: {sorted(ALLOWED_IMAGE_EXTENSIONS)}",
        )
    content = await photo.read()
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=422, detail="Uploaded photo exceeds 8 MB limit.")
    dest_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid.uuid4().hex}{ext}"
    (dest_dir / filename).write_bytes(content)
    return f"{url_prefix}/{filename}"


@router.get("", response_model=list[CitizenReportOut])
def list_reports(
    drain_id: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
):
    query = db.query(CitizenReport).order_by(desc(CitizenReport.created_at), desc(CitizenReport.id))
    if drain_id:
        query = query.filter(CitizenReport.drain_id == drain_id)
    if status_filter:
        query = query.filter(CitizenReport.status == status_filter)
    return [CitizenReportOut.model_validate(r) for r in query.all()]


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
    photo: UploadFile | None = File(default=None),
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

    report = CitizenReport(
        drain_id=matched_drain.id if matched_drain else None,
        reporter_name=reporter_name.strip() or "Anonymous Citizen",
        location_text=location_text.strip(),
        latitude=latitude,
        longitude=longitude,
        issue_type=issue_type,
        severity_reported=severity_reported,
        description=description.strip(),
        photo_url=photo_url,
        status="open",
        is_demo_data=False,
        created_at=datetime.now(timezone.utc),
    )
    db.add(report)
    db.flush()

    updated_assessment = None
    if matched_drain is not None:
        assess_all_drains(db)
        assessment = assess_drain(db, matched_drain, sync_alerts=True)
        updated_assessment = serialize_assessment(assessment)

    db.commit()
    db.refresh(report)

    return CitizenReportCreateResponse(
        report=CitizenReportOut.model_validate(report),
        matched_drain_id=matched_drain.id if matched_drain else None,
        matching_note=matching_note,
        updated_risk_assessment=updated_assessment,
    )
