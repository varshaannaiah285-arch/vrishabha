from datetime import datetime, timezone
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Drain(Base):
    __tablename__ = "drains"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    zone: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    drain_type: Mapped[str] = mapped_column(String(40), nullable=False, default="storm_grate")
    depth_cm: Mapped[float] = mapped_column(Float, nullable=False, default=150.0)
    warning_level_cm: Mapped[float] = mapped_column(Float, nullable=False, default=95.0)
    critical_level_cm: Mapped[float] = mapped_column(Float, nullable=False, default=125.0)
    has_sensor: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    sensor_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    sensor_online: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_demo_location: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    historical_incidents: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    elevation_m: Mapped[float] = mapped_column(Float, nullable=False, default=15.0)
    population_impact_score: Mapped[float] = mapped_column(Float, nullable=False, default=60.0)
    critical_infra_note: Mapped[str | None] = mapped_column(String(160), nullable=True)
    last_cleaned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    readings: Mapped[list["SensorReading"]] = relationship(back_populates="drain", cascade="all, delete-orphan")
    reports: Mapped[list["CitizenReport"]] = relationship(back_populates="drain")
    assessments: Mapped[list["RiskAssessment"]] = relationship(back_populates="drain", cascade="all, delete-orphan")
    alerts: Mapped[list["Alert"]] = relationship(back_populates="drain", cascade="all, delete-orphan")
    maintenance_tasks: Mapped[list["MaintenanceTask"]] = relationship(back_populates="drain", cascade="all, delete-orphan")


class SensorReading(Base):
    __tablename__ = "sensor_readings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    drain_id: Mapped[str] = mapped_column(String(32), ForeignKey("drains.id", ondelete="CASCADE"), nullable=False, index=True)
    water_level_cm: Mapped[float] = mapped_column(Float, nullable=False)
    flow_rate_lps: Mapped[float] = mapped_column(Float, nullable=False)
    turbidity_ntu: Mapped[float] = mapped_column(Float, nullable=False)
    rainfall_mm_hr: Mapped[float] = mapped_column(Float, nullable=False)
    battery_pct: Mapped[float] = mapped_column(Float, nullable=False, default=90.0)
    is_simulated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    data_source: Mapped[str] = mapped_column(String(40), nullable=False, default="simulated_iot")
    scenario_tag: Mapped[str | None] = mapped_column(String(64), nullable=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, index=True)

    drain: Mapped["Drain"] = relationship(back_populates="readings")


class CitizenReport(Base):
    __tablename__ = "citizen_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    report_code: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    drain_id: Mapped[str | None] = mapped_column(String(32), ForeignKey("drains.id", ondelete="SET NULL"), nullable=True, index=True)
    reporter_name: Mapped[str] = mapped_column(String(80), nullable=False, default="Anonymous Citizen")
    location_text: Mapped[str] = mapped_column(String(200), nullable=False)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    issue_type: Mapped[str] = mapped_column(String(50), nullable=False, default="surface_waterlogging")
    severity_reported: Mapped[str] = mapped_column(String(20), nullable=False, default="moderate")
    description: Mapped[str] = mapped_column(Text, nullable=False)
    voice_transcript: Mapped[str | None] = mapped_column(Text, nullable=True)
    normalised_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    photo_url: Mapped[str | None] = mapped_column(String(255), nullable=True)
    audio_url: Mapped[str | None] = mapped_column(String(255), nullable=True)
    image_analysis_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    language: Mapped[str] = mapped_column(String(16), nullable=False, default="en")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="Submitted")
    submitted_by_user_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    assigned_authority: Mapped[str | None] = mapped_column(String(120), nullable=True)
    acknowledged_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolved_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolution_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_demo_data: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, index=True)

    drain: Mapped["Drain | None"] = relationship(back_populates="reports")
    audit_logs: Mapped[list["ReportAuditLog"]] = relationship(back_populates="report", cascade="all, delete-orphan")
    images: Mapped[list["ReportImage"]] = relationship(back_populates="report", cascade="all, delete-orphan")


class ReportImage(Base):
    __tablename__ = "report_images"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    report_id: Mapped[int] = mapped_column(Integer, ForeignKey("citizen_reports.id", ondelete="CASCADE"), nullable=False, index=True)
    file_url: Mapped[str] = mapped_column(String(255), nullable=False)
    uploaded_by_user_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    location_text: Mapped[str | None] = mapped_column(String(200), nullable=True)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    analysis_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    report: Mapped["CitizenReport"] = relationship(back_populates="images")


class ReportAuditLog(Base):
    __tablename__ = "report_audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    report_id: Mapped[int] = mapped_column(Integer, ForeignKey("citizen_reports.id", ondelete="CASCADE"), nullable=False, index=True)
    actor_user_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    actor_name: Mapped[str] = mapped_column(String(120), nullable=False)
    actor_role: Mapped[str] = mapped_column(String(64), nullable=False)
    previous_status: Mapped[str] = mapped_column(String(32), nullable=False)
    new_status: Mapped[str] = mapped_column(String(32), nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, index=True)

    report: Mapped["CitizenReport"] = relationship(back_populates="audit_logs")


