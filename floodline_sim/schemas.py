"""Pydantic data contracts for FLOODLINE IoT simulation, AI integration, and backend APIs."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Literal, Optional
from pydantic import BaseModel, Field, model_validator


class DrainagePattern(str, Enum):
    """Supported physical drainage regimes over time."""

    NORMAL = "normal"
    GRADUAL_RISE = "gradual_rise"
    REDUCED_FLOW = "reduced_flow"
    PARTIAL_BLOCKAGE = "partial_blockage"
    SEVERE_BLOCKAGE = "severe_blockage"
    HEAVY_RAINFALL = "heavy_rainfall"
    RAPID_WATER_RISE = "rapid_water_rise"


class SensorHealthState(str, Enum):
    """Simulated physical/telemetry state of an IoT sensor."""

    NORMAL = "normal"
    DISCONNECTED = "disconnected"
    MISSING_READINGS = "missing_readings"
    STUCK = "stuck"
    ABNORMAL = "abnormal"


class ScenarioType(str, Enum):
    """Simulation Lab triggerable scenarios."""

    NORMAL = "normal"
    PARTIAL_BLOCKAGE = "partial_blockage"
    SEVERE_BLOCKAGE = "severe_blockage"
    HEAVY_RAINFALL = "heavy_rainfall"
    RAPID_WATER_RISE = "rapid_water_rise"
    REDUCED_FLOW = "reduced_flow"
    SENSOR_FAILURE = "sensor_failure"
    SENSORLESS_CITIZEN_REPORT = "sensorless_citizen_report"
    MULTIPLE_SIMULTANEOUS_INCIDENTS = "multiple_simultaneous_incidents"


class EventClassification(str, Enum):
    """High-level event classification distinguishing hydraulic issues from sensor faults."""

    NORMAL = "normal"
    EARLY_WARNING = "early_warning"
    PARTIAL_BLOCKAGE = "partial_blockage"
    SEVERE_BLOCKAGE = "severe_blockage"
    HEAVY_RAINFALL_LOAD = "heavy_rainfall_load"
    SENSOR_FAULT = "sensor_fault"
    CITIZEN_REPORT_RISK = "citizen_report_risk"


class MaintenanceState(str, Enum):
    """Exact maintenance workflow states required by FLOODLINE."""

    PENDING = "Pending"
    ASSIGNED = "Assigned"
    IN_PROGRESS = "In Progress"
    AWAITING_VERIFICATION = "Awaiting Verification"
    VERIFIED = "Verified"
    REJECTED = "Rejected"


class DrainLocation(BaseModel):
    """Metadata describing a monitored or sensorless drain segment."""

    drain_id: str
    name: str
    zone: str
    latitude: float
    longitude: float
    has_sensor: bool = True
    sensor_id: Optional[str] = None
    max_capacity_cm: float = 150.0
    baseline_water_level_cm: float = 22.0
    baseline_flow_lps: float = 38.0
    historical_incidents: int = 0


class SensorReading(BaseModel):
    """Single time-stamped IoT reading explicitly flagged as simulated."""

    reading_id: str
    drain_id: str
    sensor_id: str
    timestamp: datetime
    step_index: int
    water_level_cm: Optional[float] = Field(
        default=None, description="Water depth inside drain in centimeters; None when missing/disconnected."
    )
    flow_rate_lps: Optional[float] = Field(
        default=None, description="Volumetric flow rate in liters per second; None when missing/disconnected."
    )
    rainfall_mm_hr: Optional[float] = Field(
        default=None, description="Local rainfall intensity in mm/hr; None when missing/disconnected."
    )
    fill_ratio: Optional[float] = Field(
        default=None, description="water_level_cm / max_capacity_cm when valid."
    )
    pattern: DrainagePattern
    health_state: SensorHealthState = SensorHealthState.NORMAL
    packet_received: bool = True
    is_simulated: Literal[True] = True
    data_source: Literal["iot_simulation"] = "iot_simulation"
    simulation_tag: Literal["SIMULATED"] = "SIMULATED"
    notes: Optional[str] = None


class SensorHealthAssessment(BaseModel):
    """Diagnostic output ensuring failed sensors are labeled sensor_fault, never blockage."""

    drain_id: str
    sensor_id: str
    health_state: SensorHealthState
    classification: EventClassification
    is_sensor_fault: bool
    is_drainage_blockage: bool
    confidence: float = Field(ge=0.0, le=1.0)
    fault_reasons: list[str] = Field(default_factory=list)
    recommended_action: str
    is_simulated: Literal[True] = True


class SimulationEvent(BaseModel):
    """Structured event emitted for backend persistence and AI consumption."""

    event_id: str
    scenario_run_id: str
    scenario_type: ScenarioType
    drain_id: str
    sensor_id: Optional[str] = None
    timestamp: datetime
    classification: EventClassification
    severity: Literal["info", "low", "medium", "high", "critical"]
    title: str
    summary: str
    early_warning_detected: bool = False
    is_sensor_fault: bool = False
    is_simulated: Literal[True] = True
    metadata: dict[str, Any] = Field(default_factory=dict)


class CitizenReportInput(BaseModel):
    """Input payload for a sensorless citizen blockage report."""

    drain_id: str
    location_name: str
    latitude: float
    longitude: float
    photo_uri: str = Field(..., description="Photo URL, local path, or upload reference.")
    description: str
    reporter_id: str = "citizen-anonymous"
    rainfall_mm_hr: float = Field(default=0.0, ge=0.0)
    historical_blockage_count: int = Field(default=0, ge=0)
    days_since_last_cleaning: int = Field(default=30, ge=0)
    timestamp: Optional[datetime] = None


class SensorlessIncidentResult(BaseModel):
    """Risk assessment for a drain with NO physical sensor and NO fabricated readings."""

    incident_id: str
    drain_id: str
    location_name: str
    latitude: float
    longitude: float
    has_sensor: Literal[False] = False
    sensor_id: Literal[None] = None
    sensor_readings: list[SensorReading] = Field(
        default_factory=list,
        description="Always empty for sensorless locations; never fabricated.",
    )
    photo_uri: str
    description: str
    reporter_id: str
    rainfall_mm_hr: float
    historical_blockage_count: int
    days_since_last_cleaning: int
    risk_score: float = Field(ge=0.0, le=1.0)
    risk_level: Literal["low", "medium", "high", "critical"]
    risk_factors: list[str]
    recommended_action: str
    timestamp: datetime
    is_simulated: Literal[True] = True

    @model_validator(mode="after")
    def _ensure_no_fake_readings(self) -> "SensorlessIncidentResult":
        if self.sensor_readings:
            raise ValueError("Sensorless locations must never contain fabricated sensor readings.")
        return self


class MaintenancePhotoEvidence(BaseModel):
    """Photo evidence metadata captured before or after cleaning."""

    photo_uri: str
    captured_at: datetime
    caption: Optional[str] = None
    uploaded_by: str


class SensorSnapshotSummary(BaseModel):
    """Before/after sensor summary attached ONLY when the drain has a physical sensor."""

    sensor_id: str
    reading_count: int
    avg_water_level_cm: Optional[float]
    avg_flow_rate_lps: Optional[float]
    max_water_level_cm: Optional[float]
    min_flow_rate_lps: Optional[float]
    readings: list[SensorReading] = Field(default_factory=list)


class IntelligenceAssessment(BaseModel):
    """AI/intelligence module verification output (advisory, paired with human review)."""

    assessed_at: datetime
    visual_clearance_score: float = Field(ge=0.0, le=1.0)
    hydraulic_recovery_score: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    recommendation: Literal["approve", "reject", "needs_reinspection"]
    notes: str


class HumanReviewDecision(BaseModel):
    """Authorized human reviewer decision required before Verified/Rejected."""

    reviewer_id: str
    reviewer_role: str
    approved: bool
    reviewed_at: datetime
    comments: str


class MaintenanceTask(BaseModel):
    """Full state-tracked before-and-after maintenance record."""

    task_id: str
    drain_id: str
    has_sensor: bool
    sensor_id: Optional[str] = None
    state: MaintenanceState = MaintenanceState.PENDING
    assigned_to: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    before_photo: Optional[MaintenancePhotoEvidence] = None
    after_photo: Optional[MaintenancePhotoEvidence] = None
    before_sensor_snapshot: Optional[SensorSnapshotSummary] = None
    after_sensor_snapshot: Optional[SensorSnapshotSummary] = None
    intelligence_assessment: Optional[IntelligenceAssessment] = None
    human_review: Optional[HumanReviewDecision] = None
    state_history: list[dict[str, Any]] = Field(default_factory=list)
    notes: Optional[str] = None


class CreateMaintenanceTaskRequest(BaseModel):
    drain_id: str
    has_sensor: bool = True
    sensor_id: Optional[str] = None
    before_photo_uri: Optional[str] = None
    uploaded_by: str = "field-crew-01"
    caption: Optional[str] = "Before cleaning condition"
    notes: Optional[str] = None


class AssignMaintenanceTaskRequest(BaseModel):
    assigned_to: str


class UploadAfterPhotoRequest(BaseModel):
    after_photo_uri: str
    uploaded_by: str = "field-crew-01"
    caption: Optional[str] = "After cleaning condition"


class VerifyMaintenanceTaskRequest(BaseModel):
    reviewer_id: str
    reviewer_role: str = "municipal_inspector"
    approved: bool
    comments: str
    visual_clearance_score: float = Field(default=0.92, ge=0.0, le=1.0)
    intelligence_notes: str = "Debris removed and channel visually clear."


class TriggerScenarioRequest(BaseModel):
    """Frontend Simulation Lab trigger payload."""

    scenario: ScenarioType
    drain_id: str = "DRAIN-A1"
    steps: int = Field(default=24, ge=4, le=240)
    interval_minutes: int = Field(default=5, ge=1, le=60)
    seed: int = Field(default=42)
    fault_mode: Optional[SensorHealthState] = Field(
        default=None,
        description="Optional fault override when scenario is sensor_failure.",
    )
    start_time: Optional[datetime] = None


class NetworkSegmentState(BaseModel):
    """Simplified NetworkX segment state (NOT a real municipal hydraulic model)."""

    segment_id: str
    name: str
    role: Literal["inlet", "collector", "trunk", "outfall"]
    blockage_factor: float = Field(ge=0.0, le=1.0, description="0=clear, 1=fully blocked")
    local_inflow_lps: float
    effective_outflow_lps: float
    upstream_backwater_risk: float = Field(ge=0.0, le=1.0)
    downstream_flow_deficit_lps: float
    status: Literal["normal", "surcharged", "starved_downstream", "blocked"]


class NetworkSimulationResult(BaseModel):
    """Output of the optional simplified NetworkX drainage network demonstration."""

    simulation_label: Literal["SIMPLIFIED_SIMULATION_NOT_REAL_HYDRAULIC_MODEL"] = (
        "SIMPLIFIED_SIMULATION_NOT_REAL_HYDRAULIC_MODEL"
    )
    disclaimer: str = (
        "Simplified NetworkX demonstration showing relative blockage propagation; "
        "not a real municipal hydraulic or SWMM model."
    )
    blocked_segment_id: str
    blockage_factor: float
    rainfall_mm_hr: float
    segments: list[NetworkSegmentState]
    affected_downstream_segments: list[str]
    affected_upstream_segments: list[str]
    is_simulated: Literal[True] = True


class ScenarioRunResult(BaseModel):
    """Complete repeatable output returned by the Simulation Lab & stored in backend."""

    scenario_run_id: str
    scenario_type: ScenarioType
    seed: int
    started_at: datetime
    drain_locations: list[DrainLocation]
    readings: list[SensorReading]
    health_assessments: list[SensorHealthAssessment]
    events: list[SimulationEvent]
    sensorless_incidents: list[SensorlessIncidentResult] = Field(default_factory=list)
    network_simulation: Optional[NetworkSimulationResult] = None
    summary_stats: dict[str, Any] = Field(default_factory=dict)
    is_simulated: Literal[True] = True
