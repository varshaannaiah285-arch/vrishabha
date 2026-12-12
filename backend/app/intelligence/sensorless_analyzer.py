from __future__ import annotations

from typing import Any


_SEVERITY_SCORE = {
    "low": 24.0,
    "moderate": 52.0,
    "high": 76.0,
    "critical": 94.0,
}


def evaluate_sensorless_risk(
    reports: list[dict[str, Any]],
    rainfall_mm_hr: float,
    rainfall_24h_mm: float,
    historical_incidents: int,
    elevation_m: float,
    days_since_cleaned: int | None,
    nearby_hazards: list[dict[str, Any]],
    open_tasks_count: int,
    photo_inspections: list[dict[str, Any]],
) -> dict[str, Any]:
    """
    Evaluate drainage risk without relying on IoT sensor telemetry.
    Uses citizen reports, descriptions, basic photo inspection cues, rainfall,
    historical incidents, nearby drain states, and maintenance/inspection history.

    IMPORTANT: Absence of citizen reports does NOT automatically mean zero risk.
    """
    has_reports = len(reports) > 0
    has_nearby_hazard = len(nearby_hazards) > 0
    heavy_rain = rainfall_mm_hr >= 20.0 or rainfall_24h_mm >= 60.0
    chronic_history = historical_incidents >= 2
    overdue_inspection = days_since_cleaned is None or days_since_cleaned >= 35

    # Determine whether enough non-sensor evidence exists to score risk
    has_indirect_convergence = (
        (has_nearby_hazard and rainfall_mm_hr >= 12.0)
        or (heavy_rain and chronic_history)
        or (has_nearby_hazard and chronic_history)
    )

    if not has_reports and not has_indirect_convergence:
        missing = ["No open citizen blockage or waterlogging reports"]
        if not has_nearby_hazard:
            missing.append("No nearby high/critical drainage alerts within catchment radius")
        if rainfall_mm_hr < 12.0:
            missing.append("No heavy rainfall stress event currently active")
        return {
            "available": False,
            "status": "unknown",
            "score": None,
            "evidence_status": "insufficient_evidence",
            "signals_used": [],
            "triggers": [],
            "supporting_evidence": [
                "0 open citizen reports; no active nearby drainage surcharge or heavy-rain hotspot convergence.",
                "Per FLOODLINE safety policy, absence of reports does not prove safety.",
            ],
            "missing_signals": missing,
            "photo_analysis_count": 0,
        }

    signals_used: list[str] = []
    triggers: list[str] = []
    evidence: list[str] = []

    report_pts = 0.0
    if has_reports:
        signals_used.append("citizen_reports")
        top_sev = max(_SEVERITY_SCORE.get(r.get("severity_reported", "moderate"), 45.0) for r in reports)
        issue_types = {r.get("issue_type", "") for r in reports}
        high_impact_issue = bool(issue_types & {"overflowing_grate", "visible_trash_clog", "surface_waterlogging"})
        report_pts = min(
            50.0,
            top_sev * 0.44 + min(10.0, len(reports) * 4.5) + (6.0 if high_impact_issue else 2.0),
        )
        triggers.append(f"{len(reports)} active citizen report(s) filed (peak reported severity: {max((r.get('severity_reported') for r in reports), key=lambda s: _SEVERITY_SCORE.get(s, 0))})")
        evidence.append(f"Citizen reports ({len(reports)}): " + "; ".join(r.get("issue_type", "unknown") for r in reports[:3]))
    else:
        evidence.append("0 direct citizen reports; risk inferred from indirect spatial, rainfall, and historical signals (no report != safe).")

    photo_pts = 0.0
    if photo_inspections:
        signals_used.append("citizen_photographs")
        photo_pts = min(8.0, len(photo_inspections) * 4.0)
        evidence.append(f"{len(photo_inspections)} citizen photograph(s) inspected with basic OpenCV visual checks.")

    rain_pts = min(20.0, (rainfall_mm_hr / 50.0) * 16.0 + (4.0 if rainfall_24h_mm >= 60.0 else 0.0))
    if rainfall_mm_hr >= 15.0 or rainfall_24h_mm >= 50.0:
        signals_used.append("rainfall_context")
        triggers.append(f"Rainfall stress ({rainfall_mm_hr:.1f} mm/hr current, {rainfall_24h_mm:.1f} mm/24h)")
    evidence.append(f"Rainfall context: {rainfall_mm_hr:.1f} mm/hr (24h: {rainfall_24h_mm:.1f} mm).")

    spatial_pts = 0.0
    if has_nearby_hazard:
        signals_used.append("nearby_drainage_conditions")
        crit_nb = any(n.get("risk_status") == "critical" for n in nearby_hazards)
        spatial_pts = 16.0 if crit_nb else 11.0
        nb_desc = ", ".join(f"{n['drain_id']} ({n['risk_status']}, {n['distance_km']} km)" for n in nearby_hazards[:2])
        triggers.append(f"Nearby drainage surcharge detected at {nb_desc}")
        evidence.append(f"Spatial network context: adjacent/nearby drains showing risk ({nb_desc}).")

    history_pts = min(12.0, historical_incidents * 2.5 + (3.0 if elevation_m <= 12.0 else 0.0))
    if historical_incidents > 0 or elevation_m <= 12.0:
        signals_used.append("historical_incidents")
        evidence.append(f"Historical record: {historical_incidents} past incident(s), ground elevation {elevation_m:.1f} m.")

    maint_pts = 0.0
    if overdue_inspection or open_tasks_count > 0:
        signals_used.append("inspection_and_maintenance_records")
        maint_pts = min(8.0, (4.0 if overdue_inspection else 0.0) + (4.0 if open_tasks_count > 0 else 0.0))
        lag_text = f"{days_since_cleaned} days since last cleaning" if days_since_cleaned is not None else "no recorded cleaning date"
        evidence.append(f"Maintenance history: {lag_text}; {open_tasks_count} open task(s).")

    score = round(min(96.0, max(15.0, report_pts + photo_pts + rain_pts + spatial_pts + history_pts + maint_pts)), 1)
    if score >= 78.0:
        status = "critical"
    elif score >= 55.0:
        status = "high"
    elif score >= 32.0:
        status = "moderate"
    else:
        status = "low"

    return {
        "available": True,
        "status": status,
        "score": score,
        "evidence_status": "sufficient" if has_reports else "partial",
        "signals_used": signals_used,
        "triggers": triggers or ["Combined rainfall, historical hotspot, and maintenance-lag exposure"],
        "supporting_evidence": evidence,
        "missing_signals": ([] if has_reports else ["No direct citizen report yet; inferred from spatial + rainfall + history"]),
        "photo_analysis_count": len(photo_inspections),
    }
