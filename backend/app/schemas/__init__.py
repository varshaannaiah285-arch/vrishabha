from datetime import datetime
from typing import Any
from pydantic import BaseModel, ConfigDict, Field


class ExplanationFactor(BaseModel):
    factor: str
    observation: str
    impact: str
    source: str


class DrainCreate(BaseModel):
    id: str | None = Field(default=None, max_length=32)
    name: str = Field(min_length=2, max_length=120)
    zone: str = Field(min_length=2, max_length=80)
    latitude: float = Field(ge=-90.0, le=90.0)
    longitude: float = Field(ge=-180.0, le=180.0)
    drain_type: str = Field(default="storm_grate", max_length=40)
    depth_cm: float = Field(default=150.0, gt=10.0, le=1000.0)
    warning_level_cm: float = Field(default=95.0, gt=5.0)
    critical_level_cm: float = Field(default=125.0, gt=5.0)
    has_sensor: bool = False
    sensor_id: str | None = None
    sensor_online: bool = False
    is_demo_location: bool = True
    historical_incidents: int = Field(default=0, ge=0)
    elevation_m: float = Field(default=15.0)
    population_impact_score: float = Field(default=60.0, ge=0.0, le=100.0)
    critical_infra_note: str | None = Field(default=None, max_length=160)


class DrainOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    zone: str
    latitude: float
    longitude: float
    drain_type: str
    depth_cm: float
    warning_level_cm: float
    critical_level_cm: float
    has_sensor: bool
    sensor_id: str | None
    sensor_online: bool
    is_demo_location: bool
    historical_incidents: int
    elevation_m: float
    population_impact_score: float
    critical_infra_note: str | None
    last_cleaned_at: datetime | None
    created_at: datetime
    updated_at: datetime


class SensorReadingCreate(BaseModel):
    drain_id: str = Field(min_length=1, max_length=32)
    water_level_cm: float = Field(ge=0.0, le=1000.0)
    flow_rate_lps: float = Field(ge=0.0, le=5000.0)
    turbidity_ntu: float = Field(ge=0.0, le=5000.0)
    rainfall_mm_hr: float = Field(default=0.0, ge=0.0, le=500.0)
    battery_pct: float = Field(default=92.0, ge=0.0, le=100.0)
    is_simulated: bool = True
    data_source: str = Field(default="simulated_iot", max_length=40)
    scenario_tag: str | None = Field(default=None, max_length=64)


class SensorReadingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    drain_id: str
    water_level_cm: float
    flow_rate_lps: float
    turbidity_ntu: float
    rainfall_mm_hr: float
    battery_pct: float
    is_simulated: bool
    data_source: str
    scenario_tag: str | None
    recorded_at: datetime
    simulated_badge: str = "SIMULATED IOT DATA"


class RiskAssessmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    drain_id: str
    monitoring_mode: str
    risk_status: str
    risk_score: float | None
    blockage_probability: float | None
    confidence: float
    evidence_status: str
    cleaning_priority_score: int
    priority_tier: str
    explanation_summary: str
    explanation_factors: list[ExplanationFactor] = Field(default_factory=list)
    sensor_risk: dict[str, Any] = Field(default_factory=dict)
    sensorless_risk: dict[str, Any] = Field(default_factory=dict)
    combined_risk: dict[str, Any] = Field(default_factory=dict)
    evidence_confidence: dict[str, Any] = Field(default_factory=dict)
    missing_evidence: list[str] = Field(default_factory=list)
    suspected_cause: dict[str, Any] = Field(default_factory=dict)
    priority_breakdown: dict[str, Any] = Field(default_factory=dict)
    risk_explanation: dict[str, Any] = Field(default_factory=dict)
    recommended_action: str = ""
    assessment_method: str
    assessed_at: datetime


class DrainSummaryOut(DrainOut):
    latest_reading: SensorReadingOut | None = None
    risk_assessment: RiskAssessmentOut | None = None
    open_reports_count: int = 0
    active_alerts_count: int = 0


class ReportAuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    report_id: int
    actor_name: str
    actor_role: str
    previous_status: str
    new_status: str
    note: str | None
    created_at: datetime


class CitizenReportOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    report_code: str | None = None
    drain_id: str | None
    drain_name: str | None = None
    zone: str | None = None
    linked_risk_level: str | None = None
    linked_risk_score: float | None = None
    reporter_name: str
    location_text: str
    latitude: float | None
    longitude: float | None
    issue_type: str
    severity_reported: str
    description: str
    voice_transcript: str | None = None
    normalised_description: str | None = None
    photo_url: str | None
    image_urls: list[str] = Field(default_factory=list)
    audio_url: str | None = None
    image_analysis: dict[str, Any] | None = None
    language: str = "en"
    status: str
    submitted_by_user_id: int | None = None
    assigned_authority: str | None = None
    acknowledged_by: str | None = None
    acknowledged_at: datetime | None = None
    resolved_by: str | None = None
    resolved_at: datetime | None = None
    resolution_notes: str | None = None
    rejection_reason: str | None = None
    is_demo_data: bool
    created_at: datetime
    audit_logs: list[ReportAuditLogOut] = Field(default_factory=list)


class ReportStatusUpdateRequest(BaseModel):
    status: str = Field(
        pattern="^(Submitted|Under Review|Acknowledged|Assigned|In Progress|Resolved|Rejected)$"
    )
    assigned_authority: str | None = Field(default=None, max_length=120)
    note: str | None = None
    resolution_notes: str | None = None
    rejection_reason: str | None = None
    create_maintenance_task: bool = False


class CitizenReportCreateResponse(BaseModel):
    report: CitizenReportOut
    matched_drain_id: str | None
    matching_note: str
    updated_risk_assessment: RiskAssessmentOut | None = None


class AlertOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    drain_id: str
    drain_name: str | None = None
    zone: str | None = None
    alert_type: str
    severity: str
    title: str
    message: str
    monitoring_mode: str
    status: str
    is_simulated_trigger: bool
    created_at: datetime
    resolved_at: datetime | None


class AlertUpdate(BaseModel):
    status: str = Field(pattern="^(active|acknowledged|resolved)$")


class MaintenanceTaskCreate(BaseModel):
    drain_id: str = Field(min_length=1, max_length=32)
    title: str = Field(min_length=3, max_length=160)
    description: str = Field(min_length=3)
    assigned_team: str = Field(default="Crew Alpha", max_length=80)
    before_notes: str | None = None
    before_water_level_cm: float | None = Field(default=None, ge=0.0)


class MaintenanceTaskUpdate(BaseModel):
    status: str | None = Field(default=None, pattern="^(pending|in_progress|completed|verified)$")
    assigned_team: str | None = Field(default=None, max_length=80)
    description: str | None = None
    before_notes: str | None = None
    before_photo_url: str | None = None
    before_water_level_cm: float | None = Field(default=None, ge=0.0)
    after_notes: str | None = None
    after_photo_url: str | None = None
    after_water_level_cm: float | None = Field(default=None, ge=0.0)


class MaintenanceTaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    drain_id: str
    drain_name: str | None = None
    zone: str | None = None
    title: str
    description: str
    priority_score_at_creation: int
    status: str
    assigned_team: str
    before_notes: str | None
    before_photo_url: str | None
    before_water_level_cm: float | None
    after_notes: str | None
    after_photo_url: str | None
    after_water_level_cm: float | None
    evidence_comparison: dict[str, Any] | None = None
    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None


class DrainDetailOut(DrainSummaryOut):
    recent_readings: list[SensorReadingOut] = Field(default_factory=list)
    reports: list[CitizenReportOut] = Field(default_factory=list)
    active_alerts: list[AlertOut] = Field(default_factory=list)
    maintenance_tasks: list[MaintenanceTaskOut] = Field(default_factory=list)


class PriorityItemOut(BaseModel):
    drain_id: str
    drain_name: str
    zone: str
    has_sensor: bool
    sensor_online: bool
    monitoring_mode: str
    risk_status: str
    risk_score: float | None
    evidence_status: str
    cleaning_priority_score: int
    priority_tier: str
    confidence: float
    explanation_summary: str
    recommended_action: str
    score_breakdown: dict[str, Any]


class SimulationScenarioRequest(BaseModel):
    scenario: str = Field(
        pattern="^(normal_baseline|monsoon_surge|localized_plastic_clog|sensor_outage_sensorless_test|post_maintenance_recovery)$"
    )
    advance_tick: bool = True


class SimulationStatusOut(BaseModel):
    active_scenario: str
    rainfall_mm_hr: float
    tick_count: int
    is_running: bool
    last_tick_at: datetime
    notes: str
    is_simulated: bool = True
    available_scenarios: list[dict[str, str]]


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: str = Field(min_length=5, max_length=180)
    password: str = Field(min_length=8, max_length=128)
    confirm_password: str = Field(min_length=8, max_length=128)
    role: str = Field(default="Monitoring Operator")


