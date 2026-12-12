import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.config import BASE_DIR
from app.intelligence import (
    classify_suspected_cause,
    compare_before_after_photos,
    compute_cleaning_priority,
    evaluate_sensor_risk,
    evaluate_sensorless_risk,
    inspect_single_photo,
)
from app.models import (
    Alert,
    CitizenReport,
    Drain,
    MaintenanceTask,
    RiskAssessment,
    SensorReading,
    WeatherSnapshot,
)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate great-circle distance between two coordinates in kilometers."""
    r = 6371.0
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def find_nearest_drain(db: Session, latitude: float, longitude: float, max_km: float = 1.5) -> tuple[Drain | None, float | None]:
    """Match coordinates to the closest drain within max_km."""
    drains = db.query(Drain).all()
    best_drain: Drain | None = None
    best_dist: float | None = None
    for drain in drains:
        dist = haversine_km(latitude, longitude, drain.latitude, drain.longitude)
        if dist <= max_km and (best_dist is None or dist < best_dist):
            best_drain = drain
            best_dist = dist
    return best_drain, best_dist


def _get_latest_weather(db: Session, zone: str) -> WeatherSnapshot | None:
    zone_snap = (
        db.query(WeatherSnapshot)
        .filter(WeatherSnapshot.zone == zone)
        .order_by(desc(WeatherSnapshot.recorded_at), desc(WeatherSnapshot.id))
        .first()
    )
    if zone_snap:
        return zone_snap
    return (
        db.query(WeatherSnapshot)
        .filter(WeatherSnapshot.zone == "CITYWIDE")
        .order_by(desc(WeatherSnapshot.recorded_at), desc(WeatherSnapshot.id))
        .first()
    )


def _risk_status_from_score(score: float) -> str:
    if score >= 78.0:
        return "critical"
    if score >= 55.0:
        return "high"
    if score >= 32.0:
        return "moderate"
    return "low"


def _days_since_cleaned(drain: Drain) -> int | None:
    if not drain.last_cleaned_at:
        return None
    last = drain.last_cleaned_at
    if last.tzinfo is None:
        last = last.replace(tzinfo=timezone.utc)
    delta = utcnow() - last
    return max(0, delta.days)


def _resolve_upload_disk_path(photo_url: str | None) -> Path | None:
    if not photo_url:
        return None
    rel = photo_url.lstrip("/")
    return BASE_DIR / rel


def _find_nearby_hazards(db: Session, drain: Drain) -> list[dict[str, Any]]:
    """Find nearby drains within 1.2 km whose latest assessment shows moderate/high/critical risk."""
    neighbors = db.query(Drain).filter(Drain.id != drain.id).all()
    hazards: list[dict[str, Any]] = []
    for nb in neighbors:
        dist = haversine_km(drain.latitude, drain.longitude, nb.latitude, nb.longitude)
        if dist <= 1.2:
            latest_assess = (
                db.query(RiskAssessment)
                .filter(RiskAssessment.drain_id == nb.id)
                .order_by(desc(RiskAssessment.assessed_at), desc(RiskAssessment.id))
                .first()
            )
            if latest_assess and latest_assess.risk_status in {"high", "critical"}:
                hazards.append(
                    {
                        "drain_id": nb.id,
                        "drain_name": nb.name,
                        "risk_status": latest_assess.risk_status,
                        "distance_km": round(dist, 2),
                    }
                )
    return hazards


def _sync_alerts_for_drain(
    db: Session,
    drain: Drain,
    assessment: RiskAssessment,
    is_simulated_trigger: bool,
) -> None:
    """Create or resolve early-warning alerts based on latest drain assessment."""
    active_alerts = (
        db.query(Alert)
        .filter(Alert.drain_id == drain.id, Alert.status.in_(["active", "acknowledged"]))
        .all()
    )

    desired_type: str | None = None
    desired_severity: str = "warning"
    desired_title: str = ""
    desired_message: str = ""

    if drain.has_sensor and not drain.sensor_online:
        desired_type = "sensor_offline"
        desired_severity = "warning" if assessment.risk_status in {"low", "moderate", "unknown"} else "high"
        desired_title = f"Sensor Offline Fallback: {drain.name}"
        desired_message = (
            f"IoT node {drain.sensor_id or drain.id} is offline. "
            f"System switched to {assessment.monitoring_mode.replace('_', ' ')} mode. "
            f"{assessment.explanation_summary}"
        )

    if assessment.risk_status == "critical":
        desired_type = "waterlogging_imminent"
        desired_severity = "critical"
        desired_title = f"Critical Waterlogging Risk: {drain.name}"
        desired_message = assessment.explanation_summary
    elif assessment.risk_status == "high":
        desired_type = (
            "sensorless_hazard"
            if assessment.monitoring_mode == "sensorless"
            else "blockage_detected"
        )
        desired_severity = "high"
        desired_title = f"High Blockage Risk ({assessment.monitoring_mode.replace('_', ' ').title()}): {drain.name}"
        desired_message = assessment.explanation_summary
    elif assessment.risk_status == "unknown":
        weather = _get_latest_weather(db, drain.zone)
        rain_val = weather.rainfall_mm_hr if weather else 0.0
        if rain_val >= 20.0 or drain.historical_incidents >= 2:
            desired_type = "evidence_gap_inspection"
            desired_severity = "warning"
            desired_title = f"Blind Spot Inspection Needed: {drain.name}"
            desired_message = assessment.explanation_summary

    now = utcnow()
    if desired_type is None:
        for alert in active_alerts:
            alert.status = "resolved"
            alert.resolved_at = now
        return

    matching_existing = [a for a in active_alerts if a.alert_type == desired_type]
    for alert in active_alerts:
        if alert.alert_type != desired_type:
            alert.status = "resolved"
            alert.resolved_at = now

    if matching_existing:
        existing = matching_existing[0]
        existing.severity = desired_severity
        existing.title = desired_title
        existing.message = desired_message
        existing.monitoring_mode = assessment.monitoring_mode
    else:
        db.add(
            Alert(
                drain_id=drain.id,
                alert_type=desired_type,
                severity=desired_severity,
                title=desired_title,
                message=desired_message,
                monitoring_mode=assessment.monitoring_mode,
                status="active",
                is_simulated_trigger=is_simulated_trigger,
                created_at=now,
            )
        )


def assess_drain(db: Session, drain: Drain, sync_alerts: bool = True) -> RiskAssessment:
    """
    Execute the complete FLOODLINE intelligence pipeline for a single drain:
      1. Multi-reading sensor trend risk
      2. Sensorless risk (reports, photos, rainfall, history, neighbors, maintenance)
      3. Combined risk without averaging unavailable signals
      4. Suspected blockage cause (never claiming material from sensors alone)
      5. Provisional 6-factor 0-100 cleaning priority score
      6. Structured explainability + alert synchronization
    """
    recent_readings = (
        db.query(SensorReading)
        .filter(SensorReading.drain_id == drain.id)
        .order_by(desc(SensorReading.recorded_at), desc(SensorReading.id))
        .limit(10)
        .all()
    )
    reading_dicts = [
        {
            "water_level_cm": r.water_level_cm,
            "flow_rate_lps": r.flow_rate_lps,
            "turbidity_ntu": r.turbidity_ntu,
            "rainfall_mm_hr": r.rainfall_mm_hr,
            "is_simulated": r.is_simulated,
            "recorded_at": r.recorded_at,
        }
        for r in reversed(recent_readings)
    ]

    open_reports = (
        db.query(CitizenReport)
        .filter(
            CitizenReport.drain_id == drain.id,
            CitizenReport.status.in_(["open", "Submitted", "Under Review", "Acknowledged", "Assigned", "In Progress", "verified"]),
        )
        .order_by(desc(CitizenReport.created_at), desc(CitizenReport.id))
        .all()
    )
    report_dicts = [
        {
            "id": r.id,
            "issue_type": r.issue_type,
            "severity_reported": r.severity_reported,
            "description": r.description,
            "photo_url": r.photo_url,
        }
        for r in open_reports
    ]

    photo_inspections = [
        inspect_single_photo(_resolve_upload_disk_path(r.photo_url))
        for r in open_reports
        if r.photo_url
    ]
    photo_inspections = [p for p in photo_inspections if p.get("readable")]

    tasks = (
        db.query(MaintenanceTask)
        .filter(MaintenanceTask.drain_id == drain.id)
        .order_by(desc(MaintenanceTask.updated_at), desc(MaintenanceTask.id))
        .all()
    )
    open_tasks_count = sum(1 for t in tasks if t.status in {"pending", "in_progress"})
    maint_notes = [
        n
        for t in tasks[:5]
        for n in (t.before_notes, t.after_notes)
        if n
    ]

    weather = _get_latest_weather(db, drain.zone)
    rainfall_mm_hr = weather.rainfall_mm_hr if weather else 0.0
    rainfall_24h_mm = weather.rainfall_24h_mm if weather else 0.0
    days_uncleaned = _days_since_cleaned(drain)
    nearby_hazards = _find_nearby_hazards(db, drain)

    # 1. Sensor-based assessment
    sensor_risk = evaluate_sensor_risk(
        readings=reading_dicts,
        depth_cm=drain.depth_cm,
        warning_level_cm=drain.warning_level_cm,
        critical_level_cm=drain.critical_level_cm,
        has_sensor=drain.has_sensor,
        sensor_online=drain.sensor_online,
    )

    # 2. Sensorless assessment
    sensorless_risk = evaluate_sensorless_risk(
        reports=report_dicts,
        rainfall_mm_hr=rainfall_mm_hr,
        rainfall_24h_mm=rainfall_24h_mm,
        historical_incidents=drain.historical_incidents,
        elevation_m=drain.elevation_m,
        days_since_cleaned=days_uncleaned,
        nearby_hazards=nearby_hazards,
        open_tasks_count=open_tasks_count,
        photo_inspections=photo_inspections,
    )

    # 3. Combine without averaging unavailable values
    missing_evidence: list[str] = []
    if not sensor_risk["available"]:
        missing_evidence.append("Active IoT sensor telemetry unavailable" + (" (sensor offline)" if drain.has_sensor else " (no sensor installed)"))
    elif sensor_risk["reading_count"] < 2:
        missing_evidence.append("Fewer than 2 sensor readings (multi-point trend limited)")

    if not report_dicts:
        missing_evidence.append("No open citizen reports")
    if not photo_inspections:
        missing_evidence.append("No citizen field photographs")
    if days_uncleaned is None:
        missing_evidence.append("No recorded cleaning/inspection history")

    s_avail = sensor_risk["available"]
    sl_avail = sensorless_risk["available"]

    if s_avail and sl_avail:
        monitoring_mode = "hybrid"
        evidence_status = "sufficient"
        combined_score = round(0.62 * float(sensor_risk["score"]) + 0.38 * float(sensorless_risk["score"]), 1)
        combined_status = _risk_status_from_score(combined_score)
        combined_risk = {
            "status": combined_status,
            "score": combined_score,
            "method": "hybrid_sensor_and_sensorless_fusion",
            "note": "Fuses active simulated sensor telemetry (62%) with sensorless field evidence (38%).",
        }
        conf_score = 0.94 if photo_inspections else 0.89
        conf_level = "high"
        conf_rationale = "Corroborated by both IoT telemetry trend and citizen/field evidence."
        blockage_prob = round(min(0.98, max(float(sensor_risk["blockage_likelihood"] or 0.1), combined_score / 105.0)), 2)
        assessment_method = "rule_based_hybrid_fusion"
    elif s_avail:
        monitoring_mode = "sensor_based"
        evidence_status = "sufficient"
        combined_score = float(sensor_risk["score"])
        combined_status = str(sensor_risk["status"])
        combined_risk = {
            "status": combined_status,
            "score": combined_score,
            "method": "sensor_trend_only_no_averaging",
            "note": "Derived strictly from sensor telemetry trend; unavailable sensorless score was not averaged in.",
        }
        conf_score = 0.85 if sensor_risk["reading_count"] >= 2 else 0.72
        conf_level = "high" if sensor_risk["reading_count"] >= 2 else "moderate"
        conf_rationale = "Supported by simulated sensor readings; no citizen reports filed to corroborate material or street pooling."
        blockage_prob = sensor_risk["blockage_likelihood"]
        assessment_method = "rule_based_sensor_trend"
    elif sl_avail:
        monitoring_mode = "sensorless"
        evidence_status = sensorless_risk["evidence_status"]
        combined_score = float(sensorless_risk["score"])
        combined_status = str(sensorless_risk["status"])
        combined_risk = {
            "status": combined_status,
            "score": combined_score,
            "method": "sensorless_only_no_averaging",
            "note": "Derived from sensorless signals only; unavailable sensor score was not averaged in.",
        }
        conf_score = 0.68 if (report_dicts and photo_inspections) else (0.58 if report_dicts else 0.42)
        conf_level = "moderate" if report_dicts else "low"
        conf_rationale = (
            "Sensorless assessment grounded in citizen report/photo evidence."
            if report_dicts
            else "Partial sensorless inference from rainfall, nearby drains, and history (no direct report or sensor)."
        )
        blockage_prob = round(min(0.92, max(0.20, combined_score / 108.0)), 2)
        assessment_method = "rule_based_sensorless_fusion"
    else:
        monitoring_mode = "insufficient_evidence"
        evidence_status = "insufficient_evidence"
        combined_score = None
        combined_status = "unknown"
        combined_risk = {
            "status": "unknown",
            "score": None,
            "method": "insufficient_evidence_guard",
            "note": "Neither active sensor telemetry nor sufficient sensorless evidence is available. Never marked safe.",
        }
        conf_score = 0.15
        conf_level = "insufficient"
        conf_rationale = "No active sensor readings or citizen reports exist; safety cannot be verified."
        blockage_prob = None
        assessment_method = "no_evidence_guard"

    evidence_confidence = {
        "score": conf_score,
        "level": conf_level,
        "rationale": conf_rationale,
    }

    # 4. Suspected blockage cause (sensors alone never prove material)
    sensor_blockage_detected = "possible_blockage_pattern" in sensor_risk.get("detected_patterns", [])
    suspected_cause = classify_suspected_cause(
        reports=report_dicts,
        maintenance_notes=maint_notes,
        photo_inspections=photo_inspections,
        sensor_blockage_detected=sensor_blockage_detected,
    )

    # 5. Cleaning priority score (25/20/20/15/10/10 provisional weights)
    priority_breakdown = compute_cleaning_priority(
        combined_risk=combined_risk,
        sensor_risk=sensor_risk,
        sensorless_risk=sensorless_risk,
        rainfall_mm_hr=rainfall_mm_hr,
        population_impact_score=drain.population_impact_score,
        critical_infra_note=drain.critical_infra_note,
        days_since_cleaned=days_uncleaned,
        confidence_score=conf_score,
        historical_incidents=drain.historical_incidents,
    )

    # 6. Structured explainability
    all_triggers = [*sensor_risk.get("triggers", []), *sensorless_risk.get("triggers", [])]
    supporting = [*sensor_risk.get("supporting_evidence", []), *sensorless_risk.get("supporting_evidence", [])]
    if suspected_cause["category"] != "unknown_or_insufficient_evidence":
        supporting.append(f"Suspected cause '{suspected_cause['label']}': {suspected_cause['explanation']}")

    if combined_status == "unknown":
        what_detected = "Insufficient evidence to verify drainage safety (classified as UNKNOWN)."
    elif sensor_blockage_detected:
        what_detected = f"{combined_status.upper()} flood/blockage risk ({combined_score}/100) with active hydraulic blockage pattern."
    else:
        what_detected = f"{combined_status.upper()} drainage risk ({combined_score}/100) via {monitoring_mode.replace('_', ' ')} monitoring."

    risk_explanation = {
        "what_was_detected": what_detected,
        "supporting_evidence": supporting,
        "triggered_conditions": all_triggers or ["Insufficient evidence guard triggered"],
        "uncertainty_or_confidence": f"{conf_level.upper()} ({int(conf_score * 100)}%): {conf_rationale}",
        "next_step": priority_breakdown["recommendation"],
    }

    summary_text = (
        f"[{monitoring_mode.replace('_', ' ').upper()}] {what_detected} "
        f"Suspected cause: {suspected_cause['label']}. "
        f"Priority: {priority_breakdown['total_score']}/100 ({priority_breakdown['urgency'].replace('_', ' ')})."
    )

    factors_list = []
    for pf in priority_breakdown["factors"]:
        factors_list.append(
            {
                "factor": f"{pf['factor']} ({pf['weight_pct']}% weight)",
                "observation": pf["observation"],
                "impact": f"{pf['points_awarded']} / {pf['max_points']} pts" + ("" if pf["data_available"] else " [missing/proxy]"),
                "source": "provisional_priority_model",
            }
        )
    factors_list.append(
        {
            "factor": "Suspected Blockage Cause",
            "observation": suspected_cause["label"],
            "impact": suspected_cause["explanation"],
            "source": "cause_classifier",
        }
    )

    payload = {
        "sensor_risk": sensor_risk,
        "sensorless_risk": sensorless_risk,
        "combined_risk": combined_risk,
        "evidence_confidence": evidence_confidence,
        "missing_evidence": missing_evidence,
        "suspected_cause": suspected_cause,
        "priority_breakdown": priority_breakdown,
        "risk_explanation": risk_explanation,
        "recommended_action": priority_breakdown["recommendation"],
    }

    assessment = RiskAssessment(
        drain_id=drain.id,
        monitoring_mode=monitoring_mode,
        risk_status=combined_status,
        risk_score=combined_score,
        blockage_probability=blockage_prob,
        confidence=conf_score,
        evidence_status=evidence_status,
        cleaning_priority_score=priority_breakdown["total_score"],
        priority_tier=priority_breakdown["urgency"],
        explanation_summary=summary_text,
        explanation_factors_json=json.dumps(factors_list),
        assessment_payload_json=json.dumps(payload),
        assessment_method=assessment_method,
        assessed_at=utcnow(),
    )
    db.add(assessment)
    db.flush()

    if sync_alerts:
        _sync_alerts_for_drain(
            db,
            drain,
            assessment,
            is_simulated_trigger=bool(sensor_risk.get("available") and sensor_risk.get("is_simulated")),
        )

    return assessment


def assess_all_drains(db: Session) -> list[RiskAssessment]:
    """Assess sensor-equipped drains first so sensorless spatial correlation sees fresh neighbor states."""
    drains = db.query(Drain).order_by(Drain.has_sensor.desc(), Drain.id.asc()).all()
    results: list[RiskAssessment] = []
    for drain in drains:
        results.append(assess_drain(db, drain, sync_alerts=True))
    return results


def evaluate_task_before_after_evidence(task: MaintenanceTask) -> dict[str, Any]:
    """Run OpenCV before-and-after comparison for a maintenance task's saved photos."""
    before_disk = _resolve_upload_disk_path(task.before_photo_url)
    after_disk = _resolve_upload_disk_path(task.after_photo_url)
    return compare_before_after_photos(before_disk, after_disk)


def build_score_breakdown(drain: Drain, assessment: RiskAssessment, reports_count: int) -> dict[str, Any]:
    """Return the persisted 6-factor provisional priority breakdown."""
    try:
        payload = json.loads(assessment.assessment_payload_json or "{}")
    except json.JSONDecodeError:
        payload = {}
    if "priority_breakdown" in payload:
        return payload["priority_breakdown"]
    return {
        "total_score": assessment.cleaning_priority_score,
        "urgency": assessment.priority_tier,
        "factors": [],
        "missing_information": [],
    }


def recommended_action_for(assessment: RiskAssessment) -> str:
    try:
        payload = json.loads(assessment.assessment_payload_json or "{}")
        if payload.get("recommended_action"):
            return str(payload["recommended_action"])
    except json.JSONDecodeError:
        pass
    if assessment.risk_status == "unknown":
        return "Dispatch field scout / citizen check to verify channel condition."
    return "Inspect and maintain according to priority score."
