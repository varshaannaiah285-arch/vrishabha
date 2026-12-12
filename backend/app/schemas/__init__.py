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


class CitizenReportOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    drain_id: str | None
    reporter_name: str
    location_text: str
    latitude: float | None
    longitude: float | None
    issue_type: str
    severity_reported: str
    description: str
    photo_url: str | None
    status: str
    is_demo_data: bool
    created_at: datetime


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
