import json
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.models import (
    Alert,
    CitizenReport,
    Drain,
    MaintenanceTask,
    RiskAssessment,
    SensorReading,
)
from app.schemas import (
    AlertOut,
    CitizenReportOut,
    DrainDetailOut,
    DrainSummaryOut,
    ExplanationFactor,
    MaintenanceTaskOut,
    RiskAssessmentOut,
    SensorReadingOut,
)


def serialize_reading(reading: SensorReading) -> SensorReadingOut:
    badge = "SIMULATED IOT DATA" if reading.is_simulated else "MANUAL TEST READING"
    return SensorReadingOut(
        id=reading.id,
        drain_id=reading.drain_id,
        water_level_cm=reading.water_level_cm,
        flow_rate_lps=reading.flow_rate_lps,
        turbidity_ntu=reading.turbidity_ntu,
        rainfall_mm_hr=reading.rainfall_mm_hr,
        battery_pct=reading.battery_pct,
        is_simulated=reading.is_simulated,
        data_source=reading.data_source,
        scenario_tag=reading.scenario_tag,
        recorded_at=reading.recorded_at,
        simulated_badge=badge,
    )


def serialize_assessment(assessment: RiskAssessment) -> RiskAssessmentOut:
    try:
        raw_factors = json.loads(assessment.explanation_factors_json or "[]")
    except json.JSONDecodeError:
        raw_factors = []
    factors = [ExplanationFactor(**item) for item in raw_factors]

    try:
        payload = json.loads(assessment.assessment_payload_json or "{}")
    except json.JSONDecodeError:
        payload = {}

    return RiskAssessmentOut(
        id=assessment.id,
        drain_id=assessment.drain_id,
        monitoring_mode=assessment.monitoring_mode,
        risk_status=assessment.risk_status,
        risk_score=assessment.risk_score,
        blockage_probability=assessment.blockage_probability,
        confidence=assessment.confidence,
        evidence_status=assessment.evidence_status,
        cleaning_priority_score=assessment.cleaning_priority_score,
        priority_tier=assessment.priority_tier,
        explanation_summary=assessment.explanation_summary,
        explanation_factors=factors,
        sensor_risk=payload.get("sensor_risk", {}),
        sensorless_risk=payload.get("sensorless_risk", {}),
        combined_risk=payload.get("combined_risk", {}),
        evidence_confidence=payload.get("evidence_confidence", {}),
        missing_evidence=payload.get("missing_evidence", []),
        suspected_cause=payload.get("suspected_cause", {}),
        priority_breakdown=payload.get("priority_breakdown", {}),
        risk_explanation=payload.get("risk_explanation", {}),
        recommended_action=payload.get("recommended_action", ""),
        assessment_method=assessment.assessment_method,
        assessed_at=assessment.assessed_at,
    )


def serialize_alert(alert: Alert, drain: Drain | None = None) -> AlertOut:
    d = drain or alert.drain
    return AlertOut(
        id=alert.id,
        drain_id=alert.drain_id,
        drain_name=d.name if d else None,
        zone=d.zone if d else None,
        alert_type=alert.alert_type,
        severity=alert.severity,
        title=alert.title,
        message=alert.message,
        monitoring_mode=alert.monitoring_mode,
        status=alert.status,
        is_simulated_trigger=alert.is_simulated_trigger,
        created_at=alert.created_at,
        resolved_at=alert.resolved_at,
    )


def serialize_task(task: MaintenanceTask, drain: Drain | None = None) -> MaintenanceTaskOut:
    d = drain or task.drain
    evidence_comp = None
    if task.evidence_comparison_json:
        try:
            evidence_comp = json.loads(task.evidence_comparison_json)
        except json.JSONDecodeError:
            evidence_comp = None

    return MaintenanceTaskOut(
        id=task.id,
        drain_id=task.drain_id,
        drain_name=d.name if d else None,
        zone=d.zone if d else None,
        title=task.title,
        description=task.description,
        priority_score_at_creation=task.priority_score_at_creation,
        status=task.status,
        assigned_team=task.assigned_team,
        before_notes=task.before_notes,
        before_photo_url=task.before_photo_url,
        before_water_level_cm=task.before_water_level_cm,
        after_notes=task.after_notes,
        after_photo_url=task.after_photo_url,
        after_water_level_cm=task.after_water_level_cm,
        evidence_comparison=evidence_comp,
        created_at=task.created_at,
        updated_at=task.updated_at,
        completed_at=task.completed_at,
    )