class WeatherSnapshot(Base):
    __tablename__ = "weather_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    zone: Mapped[str] = mapped_column(String(80), nullable=False, index=True, default="CITYWIDE")
    rainfall_mm_hr: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    rainfall_24h_mm: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    forecast_intensity: Mapped[str] = mapped_column(String(30), nullable=False, default="dry")
    is_simulated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, index=True)


class RiskAssessment(Base):
    __tablename__ = "risk_assessments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    drain_id: Mapped[str] = mapped_column(String(32), ForeignKey("drains.id", ondelete="CASCADE"), nullable=False, index=True)
    monitoring_mode: Mapped[str] = mapped_column(String(32), nullable=False)
    risk_status: Mapped[str] = mapped_column(String(24), nullable=False)
    risk_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    blockage_probability: Mapped[float | None] = mapped_column(Float, nullable=True)
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    evidence_status: Mapped[str] = mapped_column(String(32), nullable=False)
    cleaning_priority_score: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    priority_tier: Mapped[str] = mapped_column(String(24), nullable=False, default="routine")
    explanation_summary: Mapped[str] = mapped_column(Text, nullable=False)
    explanation_factors_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    assessment_payload_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    assessment_method: Mapped[str] = mapped_column(String(64), nullable=False)
    assessed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, index=True)

    drain: Mapped["Drain"] = relationship(back_populates="assessments")


class Alert(Base):
    __tablename__ = "alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    drain_id: Mapped[str] = mapped_column(String(32), ForeignKey("drains.id", ondelete="CASCADE"), nullable=False, index=True)
    alert_type: Mapped[str] = mapped_column(String(40), nullable=False)
    severity: Mapped[str] = mapped_column(String(20), nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    monitoring_mode: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active")
    is_simulated_trigger: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, index=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    drain: Mapped["Drain"] = relationship(back_populates="alerts")


class MaintenanceTask(Base):
    __tablename__ = "maintenance_tasks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    drain_id: Mapped[str] = mapped_column(String(32), ForeignKey("drains.id", ondelete="CASCADE"), nullable=False, index=True)
    report_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    priority_score_at_creation: Mapped[int] = mapped_column(Integer, nullable=False, default=50)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    assigned_team: Mapped[str] = mapped_column(String(80), nullable=False, default="Unassigned")
    before_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    before_photo_url: Mapped[str | None] = mapped_column(String(255), nullable=True)
    before_water_level_cm: Mapped[float | None] = mapped_column(Float, nullable=True)
    after_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    after_photo_url: Mapped[str | None] = mapped_column(String(255), nullable=True)
    after_water_level_cm: Mapped[float | None] = mapped_column(Float, nullable=True)
    evidence_comparison_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    drain: Mapped["Drain"] = relationship(back_populates="maintenance_tasks")


class SimulationState(Base):
    __tablename__ = "simulation_state"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    active_scenario: Mapped[str] = mapped_column(String(64), nullable=False, default="normal_baseline")
    rainfall_mm_hr: Mapped[float] = mapped_column(Float, nullable=False, default=14.0)
    tick_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    is_running: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    last_tick_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="Baseline urban drainage simulation.")


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(180), nullable=False, unique=True, index=True)
    phone_number: Mapped[str | None] = mapped_column(String(20), nullable=True, unique=True, index=True)
    phone_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(64), nullable=False, default="Monitoring Operator")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    sessions: Mapped[list["UserSession"]] = relationship(back_populates="user", cascade="all, delete-orphan")


class PhoneOtpChallenge(Base):
    __tablename__ = "phone_otp_challenges"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    phone_e164: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    otp_hash: Mapped[str | None] = mapped_column(String(128), nullable=True)
    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    consumed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    resend_available_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)


class UserSession(Base):
    __tablename__ = "user_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    token_hash: Mapped[str] = mapped_column(String(128), nullable=False, unique=True, index=True)
    remember_me: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    revoked: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    user: Mapped["User"] = relationship(back_populates="sessions")


class UserSetting(Base):
    __tablename__ = "user_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)
    language: Mapped[str] = mapped_column(String(16), nullable=False, default="en")
    map_default_view: Mapped[str] = mapped_column(String(32), nullable=False, default="catchment")
    map_default_layer: Mapped[str] = mapped_column(String(32), nullable=False, default="all")
    show_drain_nodes: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    show_citizen_reports: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    show_risk_markers: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    notify_critical: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    notify_high: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    notify_reports: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    notify_maintenance: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    theme_mode: Mapped[str] = mapped_column(String(16), nullable=False, default="light")
    date_format: Mapped[str] = mapped_column(String(32), nullable=False, default="DD MMM YYYY")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)
