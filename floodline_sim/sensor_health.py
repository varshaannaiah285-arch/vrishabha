"""Sensor health simulation and fault classification for FLOODLINE.

Demonstrates normal operation, disconnected sensors, missing readings, stuck
sensor values, and abnormal sensor values. Enforces the domain rule that a
failed sensor must be classified as a sensor fault rather than a drainage blockage.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .schemas import (
    DrainLocation,
    EventClassification,
    SensorHealthAssessment,
    SensorHealthState,
    SensorReading,
)


def inject_sensor_fault(
    readings: list[SensorReading],
    fault_state: SensorHealthState,
    seed: int = 42,
) -> list[SensorReading]:
    """Apply a simulated sensor health condition to an existing time-series."""
    if fault_state == SensorHealthState.NORMAL:
        return [r.model_copy(deep=True) for r in readings]

    rng = np.random.default_rng(seed)
    mutated: list[SensorReading] = []
    n = len(readings)

    if fault_state == SensorHealthState.DISCONNECTED:
        # Sensor transmits briefly then drops offline completely
        cutoff = max(2, n // 6)
        for idx, r in enumerate(readings):
            copy = r.model_copy(deep=True)
            if idx >= cutoff:
                copy.water_level_cm = None
                copy.flow_rate_lps = None
                copy.rainfall_mm_hr = None
                copy.fill_ratio = None
                copy.packet_received = False
                copy.health_state = SensorHealthState.DISCONNECTED
                copy.notes = "SIMULATED FAULT: Sensor disconnected (no telemetry packet)"
            mutated.append(copy)
        return mutated

    if fault_state == SensorHealthState.MISSING_READINGS:
        # Intermittent telemetry packet drops across ~45% of intervals
        drop_indices = set(rng.choice(range(1, n), size=max(2, int(n * 0.45)), replace=False).tolist())
        for idx, r in enumerate(readings):
            copy = r.model_copy(deep=True)
            if idx in drop_indices:
                copy.water_level_cm = None
                copy.flow_rate_lps = None
                copy.rainfall_mm_hr = None
                copy.fill_ratio = None
                copy.packet_received = False
                copy.health_state = SensorHealthState.MISSING_READINGS
                copy.notes = "SIMULATED FAULT: Missing reading packet dropped"
            mutated.append(copy)
        return mutated

    if fault_state == SensorHealthState.STUCK:
        # Sensor freezes at a constant reading from step 3 onward
        anchor_idx = min(3, max(0, n - 1))
        stuck_level = readings[anchor_idx].water_level_cm or 42.0
        stuck_flow = readings[anchor_idx].flow_rate_lps or 27.5
        stuck_rain = readings[anchor_idx].rainfall_mm_hr or 1.2
        stuck_fill = readings[anchor_idx].fill_ratio
        for idx, r in enumerate(readings):
            copy = r.model_copy(deep=True)
            if idx >= anchor_idx:
                copy.water_level_cm = stuck_level
                copy.flow_rate_lps = stuck_flow
                copy.rainfall_mm_hr = stuck_rain
                copy.fill_ratio = stuck_fill
                copy.health_state = SensorHealthState.STUCK
                copy.notes = (
                    f"SIMULATED FAULT: Sensor value stuck at {stuck_level} cm / {stuck_flow} L/s"
                )
            mutated.append(copy)
        return mutated

    if fault_state == SensorHealthState.ABNORMAL:
        # Inject physically impossible spikes and negative sensor artifacts
        corrupt_start = max(2, n // 4)
        for idx, r in enumerate(readings):
            copy = r.model_copy(deep=True)
            if idx >= corrupt_start and idx % 2 == 0:
                if idx % 4 == 0:
                    copy.water_level_cm = -42.5
                    copy.flow_rate_lps = -15.0
                else:
                    copy.water_level_cm = 999.9
                    copy.flow_rate_lps = 4500.0
                copy.fill_ratio = None
                copy.health_state = SensorHealthState.ABNORMAL
                copy.notes = "SIMULATED FAULT: Abnormal out-of-range telemetry value"
            mutated.append(copy)
        return mutated

    raise ValueError(f"Unsupported fault_state: {fault_state}")


def assess_sensor_health(
    readings: list[SensorReading],
    drain: DrainLocation,
) -> SensorHealthAssessment:
    """Inspect telemetry for sensor faults.

    A failed sensor is ALWAYS classified as `EventClassification.SENSOR_FAULT`
    with `is_drainage_blockage=False`, preventing false blockage alerts.
    """
    if not drain.has_sensor or not drain.sensor_id:
        raise ValueError(f"Cannot assess sensor health on sensorless drain '{drain.drain_id}'.")

    if not readings:
        return SensorHealthAssessment(
            drain_id=drain.drain_id,
            sensor_id=drain.sensor_id,
            health_state=SensorHealthState.DISCONNECTED,
            classification=EventClassification.SENSOR_FAULT,
            is_sensor_fault=True,
            is_drainage_blockage=False,
            confidence=0.98,
            fault_reasons=["Zero telemetry packets received in observation window."],
            recommended_action="Dispatch field technician to inspect sensor power and LoRa/cellular link.",
        )

    df = pd.DataFrame([r.model_dump() for r in readings])
    total = len(df)
    missing_mask = (~df["packet_received"]) | df["water_level_cm"].isna() | df["flow_rate_lps"].isna()
    missing_count = int(missing_mask.sum())
    missing_ratio = missing_count / total

    fault_reasons: list[str] = []

    # 1. Disconnected: majority missing or trailing consecutive blackout
    trailing_missing = 0
    for received in reversed(df["packet_received"].tolist()):
        if not received:
            trailing_missing += 1
        else:
            break

    if missing_ratio >= 0.70 or trailing_missing >= max(5, total // 2):
        fault_reasons.append(
            f"Sensor offline: {missing_count}/{total} packets missing "
            f"(trailing blackout of {trailing_missing} intervals)."
        )
        return SensorHealthAssessment(
            drain_id=drain.drain_id,
            sensor_id=drain.sensor_id,
            health_state=SensorHealthState.DISCONNECTED,
            classification=EventClassification.SENSOR_FAULT,
            is_sensor_fault=True,
            is_drainage_blockage=False,
            confidence=0.97,
            fault_reasons=fault_reasons,
            recommended_action="Treat as sensor outage (not blockage); verify gateway connectivity and battery.",
        )

    # 2. Abnormal out-of-range telemetry values
    valid_df = df[~missing_mask]
    if not valid_df.empty:
        max_plausible_level = drain.max_capacity_cm * 2.5
        abnormal_mask = (
            (valid_df["water_level_cm"] < 0.0)
            | (valid_df["water_level_cm"] > max_plausible_level)
            | (valid_df["flow_rate_lps"] < 0.0)
            | (valid_df["flow_rate_lps"] > 1000.0)
            | (valid_df["rainfall_mm_hr"] < 0.0)
            | (valid_df["rainfall_mm_hr"] > 400.0)
        )
        abnormal_count = int(abnormal_mask.sum())
        if abnormal_count > 0:
            fault_reasons.append(
                f"Detected {abnormal_count} physically impossible / out-of-range readings "
                "(negative depth/flow or extreme spike)."
            )
            return SensorHealthAssessment(
                drain_id=drain.drain_id,
                sensor_id=drain.sensor_id,
                health_state=SensorHealthState.ABNORMAL,
                classification=EventClassification.SENSOR_FAULT,
                is_sensor_fault=True,
                is_drainage_blockage=False,
                confidence=0.96,
                fault_reasons=fault_reasons,
                recommended_action="Flag sensor fault and exclude corrupted readings from blockage inference.",
            )

    # 3. Missing intermittent readings
    if missing_ratio >= 0.15:
        fault_reasons.append(
            f"Intermittent telemetry loss: {missing_count}/{total} intervals missing ({missing_ratio:.0%})."
        )
        return SensorHealthAssessment(
            drain_id=drain.drain_id,
            sensor_id=drain.sensor_id,
            health_state=SensorHealthState.MISSING_READINGS,
            classification=EventClassification.SENSOR_FAULT,
            is_sensor_fault=True,
            is_drainage_blockage=False,
            confidence=0.90,
            fault_reasons=fault_reasons,
            recommended_action="Mark telemetry degraded; inspect ultrasonic/flow probe wiring and signal.",
        )

    # 4. Stuck sensor values (zero variance across >= 5 consecutive valid intervals)
    if len(valid_df) >= 5:
        levels = valid_df["water_level_cm"].to_numpy(dtype=float)
        flows = valid_df["flow_rate_lps"].to_numpy(dtype=float)
        max_run = _longest_constant_run(levels, flows)
        if max_run >= 5:
            fault_reasons.append(
                f"Sensor values flatlined identically for {max_run} consecutive intervals."
            )
            return SensorHealthAssessment(
                drain_id=drain.drain_id,
                sensor_id=drain.sensor_id,
                health_state=SensorHealthState.STUCK,
                classification=EventClassification.SENSOR_FAULT,
                is_sensor_fault=True,
                is_drainage_blockage=False,
                confidence=0.93,
                fault_reasons=fault_reasons,
                recommended_action="Identify as stuck sensor fault (not blockage); schedule sensor recalibration.",
            )

    return SensorHealthAssessment(
        drain_id=drain.drain_id,
        sensor_id=drain.sensor_id,
        health_state=SensorHealthState.NORMAL,
        classification=EventClassification.NORMAL,
        is_sensor_fault=False,
        is_drainage_blockage=False,
        confidence=0.95,
        fault_reasons=[],
        recommended_action="Sensor telemetry healthy; safe to use for hydraulic early-warning analysis.",
    )


def _longest_constant_run(levels: np.ndarray, flows: np.ndarray) -> int:
    """Return longest run where both water level and flow rate stay bit-identical."""
    if len(levels) == 0:
        return 0
    best = 1
    current = 1
    for i in range(1, len(levels)):
        if np.isclose(levels[i], levels[i - 1], atol=1e-6) and np.isclose(flows[i], flows[i - 1], atol=1e-6):
            current += 1
            best = max(best, current)
        else:
            current = 1
    return best
