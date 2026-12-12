"""Repeatable Simulation Lab scenario engine for FLOODLINE."""

from __future__ import annotations

from datetime import datetime
import hashlib
from typing import Any, Optional

import pandas as pd

from .network_sim import simulate_network_propagation
from .schemas import (
    DrainLocation,
    DrainagePattern,
    EventClassification,
    NetworkSimulationResult,
    ScenarioRunResult,
    ScenarioType,
    SensorHealthAssessment,
    SensorHealthState,
    SensorReading,
    SensorlessIncidentResult,
    SimulationEvent,
    TriggerScenarioRequest,
)
from .sensor_health import assess_sensor_health, inject_sensor_fault
from .sensor_simulator import (
    DEFAULT_SIM_START,
    get_drain_location,
    readings_to_dataframe,
    simulate_sensor_series,
)
from .sensorless import (
    DEFAULT_SENSORLESS_DRAINS,
    assess_sensorless_citizen_report,
    create_sample_sensorless_report,
)


def run_scenario(request: TriggerScenarioRequest) -> ScenarioRunResult:
    """Execute a repeatable Simulation Lab scenario and emit readings + events."""
    t0 = request.start_time or DEFAULT_SIM_START
    run_id = _deterministic_run_id(request, t0)

    readings: list[SensorReading] = []
    health_assessments: list[SensorHealthAssessment] = []
    events: list[SimulationEvent] = []
    sensorless_incidents: list[SensorlessIncidentResult] = []
    locations: list[DrainLocation] = []
    network_sim: Optional[NetworkSimulationResult] = None

    scenario = request.scenario

    if scenario == ScenarioType.SENSORLESS_CITIZEN_REPORT:
        sl_drain = DEFAULT_SENSORLESS_DRAINS.get(
            request.drain_id, DEFAULT_SENSORLESS_DRAINS["DRAIN-SL1"]
        ).model_copy(deep=True)
        locations.append(sl_drain)
        report = create_sample_sensorless_report(
            drain_id=sl_drain.drain_id,
            rainfall_mm_hr=34.0,
            timestamp=t0,
        )
        incident = assess_sensorless_citizen_report(report, seed=request.seed)
        sensorless_incidents.append(incident)
        events.append(
            SimulationEvent(
                event_id=f"{run_id}-EVT-01",
                scenario_run_id=run_id,
                scenario_type=scenario,
                drain_id=sl_drain.drain_id,
                sensor_id=None,
                timestamp=t0,
                classification=EventClassification.CITIZEN_REPORT_RISK,
                severity="high" if incident.risk_level in {"high", "critical"} else "medium",
                title=f"Sensorless Citizen Blockage Report at {sl_drain.name}",
                summary=(
                    f"Citizen reported grate blockage with photo ({incident.photo_uri}). "
                    f"Risk={incident.risk_level.upper()} ({incident.risk_score}). "
                    "No physical sensor installed; zero sensor readings fabricated."
                ),
                early_warning_detected=True,
                is_sensor_fault=False,
                metadata={
                    "has_sensor": False,
                    "incident_id": incident.incident_id,
                    "risk_score": incident.risk_score,
                    "risk_level": incident.risk_level,
                },
            )
        )

    elif scenario == ScenarioType.MULTIPLE_SIMULTANEOUS_INCIDENTS:
        # 1. Partial blockage at DRAIN-A1
        d_a1 = get_drain_location("DRAIN-A1")
        r_a1 = simulate_sensor_series(
            d_a1, DrainagePattern.PARTIAL_BLOCKAGE, request.steps, request.interval_minutes, request.seed, t0, run_id
        )
        h_a1 = assess_sensor_health(r_a1, d_a1)
        locations.append(d_a1)
        readings.extend(r_a1)
        health_assessments.append(h_a1)
        events.append(_build_hydraulic_event(run_id, scenario, d_a1, r_a1, h_a1, "EVT-01"))

        # 2. Severe blockage at DRAIN-B2 + NetworkX propagation
        d_b2 = get_drain_location("DRAIN-B2")
        r_b2 = simulate_sensor_series(
            d_b2, DrainagePattern.SEVERE_BLOCKAGE, request.steps, request.interval_minutes, request.seed + 1, t0, run_id
        )
        h_b2 = assess_sensor_health(r_b2, d_b2)
        locations.append(d_b2)
        readings.extend(r_b2)
        health_assessments.append(h_b2)
        events.append(_build_hydraulic_event(run_id, scenario, d_b2, r_b2, h_b2, "EVT-02"))
        network_sim = simulate_network_propagation(
            blocked_segment_id="DRAIN-B2", blockage_factor=0.85, rainfall_mm_hr=32.0
        )

        # 3. Sensor failure (STUCK) at DRAIN-C3 -> must classify as sensor_fault, NOT blockage
        d_c3 = get_drain_location("DRAIN-C3")
        r_c3_clean = simulate_sensor_series(
            d_c3, DrainagePattern.NORMAL, request.steps, request.interval_minutes, request.seed + 2, t0, run_id
        )
        r_c3 = inject_sensor_fault(r_c3_clean, fault_state=SensorHealthState.STUCK, seed=request.seed + 2)
        h_c3 = assess_sensor_health(r_c3, d_c3)
        locations.append(d_c3)
        readings.extend(r_c3)
        health_assessments.append(h_c3)
        events.append(_build_fault_event(run_id, scenario, d_c3, r_c3, h_c3, "EVT-03"))

        # 4. Sensorless citizen report at DRAIN-SL1
        d_sl1 = DEFAULT_SENSORLESS_DRAINS["DRAIN-SL1"].model_copy(deep=True)
        locations.append(d_sl1)
        report = create_sample_sensorless_report("DRAIN-SL1", rainfall_mm_hr=38.0, timestamp=t0)
        inc_sl1 = assess_sensorless_citizen_report(report, seed=request.seed + 3)
        sensorless_incidents.append(inc_sl1)
        events.append(
            SimulationEvent(
                event_id=f"{run_id}-EVT-04",
                scenario_run_id=run_id,
                scenario_type=scenario,
                drain_id=d_sl1.drain_id,
                sensor_id=None,
                timestamp=t0,
                classification=EventClassification.CITIZEN_REPORT_RISK,
                severity="critical" if inc_sl1.risk_level == "critical" else "high",
                title=f"Concurrent Sensorless Report at {d_sl1.name}",
                summary=f"Citizen report risk={inc_sl1.risk_level.upper()} ({inc_sl1.risk_score}); no sensor installed.",
                early_warning_detected=True,
                is_sensor_fault=False,
                metadata={"has_sensor": False, "incident_id": inc_sl1.incident_id},
            )
        )

    elif scenario == ScenarioType.SENSOR_FAILURE:
        drain = get_drain_location(request.drain_id if request.drain_id != "DRAIN-SL1" else "DRAIN-A1")
        fault_mode = request.fault_mode or SensorHealthState.DISCONNECTED
        clean = simulate_sensor_series(
            drain, DrainagePattern.NORMAL, request.steps, request.interval_minutes, request.seed, t0, run_id
        )
        faulty = inject_sensor_fault(clean, fault_state=fault_mode, seed=request.seed)
        health = assess_sensor_health(faulty, drain)
        locations.append(drain)
        readings.extend(faulty)
        health_assessments.append(health)
        events.append(_build_fault_event(run_id, scenario, drain, faulty, health, "EVT-01"))

    else:
        drain = get_drain_location(request.drain_id if request.drain_id != "DRAIN-SL1" else "DRAIN-A1")
        pattern_map = {
            ScenarioType.NORMAL: DrainagePattern.NORMAL,
            ScenarioType.PARTIAL_BLOCKAGE: DrainagePattern.PARTIAL_BLOCKAGE,
            ScenarioType.SEVERE_BLOCKAGE: DrainagePattern.SEVERE_BLOCKAGE,
            ScenarioType.HEAVY_RAINFALL: DrainagePattern.HEAVY_RAINFALL,
            ScenarioType.RAPID_WATER_RISE: DrainagePattern.RAPID_WATER_RISE,
            ScenarioType.REDUCED_FLOW: DrainagePattern.REDUCED_FLOW,
        }
        pattern = pattern_map[scenario]
        series = simulate_sensor_series(
            drain, pattern, request.steps, request.interval_minutes, request.seed, t0, run_id
        )
        health = assess_sensor_health(series, drain)
        locations.append(drain)
        readings.extend(series)
        health_assessments.append(health)
        events.append(_build_hydraulic_event(run_id, scenario, drain, series, health, "EVT-01"))

        if scenario in {ScenarioType.PARTIAL_BLOCKAGE, ScenarioType.SEVERE_BLOCKAGE}:
            bf = 0.55 if scenario == ScenarioType.PARTIAL_BLOCKAGE else 0.88
            rf = max((r.rainfall_mm_hr or 0.0) for r in series)
            network_sim = simulate_network_propagation(
                blocked_segment_id=drain.drain_id,
                blockage_factor=bf,
                rainfall_mm_hr=round(rf, 2),
            )

    summary_stats = _compute_summary_stats(readings, health_assessments, events, sensorless_incidents)

    return ScenarioRunResult(
        scenario_run_id=run_id,
        scenario_type=scenario,
        seed=request.seed,
        started_at=t0,
        drain_locations=locations,
        readings=readings,
        health_assessments=health_assessments,
        events=events,
        sensorless_incidents=sensorless_incidents,
        network_simulation=network_sim,
        summary_stats=summary_stats,
        is_simulated=True,
    )


