import re
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Alert, CitizenReport, Drain, MaintenanceTask, RiskAssessment, SensorReading, User, UserSession, WeatherSnapshot
from app.schemas import (
    AuthTokenResponse,
    ForgotPasswordRequest,
    LoginRequest,
    PhoneOtpCompleteRegistrationRequest,
    PhoneOtpSendRequest,
    PhoneOtpVerifyRequest,
    PhoneOtpVerifyResponse,
    RegisterRequest,
    UserOut,
)
from app.services.auth import (
    VALID_ROLES,
    create_user_session,
    get_current_session,
    get_current_user,
    hash_password,
    verify_password,
)
from app.services.phone_otp import (
    complete_phone_registration,
    get_phone_auth_status,
    send_phone_otp,
    verify_phone_otp,
)
from app.services.serializers import serialize_alert, serialize_drain_summary, serialize_task

router = APIRouter(tags=["Authentication & Protected Dashboard"])

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@router.post("/api/auth/register", response_model=AuthTokenResponse, status_code=status.HTTP_201_CREATED)
def register_user(payload: RegisterRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    if not EMAIL_REGEX.match(email):
        raise HTTPException(status_code=422, detail="Please enter a valid email address.")
    if payload.password != payload.confirm_password:
        raise HTTPException(status_code=422, detail="Password and confirm password do not match.")
    if not any(c.isalpha() for c in payload.password) or not any(c.isdigit() for c in payload.password):
        raise HTTPException(
            status_code=422,
            detail="Password must be at least 8 characters and include both letters and numbers.",
        )
    if payload.role not in VALID_ROLES:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid role '{payload.role}'. Choose one of: {sorted(VALID_ROLES)}",
        )

    existing = db.query(User).filter(User.email == email).first()
    if existing:
        raise HTTPException(status_code=409, detail="An account with this email already exists.")

    user = User(
        full_name=payload.full_name.strip(),
        email=email,
        password_hash=hash_password(payload.password),
        role=payload.role,
        is_active=True,
        created_at=datetime.now(timezone.utc),
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token, expires_at = create_user_session(db, user, remember_me=False)
    return AuthTokenResponse(
        access_token=token,
        expires_at=expires_at,
        user=UserOut.model_validate(user),
    )


@router.post("/api/auth/login", response_model=AuthTokenResponse)
def login_user(payload: LoginRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email address or password.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account has been deactivated.",
        )

    token, expires_at = create_user_session(db, user, remember_me=payload.remember_me)
    return AuthTokenResponse(
        access_token=token,
        expires_at=expires_at,
        user=UserOut.model_validate(user),
    )


@router.post("/api/auth/logout")
def logout_user(
    session: UserSession = Depends(get_current_session),
    db: Session = Depends(get_db),
):
    session.revoked = True
    db.commit()
    return {"status": "signed_out", "message": "Session has been securely revoked."}


@router.get("/api/auth/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)):
    return UserOut.model_validate(current_user)


@router.post("/api/auth/forgot-password")
def forgot_password(payload: ForgotPasswordRequest):
    email = payload.email.strip().lower()
    if not EMAIL_REGEX.match(email):
        raise HTTPException(status_code=422, detail="Please provide a valid email address.")
    return {
        "status": "accepted",
        "message": (
            "If an account matches this email, password recovery instructions apply. "
            "For this local hackathon prototype, contact the system administrator or register a new operator account."
        ),
    }


@router.get("/api/auth/phone/status")
def phone_otp_status():
    return get_phone_auth_status()


@router.post("/api/auth/phone/send-otp")
async def send_phone_otp_endpoint(
    payload: PhoneOtpSendRequest,
    db: Session = Depends(get_db),
):
    return await send_phone_otp(db=db, raw_phone=payload.phone_number)


@router.post("/api/auth/phone/verify-otp", response_model=PhoneOtpVerifyResponse)
async def verify_phone_otp_endpoint(
    payload: PhoneOtpVerifyRequest,
    db: Session = Depends(get_db),
):
    outcome = await verify_phone_otp(
        db=db,
        raw_phone=payload.phone_number,
        otp_code=payload.otp_code,
        full_name=payload.full_name,
        role=payload.role,
    )
    if outcome.get("requires_registration"):
        return PhoneOtpVerifyResponse(
            is_new_user=True,
            requires_registration=True,
            registration_token=outcome["registration_token"],
            phone_number=outcome["phone_number"],
            message="Phone number verified. Please complete your registration to continue.",
        )

    user = outcome["user"]
    token, expires_at = create_user_session(db, user, remember_me=payload.remember_me)
    return PhoneOtpVerifyResponse(
        access_token=token,
        expires_at=expires_at,
        user=UserOut.model_validate(user),
        is_new_user=bool(outcome.get("is_new_user")),
        requires_registration=False,
        phone_number=user.phone_number,
    )


@router.post("/api/auth/phone/complete-registration", response_model=AuthTokenResponse)
def complete_phone_registration_endpoint(
    payload: PhoneOtpCompleteRegistrationRequest,
    db: Session = Depends(get_db),
):
    user = complete_phone_registration(
        db=db,
        raw_phone=payload.phone_number,
        registration_token=payload.registration_token,
        full_name=payload.full_name,
        role=payload.role,
    )
    token, expires_at = create_user_session(db, user, remember_me=payload.remember_me)
    return AuthTokenResponse(
        access_token=token,
        expires_at=expires_at,
        user=UserOut.model_validate(user),
    )


@router.get("/api/dashboard/summary")
def get_protected_dashboard_summary(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Protected dashboard payload verifying authenticated access before returning command-center data."""
    drains = db.query(Drain).order_by(Drain.id.asc()).all()
    drain_summaries = [serialize_drain_summary(db, d) for d in drains]

    sensor_monitored = sum(1 for d in drains if d.has_sensor)
    high_risk = 0
    critical_risk = 0
    moderate_risk = 0
    low_risk = 0
    unknown_risk = 0
    hotspots = []

    for ds in drain_summaries:
        a = ds.risk_assessment
        status_val = a.risk_status if a else "unknown"
        if status_val == "critical":
            critical_risk += 1
            hotspots.append(ds)
        elif status_val == "high":
            high_risk += 1
            hotspots.append(ds)
        elif status_val == "moderate":
            moderate_risk += 1
        elif status_val == "low":
            low_risk += 1
        else:
            unknown_risk += 1
        if a and a.monitoring_mode == "sensorless" and status_val in {"moderate", "high", "critical"} and ds not in hotspots:
            hotspots.append(ds)

    active_alerts = (
        db.query(Alert)
        .filter(Alert.status.in_(["active", "acknowledged"]))
        .order_by(desc(Alert.created_at), desc(Alert.id))
        .limit(8)
        .all()
    )
    pending_tasks_count = db.query(MaintenanceTask).filter(MaintenanceTask.status.in_(["pending", "in_progress"])).count()
    recent_tasks = db.query(MaintenanceTask).order_by(desc(MaintenanceTask.updated_at), desc(MaintenanceTask.id)).limit(6).all()
    recent_reports = db.query(CitizenReport).order_by(desc(CitizenReport.created_at), desc(CitizenReport.id)).limit(6).all()
    recent_readings = db.query(SensorReading).order_by(desc(SensorReading.recorded_at), desc(SensorReading.id)).limit(20).all()
    weather = db.query(WeatherSnapshot).order_by(desc(WeatherSnapshot.recorded_at), desc(WeatherSnapshot.id)).first()

    return {
        "user": UserOut.model_validate(current_user).model_dump(),
        "metrics": {
            "total_drains": len(drains),
            "sensor_monitored": sensor_monitored,
            "potential_blockage_hotspots": len(hotspots),
            "high_risk_locations": high_risk + critical_risk,
            "active_alerts": len(active_alerts),
            "pending_maintenance": pending_tasks_count,
        },
        "risk_overview": {
            "overall_status": "critical" if critical_risk > 0 else ("high" if high_risk > 0 else ("moderate" if moderate_risk > 0 else "low")),
            "low": low_risk,
            "moderate": moderate_risk,
            "high": high_risk,
            "critical": critical_risk,
            "unknown": unknown_risk,
        },
        "weather": {
            "rainfall_mm_hr": weather.rainfall_mm_hr if weather else 0.0,
            "rainfall_24h_mm": weather.rainfall_24h_mm if weather else 0.0,
            "forecast_intensity": weather.forecast_intensity if weather else "dry",
            "is_simulated": True,
        },
        "charts": {
            "telemetry_series": [
                {
                    "drain_id": r.drain_id,
                    "water_level_cm": r.water_level_cm,
                    "flow_rate_lps": r.flow_rate_lps,
                    "rainfall_mm_hr": r.rainfall_mm_hr,
                    "recorded_at": r.recorded_at.isoformat(),
                    "is_simulated": r.is_simulated,
                }
                for r in reversed(recent_readings)
            ],
            "incidents_by_zone": [
                {
                    "zone": zone,
                    "incidents": sum(d.historical_incidents for d in drains if d.zone == zone),
                    "drains": sum(1 for d in drains if d.zone == zone),
                }
                for zone in sorted({d.zone for d in drains})
            ],
        },
        "recent_activity": {
            "citizen_reports": [
                {
                    "id": rep.id,
                    "report_code": rep.report_code or f"RPT-{rep.id:04d}",
                    "drain_id": rep.drain_id,
                    "location_text": rep.location_text,
                    "issue_type": rep.issue_type,
                    "severity_reported": rep.severity_reported,
                    "status": rep.status,
                    "assigned_authority": rep.assigned_authority,
                    "description": rep.description,
                    "created_at": rep.created_at.isoformat(),
                }
                for rep in recent_reports
            ],
            "hotspots": [
                {
                    "drain_id": h.id,
                    "name": h.name,
                    "zone": h.zone,
                    "monitoring_mode": h.risk_assessment.monitoring_mode if h.risk_assessment else "unknown",
                    "risk_status": h.risk_assessment.risk_status if h.risk_assessment else "unknown",
                    "risk_score": h.risk_assessment.risk_score if h.risk_assessment else None,
                }
                for h in hotspots[:6]
            ],
            "alerts": [serialize_alert(a).model_dump() for a in active_alerts],
            "maintenance_updates": [serialize_task(t).model_dump() for t in recent_tasks],
        },
        "drains_preview": [d.model_dump() for d in drain_summaries],
    }
