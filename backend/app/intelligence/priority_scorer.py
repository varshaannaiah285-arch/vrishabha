from __future__ import annotations

from typing import Any


PROVISIONAL_WEIGHTS = {
    "blockage_severity": 0.25,
    "water_level_trend": 0.20,
    "rainfall_exposure": 0.20,
    "population_or_critical_infra": 0.15,
    "time_since_last_inspection": 0.10,
    "evidence_confidence": 0.10,
}


def compute_cleaning_priority(
    combined_risk: dict[str, Any],
    sensor_risk: dict[str, Any],
    sensorless_risk: dict[str, Any],
    rainfall_mm_hr: float,
    population_impact_score: float,
    critical_infra_note: str | None,
    days_since_cleaned: int | None,
    confidence_score: float,
    historical_incidents: int,
) -> dict[str, Any]:
    """
    Compute an explainable 0-100 cleaning priority score using the provisional
    demonstration weights:
      - Blockage severity: 25%
      - Water-level trend: 20%
      - Rainfall exposure: 20%
      - Nearby population or critical infrastructure: 15%
      - Time since last inspection: 10%
      - Evidence confidence: 10%

    Missing data is explicitly tracked and never silently treated as zero risk.
    """
    missing_info: list[str] = []

    # 1. Blockage severity (25%)
    if combined_risk.get("score") is not None:
        sev_norm = min(1.0, float(combined_risk["score"]) / 100.0)
        if sensor_risk.get("available") and sensor_risk.get("blockage_likelihood") is not None:
            sev_norm = min(1.0, 0.55 * sev_norm + 0.45 * float(sensor_risk["blockage_likelihood"]))
        sev_pts = round(sev_norm * 25.0, 1)
        sev_avail = True
        sev_obs = f"Combined risk {combined_risk['score']}/100 ({combined_risk['status']})"
    else:
        # Unknown risk blind spot receives elevated precautionary inspection weight (12.5/25)
        sev_pts = 12.5
        sev_avail = False
        sev_obs = "Unknown (no active sensor or citizen report); precautionary inspection baseline applied"
        missing_info.append("Direct blockage severity (no sensor telemetry or citizen report)")

    # 2. Water-level trend (20%)
    trend = sensor_risk.get("water_level_trend", {})
    if sensor_risk.get("available") and trend.get("direction") != "unavailable":
        direction = trend.get("direction")
        latest_cm = trend.get("latest_cm") or 0.0
        rate = trend.get("rate_cm_per_hr") or 0.0
        if direction == "rising_rapidly":
            trend_norm = 0.95
        elif direction == "rising" or trend.get("abnormal_increase"):
            trend_norm = 0.78
        elif direction == "stable" and latest_cm >= 85.0:
            trend_norm = 0.60
        elif direction == "falling":
            trend_norm = 0.20
        else:
            trend_norm = 0.25
        trend_pts = round(trend_norm * 20.0, 1)
        trend_avail = True
        trend_obs = f"{direction} ({rate:+.1f} cm/hr, latest {latest_cm:.1f} cm)"
    elif sensorless_risk.get("available"):
        # Infer indirect surface trend proxy from sensorless report severity
        proxy = min(1.0, float(sensorless_risk["score"] or 45.0) / 100.0) * 0.75
        trend_pts = round(proxy * 20.0, 1)
        trend_avail = False
        trend_obs = f"No sensor trend; using sensorless surface waterlogging proxy ({trend_pts}/20)"
        missing_info.append("Direct channel water-level trend (no online sensor)")
    else:
        trend_pts = 8.0
        trend_avail = False
        trend_obs = "No water-level trend available; precautionary blind-spot weight applied"
        missing_info.append("Channel water-level trend")

    # 3. Rainfall exposure (20%)
    rain_norm = min(1.0, max(0.05, rainfall_mm_hr / 50.0))
    rain_pts = round(rain_norm * 20.0, 1)
    rain_obs = f"{rainfall_mm_hr:.1f} mm/hr simulated catchment rainfall"

    # 4. Nearby population or critical infrastructure (15%)
    pop_norm = min(1.0, max(0.0, population_impact_score / 100.0))
    pop_pts = round(pop_norm * 15.0, 1)
    pop_obs = f"Impact index {population_impact_score:.0f}/100" + (f" ({critical_infra_note})" if critical_infra_note else "")

    # 5. Time since last inspection / cleaning (10%)
    if days_since_cleaned is not None:
        time_norm = min(1.0, days_since_cleaned / 45.0)
        time_pts = round(time_norm * 10.0, 1)
        time_avail = True
        time_obs = f"{days_since_cleaned} days since last recorded cleaning/inspection"
    else:
        time_pts = 8.0
        time_avail = False
        time_obs = "No recorded inspection/cleaning date; elevated overdue weight applied"
        missing_info.append("Time since last inspection")

    # 6. Evidence confidence (10%)
    # Note: for confirmed hazards, higher confidence reinforces priority; for blind spots,
    # historical incidents boost verification priority while low confidence is surfaced explicitly.
    if combined_risk.get("status") == "unknown":
        conf_pts = round(min(10.0, 3.0 + historical_incidents * 1.5), 1)
        conf_obs = f"Low confidence ({int(confidence_score * 100)}%) — verification needed to close blind spot"
    else:
        conf_pts = round(min(1.0, max(0.1, confidence_score)) * 10.0, 1)
        conf_obs = f"Evidence confidence {int(confidence_score * 100)}%"

    total_score = int(max(5, min(100, round(sev_pts + trend_pts + rain_pts + pop_pts + time_pts + conf_pts))))

    if combined_risk.get("status") == "unknown":
        urgency = "inspect_to_verify"
        recommendation = "Dispatch field scout or request citizen photo report to eliminate unmonitored blind spot."
    elif total_score >= 80:
        urgency = "immediate"
        recommendation = "Dispatch emergency desilting & jetting crew immediately and prepare localized flood diversion."
    elif total_score >= 60:
        urgency = "high"
        recommendation = "Prioritize grate clearing and silt removal before next rainfall peak."
    elif total_score >= 38:
        urgency = "scheduled"
        recommendation = "Assign to next preventive maintenance cycle and continue monitoring trends."
    else:
        urgency = "routine"
        recommendation = "Keep under routine monitoring; no urgent cleaning required."

    factors = [
        {
            "factor": "Blockage severity",
            "weight_pct": 25,
            "max_points": 25.0,
            "points_awarded": sev_pts,
            "data_available": sev_avail,
            "observation": sev_obs,
        },
        {
            "factor": "Water-level trend",
            "weight_pct": 20,
            "max_points": 20.0,
            "points_awarded": trend_pts,
            "data_available": trend_avail,
            "observation": trend_obs,
        },
        {
            "factor": "Rainfall exposure",
            "weight_pct": 20,
            "max_points": 20.0,
            "points_awarded": rain_pts,
            "data_available": True,
            "observation": rain_obs,
        },
        {
            "factor": "Nearby population / critical infrastructure",
            "weight_pct": 15,
            "max_points": 15.0,
            "points_awarded": pop_pts,
            "data_available": True,
            "observation": pop_obs,
        },
        {
            "factor": "Time since last inspection",
            "weight_pct": 10,
            "max_points": 10.0,
            "points_awarded": time_pts,
            "data_available": time_avail,
            "observation": time_obs,
        },
        {
            "factor": "Evidence confidence",
            "weight_pct": 10,
            "max_points": 10.0,
            "points_awarded": conf_pts,
            "data_available": combined_risk.get("status") != "unknown",
            "observation": conf_obs,
        },
    ]

    return {
        "total_score": total_score,
        "urgency": urgency,
        "recommendation": recommendation,
        "factors": factors,
        "missing_information": missing_info,
        "weights_disclaimer": (
            "Provisional demonstration weights (25/20/20/15/10/10), not scientifically validated thresholds. "
            "Missing data is reported transparently and never treated as zero risk."
        ),
    }