def _deterministic_run_id(request: TriggerScenarioRequest, t0: datetime) -> str:
    raw = f"{request.scenario.value}:{request.drain_id}:{request.steps}:{request.seed}:{request.fault_mode}:{t0.isoformat()}"
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:8].upper()
    return f"RUN-{request.scenario.value[:6].upper()}-{digest}"


def _build_fault_event(
    run_id: str,
    scenario: ScenarioType,
    drain: DrainLocation,
    readings: list[SensorReading],
    health: SensorHealthAssessment,
    suffix: str,
) -> SimulationEvent:
    ts = readings[-1].timestamp if readings else DEFAULT_SIM_START
    return SimulationEvent(
        event_id=f"{run_id}-{suffix}",
        scenario_run_id=run_id,
        scenario_type=scenario,
        drain_id=drain.drain_id,
        sensor_id=drain.sensor_id,
        timestamp=ts,
        classification=EventClassification.SENSOR_FAULT,
        severity="medium",
        title=f"Sensor Fault Detected ({health.health_state.value}) at {drain.drain_id}",
        summary=(
            f"Telemetry flagged as sensor_fault ({health.health_state.value}), "
            "NOT classified as a drainage blockage. "
            + (" ".join(health.fault_reasons))
        ),
        early_warning_detected=False,
        is_sensor_fault=True,
        metadata={
            "health_state": health.health_state.value,
            "is_drainage_blockage": False,
            "recommended_action": health.recommended_action,
        },
    )


