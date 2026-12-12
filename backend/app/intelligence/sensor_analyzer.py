from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
import numpy as np
import pandas as pd


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def evaluate_sensor_risk(
    readings: list[dict[str, Any]],
    depth_cm: float,
    warning_level_cm: float,
    critical_level_cm: float,
    has_sensor: bool,
    sensor_online: bool,
) -> dict[str, Any]:
    """
    Analyze simulated/measured IoT water-level, flow-rate, turbidity, and rainfall
    time-series using Pandas/NumPy trend analysis rather than a single snapshot.
    """
    if not has_sensor or not sensor_online or not readings:
        missing_reason = (
            "Drain has no IoT sensor hardware."
            if not has_sensor
            else ("Assigned IoT sensor is currently offline." if not sensor_online else "No sensor readings recorded.")
        )
        return {
            "available": False,
            "status": "unavailable",
            "score": None,
            "blockage_likelihood": None,
            "reading_count": len(readings),
            "is_simulated": True,
            "water_level_trend": {
                "direction": "unavailable",
                "rate_cm_per_hr": None,
                "delta_cm": None,
                "latest_cm": None,
                "abnormal_increase": False,
            },
            "flow_trend": {
                "direction": "unavailable",
                "rate_lps_per_hr": None,
                "delta_lps": None,
                "latest_lps": None,
                "reduced_flow": False,
            },
            "detected_patterns": [],
            "triggers": [],
            "supporting_evidence": [missing_reason],
        }

    df = pd.DataFrame(readings).copy()
    df["recorded_at_dt"] = pd.to_datetime(df["recorded_at"], utc=True)
    df = df.sort_values("recorded_at_dt", ascending=True).reset_index(drop=True)

    latest = df.iloc[-1]
    latest_level = float(latest["water_level_cm"])
    latest_flow = float(latest["flow_rate_lps"])
    latest_turbidity = float(latest["turbidity_ntu"])
    latest_rain = float(latest["rainfall_mm_hr"])
    is_simulated = bool(df["is_simulated"].iloc[-1]) if "is_simulated" in df.columns else True

    # Compute elapsed hours relative to first reading in window
    t0 = _ensure_utc(df["recorded_at_dt"].iloc[0].to_pydatetime())
    elapsed_hrs = np.array(
        [(_ensure_utc(ts.to_pydatetime()) - t0).total_seconds() / 3600.0 for ts in df["recorded_at_dt"]],
        dtype=float,
    )

    level_slope = 0.0
    flow_slope = 0.0
    level_delta = 0.0
    flow_delta = 0.0
    if len(df) >= 2:
        level_delta = round(float(latest_level - df["water_level_cm"].iloc[0]), 2)
        flow_delta = round(float(latest_flow - df["flow_rate_lps"].iloc[0]), 2)
        span_hrs = float(elapsed_hrs[-1] - elapsed_hrs[0])
        if span_hrs > 0.02:
            level_slope = float(np.polyfit(elapsed_hrs, df["water_level_cm"].to_numpy(dtype=float), 1)[0])
            flow_slope = float(np.polyfit(elapsed_hrs, df["flow_rate_lps"].to_numpy(dtype=float), 1)[0])
        else:
            # Close consecutive readings: express step delta per nominal 0.25 hr step
            level_slope = level_delta * 2.0
            flow_slope = flow_delta * 2.0

    level_slope = round(level_slope, 2)
    flow_slope = round(flow_slope, 2)

    if level_slope >= 15.0 or level_delta >= 18.0:
        level_dir = "rising_rapidly"
    elif level_slope >= 4.0 or level_delta >= 6.0:
        level_dir = "rising"
    elif level_slope <= -4.0 or level_delta <= -6.0:
        level_dir = "falling"
    else:
        level_dir = "stable"

    if flow_slope <= -3.0 or flow_delta <= -4.0:
        flow_dir = "declining"
    elif flow_slope >= 3.0 or flow_delta >= 4.0:
        flow_dir = "recovering"
    else:
        flow_dir = "stable"

    fill_ratio = latest_level / max(depth_cm, 1.0)
    abnormal_increase = (
        (level_dir in {"rising", "rising_rapidly"} and latest_level >= 0.45 * depth_cm)
        or (level_delta >= 10.0 and latest_rain < 25.0)
    )
    reduced_flow = (
        (fill_ratio >= 0.45 and latest_flow <= 6.5)
        or (flow_dir == "declining" and latest_flow <= 10.0 and latest_level >= 0.40 * depth_cm)
        or (latest_flow <= 2.5 and latest_level >= 35.0)
    )

    patterns: list[str] = []
    triggers: list[str] = []
    evidence: list[str] = []

    if latest_level >= critical_level_cm:
        patterns.append("critical_water_level")
        triggers.append(f"Water level {latest_level:.1f} cm exceeds critical threshold ({critical_level_cm:.0f} cm)")
    elif latest_level >= warning_level_cm:
        patterns.append("warning_water_level")
        triggers.append(f"Water level {latest_level:.1f} cm exceeds warning threshold ({warning_level_cm:.0f} cm)")

    if abnormal_increase:
        patterns.append("abnormal_water_level_increase")
        triggers.append(
            f"Abnormal water-level rise (+{level_delta:.1f} cm across {len(df)} readings, {level_slope:+.1f} cm/hr) at {latest_rain:.1f} mm/hr rainfall"
        )

    if reduced_flow:
        patterns.append("reduced_flow")
        triggers.append(
            f"Reduced outflow ({latest_flow:.1f} L/s, trend {flow_slope:+.1f} L/s/hr) despite {fill_ratio * 100:.0f}% channel fill"
        )

    blockage_pattern = (
        (reduced_flow and latest_level >= 0.45 * depth_cm)
        or (abnormal_increase and flow_dir == "declining")
        or (latest_level >= warning_level_cm and latest_flow <= 8.0)
    )
    if blockage_pattern:
        patterns.append("possible_blockage_pattern")
        triggers.append("Hydraulic blockage signature: standing water column rising/high while outflow remains restricted")

    if not patterns:
        patterns.append("normal_drainage")

    # Transparent rule-based scoring out of 100
    level_pts = min(45.0, (latest_level / max(critical_level_cm, 1.0)) * 40.0)
    trend_pts = 14.0 if level_dir == "rising_rapidly" else (8.0 if abnormal_increase else 0.0)
    flow_pts = 24.0 if (reduced_flow and fill_ratio >= 0.50) else (14.0 if reduced_flow else 0.0)
    turbidity_pts = 11.0 if latest_turbidity >= 180.0 else (5.0 if latest_turbidity >= 100.0 else 0.0)
    rain_pts = min(10.0, (latest_rain / 55.0) * 10.0)

    raw_score = round(min(99.0, max(5.0, level_pts + trend_pts + flow_pts + turbidity_pts + rain_pts)), 1)

    if raw_score >= 78.0 or latest_level >= critical_level_cm:
        status = "critical"
    elif raw_score >= 55.0 or (blockage_pattern and latest_level >= warning_level_cm):
        status = "high"
    elif raw_score >= 32.0 or abnormal_increase or latest_level >= 0.72 * warning_level_cm:
        status = "moderate"
    else:
        status = "low"

    blockage_likelihood = round(
        min(0.97, max(0.05, (flow_pts * 1.9 + trend_pts * 1.5 + turbidity_pts * 1.6 + level_pts * 0.35) / 100.0)),
        2,
    )

    sim_label = "Simulated IoT" if is_simulated else "Test/Manual Reading"
    evidence.append(
        f"[{sim_label}] {len(df)} reading(s) analyzed: latest level {latest_level:.1f} cm (warn {warning_level_cm:.0f}, crit {critical_level_cm:.0f}), flow {latest_flow:.1f} L/s, turbidity {latest_turbidity:.0f} NTU."
    )
    if len(df) >= 2:
        evidence.append(
            f"Window trend: level change {level_delta:+.1f} cm ({level_slope:+.1f} cm/hr), flow change {flow_delta:+.1f} L/s ({flow_slope:+.1f} L/s/hr)."
        )
    else:
        evidence.append("Only 1 sensor reading in window; multi-reading slope analysis requires >= 2 readings.")

    return {
        "available": True,
        "status": status,
        "score": raw_score,
        "blockage_likelihood": blockage_likelihood,
        "reading_count": len(df),
        "is_simulated": is_simulated,
        "water_level_trend": {
            "direction": level_dir,
            "rate_cm_per_hr": level_slope,
            "delta_cm": level_delta,
            "latest_cm": latest_level,
            "abnormal_increase": abnormal_increase,
        },
        "flow_trend": {
            "direction": flow_dir,
            "rate_lps_per_hr": flow_slope,
            "delta_lps": flow_delta,
            "latest_lps": latest_flow,
            "reduced_flow": reduced_flow,
        },
        "detected_patterns": patterns,
        "triggers": triggers or ["All monitored telemetry within normal drainage bounds"],
        "supporting_evidence": evidence,
    }
