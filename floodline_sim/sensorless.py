"""Sensorless citizen report and historical/rainfall risk assessment engine.

Models drains that have NO physical IoT sensor. Citizen photos, geolocation,
ambient rainfall, and historical blockage records drive risk scoring without
ever fabricating fake sensor readings.
"""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib

from .schemas import (
    CitizenReportInput,
    DrainLocation,
    SensorlessIncidentResult,
)
from .sensor_simulator import DEFAULT_SIM_START


DEFAULT_SENSORLESS_DRAINS: dict[str, DrainLocation] = {
    "DRAIN-SL1": DrainLocation(
        drain_id="DRAIN-SL1",
        name="Old Bazaar Lane Open Drain (Sensorless)",
        zone="East Heritage Ward",
        latitude=12.9695,
        longitude=77.6104,
        has_sensor=False,
        sensor_id=None,
        max_capacity_cm=120.0,
        baseline_water_level_cm=20.0,
        baseline_flow_lps=25.0,
        historical_incidents=4,
    ),
    "DRAIN-SL2": DrainLocation(
        drain_id="DRAIN-SL2",
        name="Temple Tank Alley Grate (Sensorless)",
        zone="South Old Town",
        latitude=12.9631,
        longitude=77.6062,
        has_sensor=False,
        sensor_id=None,
        max_capacity_cm=110.0,
        baseline_water_level_cm=18.0,
        baseline_flow_lps=22.0,
        historical_incidents=2,
    ),
}


def assess_sensorless_citizen_report(
    report: CitizenReportInput,
    seed: int = 42,
) -> SensorlessIncidentResult:
    """Assess flood/blockage risk for a sensorless drain from citizen + weather + history evidence.

    Strictly guarantees `has_sensor=False`, `sensor_id=None`, and `sensor_readings=[]`.
    """
    ts = report.timestamp or DEFAULT_SIM_START
    digest = hashlib.sha256(
        f"{seed}:{report.drain_id}:{report.photo_uri}:{ts.isoformat()}".encode("utf-8")
    ).hexdigest()[:8]
    incident_id = f"SL-INC-{digest.upper()}"

    risk_factors: list[str] = ["Citizen visual report with attached photograph"]

    # Photo presence & description severity heuristic
    desc_lower = report.description.lower()
    report_score = 0.28
    severe_keywords = ("overflow", "flood", "choked", "completely blocked", "plastic", "standing water", "submerged")
    matched = [kw for kw in severe_keywords if kw in desc_lower]
    if matched:
        report_score += min(0.17, 0.06 * len(matched))
        risk_factors.append(f"Report indicates severe blockage cues ({', '.join(matched)})")

    # Rainfall contribution (0 to 0.30)
    rain = report.rainfall_mm_hr
    rain_score = min(0.30, (rain / 60.0) * 0.30)
    if rain >= 30.0:
        risk_factors.append(f"Heavy regional rainfall ({rain:.1f} mm/hr) increasing runoff load")
    elif rain >= 10.0:
        risk_factors.append(f"Moderate rainfall ({rain:.1f} mm/hr) adding surface runoff")

    # Historical blockage evidence (0 to 0.15)
    hist_count = report.historical_blockage_count
    hist_score = min(0.15, hist_count * 0.035)
    if hist_count >= 2:
        risk_factors.append(f"Recurring hotspot: {hist_count} historical blockages logged at location")

    # Cleaning backlog (0 to 0.10)
    days = report.days_since_last_cleaning
    cleaning_score = min(0.10, (days / 90.0) * 0.10)
    if days >= 45:
        risk_factors.append(f"Overdue maintenance: {days} days since last recorded cleaning")

    risk_score = round(min(1.0, report_score + rain_score + hist_score + cleaning_score), 3)

    if risk_score >= 0.78:
        risk_level = "critical"
        action = "Dispatch rapid-response desilting crew immediately and verify via field photo."
    elif risk_score >= 0.58:
        risk_level = "high"
        action = "Create high-priority maintenance task and capture before-cleaning inspection photo."
    elif risk_score >= 0.38:
        risk_level = "medium"
        action = "Schedule preventive drain inspection and clearing within 24 hours."
    else:
        risk_level = "low"
        action = "Log citizen observation and monitor regional rainfall updates."

    return SensorlessIncidentResult(
        incident_id=incident_id,
        drain_id=report.drain_id,
        location_name=report.location_name,
        latitude=report.latitude,
        longitude=report.longitude,
        has_sensor=False,
        sensor_id=None,
        sensor_readings=[],
        photo_uri=report.photo_uri,
        description=report.description,
        reporter_id=report.reporter_id,
        rainfall_mm_hr=report.rainfall_mm_hr,
        historical_blockage_count=report.historical_blockage_count,
        days_since_last_cleaning=report.days_since_last_cleaning,
        risk_score=risk_score,
        risk_level=risk_level,
        risk_factors=risk_factors,
        recommended_action=action,
        timestamp=ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc),
        is_simulated=True,
    )


def create_sample_sensorless_report(
    drain_id: str = "DRAIN-SL1",
    rainfall_mm_hr: float = 34.0,
    timestamp: datetime | None = None,
) -> CitizenReportInput:
    """Build a repeatable sample citizen report for a sensorless drain."""
    drain = DEFAULT_SENSORLESS_DRAINS.get(drain_id) or DEFAULT_SENSORLESS_DRAINS["DRAIN-SL1"]
    return CitizenReportInput(
        drain_id=drain.drain_id,
        location_name=drain.name,
        latitude=drain.latitude,
        longitude=drain.longitude,
        photo_uri=f"uploads/citizen/{drain.drain_id.lower()}-blocked-grate.jpg",
        description=(
            "Grate choked with plastic waste and silt; standing water pooling at curb "
            "during afternoon rain."
        ),
        reporter_id="citizen-ward14-208",
        rainfall_mm_hr=rainfall_mm_hr,
        historical_blockage_count=drain.historical_incidents,
        days_since_last_cleaning=62,
        timestamp=timestamp or DEFAULT_SIM_START,
    )