def _build_hydraulic_event(
    run_id: str,
    scenario: ScenarioType,
    drain: DrainLocation,
    readings: list[SensorReading],
    health: SensorHealthAssessment,
    suffix: str,
) -> SimulationEvent:
    df = readings_to_dataframe(readings)
    peak_level = float(df["water_level_cm"].max())
    min_flow = float(df["flow_rate_lps"].min())
    max_flow = float(df["flow_rate_lps"].max())
    max_rain = float(df["rainfall_mm_hr"].max())
    peak_fill = round(peak_level / drain.max_capacity_cm, 3)
    ts = readings[-1].timestamp
    pattern = readings[0].pattern

    if pattern == DrainagePattern.NORMAL:
        classification = EventClassification.NORMAL
        severity = "info"
        early = False
        title = f"Normal Drainage Conditions at {drain.drain_id}"
        summary = f"Water level steady (peak {peak_level:.1f} cm, {peak_fill:.0%} capacity) with healthy flow."
    elif pattern == DrainagePattern.HEAVY_RAINFALL:
        classification = EventClassification.HEAVY_RAINFALL_LOAD
        severity = "medium"
        early = True
        title = f"Heavy Rainfall Surge at {drain.drain_id}"
        summary = (
            f"Storm peak {max_rain:.1f} mm/hr raised level to {peak_level:.1f} cm, "
            f"but flow surged to {max_flow:.1f} L/s confirming drain remains unobstructed."
        )
    elif pattern == DrainagePattern.SEVERE_BLOCKAGE:
        classification = EventClassification.SEVERE_BLOCKAGE
        severity = "critical"
        early = True
        title = f"Severe Blockage Alert at {drain.drain_id}"
        summary = (
            f"Critical level {peak_level:.1f} cm ({peak_fill:.0%} capacity) with choked flow "
            f"dropping to {min_flow:.1f} L/s."
        )
    elif pattern == DrainagePattern.PARTIAL_BLOCKAGE:
        classification = EventClassification.PARTIAL_BLOCKAGE
        severity = "high"
        early = True
        title = f"Partial Blockage Early Warning at {drain.drain_id}"
        summary = (
            f"Divergence detected: water level climbed to {peak_level:.1f} cm while flow dropped "
            f"to {min_flow:.1f} L/s."
        )
    elif pattern == DrainagePattern.RAPID_WATER_RISE:
        classification = EventClassification.EARLY_WARNING
        severity = "critical"
        early = True
        title = f"Rapid Water-Level Rise Warning at {drain.drain_id}"
        summary = f"Flash rise pushed water depth to {peak_level:.1f} cm ({peak_fill:.0%} capacity)."
    else:  # REDUCED_FLOW or GRADUAL_RISE
        classification = EventClassification.EARLY_WARNING
        severity = "medium"
        early = True
        title = f"Early Warning ({pattern.value}) at {drain.drain_id}"
        summary = (
            f"Flow fell to {min_flow:.1f} L/s with water level reaching {peak_level:.1f} cm."
        )

    return SimulationEvent(
        event_id=f"{run_id}-{suffix}",
        scenario_run_id=run_id,
        scenario_type=scenario,
        drain_id=drain.drain_id,
        sensor_id=drain.sensor_id,
        timestamp=ts,
        classification=classification,
        severity=severity,
        title=title,
        summary=summary,
        early_warning_detected=early,
        is_sensor_fault=False,
        metadata={
            "pattern": pattern.value,
            "peak_water_level_cm": round(peak_level, 2),
            "min_flow_rate_lps": round(min_flow, 2),
            "max_rainfall_mm_hr": round(max_rain, 2),
            "peak_fill_ratio": peak_fill,
            "health_state": health.health_state.value,
        },
    )