class LoginRequest(BaseModel):
    email: str = Field(min_length=5, max_length=180)
    password: str = Field(min_length=1, max_length=128)
    remember_me: bool = False


class ForgotPasswordRequest(BaseModel):
    email: str = Field(min_length=5, max_length=180)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: str
    phone_number: str | None = None
    phone_verified: bool = False
    role: str
    is_active: bool
    created_at: datetime


class PhoneOtpSendRequest(BaseModel):
    phone_number: str = Field(min_length=10, max_length=20)
    full_name: str | None = Field(default=None, max_length=120)
    role: str = Field(default="Citizen")


class PhoneOtpVerifyRequest(BaseModel):
    phone_number: str = Field(min_length=10, max_length=20)
    otp_code: str = Field(min_length=4, max_length=8)
    full_name: str | None = Field(default=None, max_length=120)
    role: str = Field(default="Citizen")
    remember_me: bool = False


class PhoneOtpCompleteRegistrationRequest(BaseModel):
    phone_number: str = Field(min_length=10, max_length=20)
    registration_token: str = Field(min_length=12, max_length=256)
    full_name: str = Field(min_length=2, max_length=120)
    role: str = Field(default="Citizen")
    remember_me: bool = False


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_at: datetime
    user: UserOut


class PhoneOtpVerifyResponse(BaseModel):
    access_token: str | None = None
    token_type: str = "bearer"
    expires_at: datetime | None = None
    user: UserOut | None = None
    is_new_user: bool = False
    requires_registration: bool = False
    registration_token: str | None = None
    phone_number: str | None = None
    message: str | None = None


class CustomScenarioRequest(BaseModel):
    rainfall_mm_hr: float = Field(ge=0.0, le=200.0, default=35.0)
    duration_hrs: float = Field(ge=0.5, le=48.0, default=3.0)
    water_level_increase_cm: float = Field(ge=0.0, le=120.0, default=22.0)
    flow_rate_reduction_pct: float = Field(ge=0.0, le=95.0, default=35.0)
    blockage_severity: str = Field(default="moderate", pattern="^(none|low|moderate|high|critical)$")
    target_zone: str = Field(default="ALL")
    language: str = Field(default="en", pattern="^(en|kn|hi|te|ta)$")


class AssistantQueryRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    language: str = Field(default="en", pattern="^(en|kn|hi|te|ta)$")
    drain_id: str | None = None
    report_id: int | None = None
    alert_id: int | None = None
    current_view: str | None = None
    active_scenario: dict[str, Any] | None = None


class VoiceReportUnderstandRequest(BaseModel):
    transcript: str = Field(default="", max_length=2000)
    language: str = Field(default="en", pattern="^(en|kn|hi|te|ta)$")
    location_text: str | None = Field(default=None, max_length=200)
    latitude: float | None = None
    longitude: float | None = None
    drain_id: str | None = None


class UserSettingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    language: str
    map_default_view: str
    map_default_layer: str
    show_drain_nodes: bool
    show_citizen_reports: bool
    show_risk_markers: bool
    notify_critical: bool
    notify_high: bool
    notify_reports: bool
    notify_maintenance: bool
    theme_mode: str
    date_format: str


class UserSettingUpdate(BaseModel):
    language: str | None = Field(default=None, pattern="^(en|kn|hi|te|ta)$")
    map_default_view: str | None = Field(default=None, pattern="^(catchment|city|gps)$")
    map_default_layer: str | None = Field(default=None, pattern="^(all|drains|hotspots|reports|alerts)$")
    show_drain_nodes: bool | None = None
    show_citizen_reports: bool | None = None
    show_risk_markers: bool | None = None
    notify_critical: bool | None = None
    notify_high: bool | None = None
    notify_reports: bool | None = None
    notify_maintenance: bool | None = None
    theme_mode: str | None = Field(default=None, pattern="^(dark|light)$")
    date_format: str | None = Field(default=None, max_length=32)


class ProfileUpdateRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: str = Field(min_length=5, max_length=180)


class PasswordChangeRequest(BaseModel):
    current_password: str = Field(min_length=1)
    new_password: str = Field(min_length=8, max_length=128)
    confirm_password: str = Field(min_length=8, max_length=128)


class AdminUserUpdateRequest(BaseModel):
    role: str | None = Field(default=None, pattern="^(Administrator|Municipal Authority|Monitoring Operator|Citizen)$")
    is_active: bool | None = None