def serialize_drain_summary(db: Session, drain: Drain) -> DrainSummaryOut:
    latest_reading = (
        db.query(SensorReading)
        .filter(SensorReading.drain_id == drain.id)
        .order_by(desc(SensorReading.recorded_at), desc(SensorReading.id))
        .first()
    )
    latest_assessment = (
        db.query(RiskAssessment)
        .filter(RiskAssessment.drain_id == drain.id)
        .order_by(desc(RiskAssessment.assessed_at), desc(RiskAssessment.id))
        .first()
    )
    open_reports_count = (
        db.query(CitizenReport)
        .filter(
            CitizenReport.drain_id == drain.id,
            CitizenReport.status.in_(["open", "Submitted", "Under Review", "Acknowledged", "Assigned", "In Progress", "verified"]),
        )
        .count()
    )
    active_alerts_count = (
        db.query(Alert)
        .filter(Alert.drain_id == drain.id, Alert.status.in_(["active", "acknowledged"]))
        .count()
    )

    return DrainSummaryOut(
        id=drain.id,
        name=drain.name,
        zone=drain.zone,
        latitude=drain.latitude,
        longitude=drain.longitude,
        drain_type=drain.drain_type,
        depth_cm=drain.depth_cm,
        warning_level_cm=drain.warning_level_cm,
        critical_level_cm=drain.critical_level_cm,
        has_sensor=drain.has_sensor,
        sensor_id=drain.sensor_id,
        sensor_online=drain.sensor_online,
        is_demo_location=drain.is_demo_location,
        historical_incidents=drain.historical_incidents,
        elevation_m=drain.elevation_m,
        population_impact_score=drain.population_impact_score,
        critical_infra_note=drain.critical_infra_note,
        last_cleaned_at=drain.last_cleaned_at,
        created_at=drain.created_at,
        updated_at=drain.updated_at,
        latest_reading=serialize_reading(latest_reading) if latest_reading else None,
        risk_assessment=serialize_assessment(latest_assessment) if latest_assessment else None,
        open_reports_count=open_reports_count,
        active_alerts_count=active_alerts_count,
    )


def serialize_drain_detail(db: Session, drain: Drain) -> DrainDetailOut:
    summary = serialize_drain_summary(db, drain)
    recent_readings = (
        db.query(SensorReading)
        .filter(SensorReading.drain_id == drain.id)
        .order_by(desc(SensorReading.recorded_at), desc(SensorReading.id))
        .limit(15)
        .all()
    )
    reports = (
        db.query(CitizenReport)
        .filter(CitizenReport.drain_id == drain.id)
        .order_by(desc(CitizenReport.created_at), desc(CitizenReport.id))
        .all()
    )
    alerts = (
        db.query(Alert)
        .filter(Alert.drain_id == drain.id, Alert.status.in_(["active", "acknowledged"]))
        .order_by(desc(Alert.created_at), desc(Alert.id))
        .all()
    )
    tasks = (
        db.query(MaintenanceTask)
        .filter(MaintenanceTask.drain_id == drain.id)
        .order_by(desc(MaintenanceTask.created_at), desc(MaintenanceTask.id))
        .all()
    )
    return DrainDetailOut(
        **summary.model_dump(),
        recent_readings=[serialize_reading(r) for r in recent_readings],
        reports=[CitizenReportOut.model_validate(rep) for rep in reports],
        active_alerts=[serialize_alert(a, drain) for a in alerts],
        maintenance_tasks=[serialize_task(t, drain) for t in tasks],
    )