def _compute_summary_stats(
    readings: list[SensorReading],
    health_assessments: list[SensorHealthAssessment],
    events: list[SimulationEvent],
    sensorless_incidents: list[SensorlessIncidentResult],
) -> dict[str, Any]:
    stats: dict[str, Any] = {
        "total_readings": len(readings),
        "event_count": len(events),
        "sensor_faults_detected": sum(1 for h in health_assessments if h.is_sensor_fault),
        "sensorless_incidents": len(sensorless_incidents),
        "early_warnings_triggered": sum(1 for e in events if e.early_warning_detected),
    }
    if readings:
        df = readings_to_dataframe(readings)
        valid_levels = df["water_level_cm"].dropna()
        valid_flows = df["flow_rate_lps"].dropna()
        valid_rain = df["rainfall_mm_hr"].dropna()
        stats.update(
            {
                "valid_readings": int(df["packet_received"].sum()),
                "missing_readings": int((~df["packet_received"]).sum()),
                "peak_water_level_cm": round(float(valid_levels.max()), 2) if not valid_levels.empty else None,
                "min_flow_rate_lps": round(float(valid_flows.min()), 2) if not valid_flows.empty else None,
                "max_rainfall_mm_hr": round(float(valid_rain.max()), 2) if not valid_rain.empty else None,
            }
        )
    return stats
