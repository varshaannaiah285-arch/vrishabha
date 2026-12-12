"""Time-series IoT sensor simulator for FLOODLINE.

Generates physically coherent, deterministic time-series readings (water level,
flow rate, rainfall) over time rather than isolated random numbers. Every reading
is explicitly marked as simulated and sensorless drains are strictly barred from
producing synthetic sensor readings.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional
import numpy as np
import pandas as pd

from .schemas import (
    DrainLocation,
    DrainagePattern,
    SensorHealthState,
    SensorReading,
)

DEFAULT_SIM_START = datetime(2026, 12, 12, 6, 0, 0, tzinfo=timezone.utc)

DEFAULT_DRAINS: dict[str, DrainLocation] = {
    "DRAIN-A1": DrainLocation(
        drain_id="DRAIN-A1",
        name="Market Street Catch Basin A1",
        zone="North Collector",
        latitude=12.9716,
        longitude=77.5946,
        has_sensor=True,
        sensor_id="SENS-A1-01",
        max_capacity_cm=150.0,
        baseline_water_level_cm=22.0,
        baseline_flow_lps=38.0,
        historical_incidents=1,
    ),
    "DRAIN-B2": DrainLocation(
        drain_id="DRAIN-B2",
        name="Station Road Culvert B2",
        zone="Central Trunk",
        latitude=12.9752,
        longitude=77.6011,
        has_sensor=True,
        sensor_id="SENS-B2-04",
        max_capacity_cm=180.0,
        baseline_water_level_cm=28.0,
        baseline_flow_lps=52.0,
        historical_incidents=2,
    ),
    "DRAIN-C3": DrainLocation(
        drain_id="DRAIN-C3",
        name="Riverbank Underpass C3",
        zone="South Outfall",
        latitude=12.9668,
        longitude=77.5892,
        has_sensor=True,
        sensor_id="SENS-C3-09",
        max_capacity_cm=160.0,
        baseline_water_level_cm=24.0,
        baseline_flow_lps=45.0,
        historical_incidents=0,
    ),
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
}


def get_drain_location(drain_id: str) -> DrainLocation:
    """Return a known drain configuration or create a default sensored drain."""
    if drain_id in DEFAULT_DRAINS:
        return DEFAULT_DRAINS[drain_id].model_copy(deep=True)
    return DrainLocation(
        drain_id=drain_id,
        name=f"Monitored Drain {drain_id}",
        zone="Simulation Zone",
        latitude=12.9700,
        longitude=77.5950,
        has_sensor=True,
        sensor_id=f"SENS-{drain_id}",
    )


def simulate_sensor_series(
    drain: DrainLocation,
    pattern: DrainagePattern,
    steps: int = 24,
    interval_minutes: int = 5,
    seed: int = 42,
    start_time: Optional[datetime] = None,
    run_tag: str = "sim",
) -> list[SensorReading]:
    """Generate a smooth, physically plausible time-series for a sensored drain.

    Raises:
        ValueError: If called on a sensorless drain (has_sensor=False).
    """
    if not drain.has_sensor or not drain.sensor_id:
        raise ValueError(
            f"Drain '{drain.drain_id}' has no physical sensor; "
            "refusing to fabricate sensor readings for a sensorless location."
        )

    rng = np.random.default_rng(seed)
    t0 = start_time or DEFAULT_SIM_START
    t_norm = np.linspace(0.0, 1.0, steps)

    base_level = drain.baseline_water_level_cm
    base_flow = drain.baseline_flow_lps
    cap = drain.max_capacity_cm

    # Smooth AR(1)-style correlated noise so readings evolve realistically over time
    noise_level = _correlated_noise(rng, steps, scale=0.8, rho=0.65)
    noise_flow = _correlated_noise(rng, steps, scale=1.1, rho=0.65)
    noise_rain = np.maximum(0.0, _correlated_noise(rng, steps, scale=0.35, rho=0.5))

    if pattern == DrainagePattern.NORMAL:
        diurnal = np.sin(np.pi * t_norm) * 3.0
        water_level = base_level + diurnal + noise_level
        flow_rate = base_flow + diurnal * 1.4 + noise_flow
        rainfall = np.clip(0.6 + np.sin(2 * np.pi * t_norm) * 0.4 + noise_rain, 0.0, 3.0)
        note = "Normal diurnal drainage flow"

    elif pattern == DrainagePattern.GRADUAL_RISE:
        # Slow progressive debris accumulation raising water level smoothly
        rise_curve = 54.0 * (t_norm ** 1.25)
        water_level = base_level + rise_curve + noise_level
        flow_rate = base_flow - 10.0 * (t_norm ** 1.1) + noise_flow
        rainfall = np.clip(4.5 + 3.0 * np.sin(np.pi * t_norm) + noise_rain, 0.0, 12.0)
        note = "Gradual water-level climb indicating early accumulation"

    elif pattern == DrainagePattern.REDUCED_FLOW:
        # Moderate head buildup paired with steady flow restriction
        s_curve = 1.0 / (1.0 + np.exp(-8.0 * (t_norm - 0.35)))
        water_level = base_level + 34.0 * s_curve + noise_level
        flow_rate = np.maximum(4.0, base_flow * (1.0 - 0.68 * s_curve) + noise_flow * 0.6)
        rainfall = np.clip(5.0 + 2.0 * t_norm + noise_rain, 0.0, 10.0)
        note = "Sustained flow rate drop relative to upstream inflow"

    elif pattern == DrainagePattern.PARTIAL_BLOCKAGE:
        # Moderate rain + growing restriction: level climbs while flow drops
        ramp = np.clip((t_norm - 0.15) / 0.85, 0.0, 1.0)
        rainfall = np.clip(6.0 + 14.0 * np.sin(np.pi * t_norm) + noise_rain, 0.0, 24.0)
        water_level = base_level + 68.0 * (ramp ** 1.15) + noise_level
        flow_rate = np.maximum(5.0, base_flow + 6.0 * np.sin(np.pi * t_norm) - 26.0 * ramp + noise_flow * 0.7)
        note = "Partial blockage: rising water level diverging from falling flow rate"

    elif pattern == DrainagePattern.SEVERE_BLOCKAGE:
        # Near-capacity surcharge and heavily choked downstream flow
        ramp = 1.0 / (1.0 + np.exp(-9.0 * (t_norm - 0.3)))
        rainfall = np.clip(10.0 + 18.0 * np.sin(np.pi * t_norm) + noise_rain, 0.0, 32.0)
        water_level = np.minimum(cap * 0.97, base_level + 114.0 * ramp + noise_level)
        flow_rate = np.maximum(1.5, base_flow * (1.0 - 0.88 * ramp) + noise_flow * 0.35)
        note = "Severe blockage: critical depth near capacity with severely choked flow"

    elif pattern == DrainagePattern.HEAVY_RAINFALL:
        # Intense storm cell; unblocked drain carries surging flow along with higher level
        storm = np.exp(-((t_norm - 0.5) ** 2) / (2 * 0.18 ** 2))
        rainfall = np.clip(4.0 + 74.0 * storm + noise_rain * 2.0, 0.0, 95.0)
        water_level = base_level + 66.0 * storm + noise_level * 1.2
        flow_rate = base_flow + 58.0 * storm + noise_flow * 1.5
        note = "Heavy rainfall load: high water level accompanied by high unobstructed flow"

    elif pattern == DrainagePattern.RAPID_WATER_RISE:
        # Flash surge beginning abruptly around 30% through the window
        surge = 1.0 / (1.0 + np.exp(-18.0 * (t_norm - 0.35)))
        rainfall = np.clip(8.0 + 48.0 * surge + noise_rain * 1.5, 0.0, 68.0)
        water_level = np.minimum(cap * 0.95, base_level + 106.0 * surge + noise_level)
        flow_rate = np.maximum(6.0, base_flow + 18.0 * surge - 20.0 * (surge ** 2) + noise_flow)
        note = "Rapid water-level increase requiring urgent early-warning alert"

    else:
        raise ValueError(f"Unsupported pattern: {pattern}")

    readings: list[SensorReading] = []
    for idx in range(steps):
        ts = t0 + timedelta(minutes=idx * interval_minutes)
        wl = round(float(np.clip(water_level[idx], 1.0, cap * 1.05)), 2)
        fl = round(float(max(0.5, flow_rate[idx])), 2)
        rf = round(float(max(0.0, rainfall[idx])), 2)
        readings.append(
            SensorReading(
                reading_id=f"{run_tag}-{drain.drain_id}-{idx:03d}",
                drain_id=drain.drain_id,
                sensor_id=drain.sensor_id,
                timestamp=ts,
                step_index=idx,
                water_level_cm=wl,
                flow_rate_lps=fl,
                rainfall_mm_hr=rf,
                fill_ratio=round(wl / cap, 4),
                pattern=pattern,
                health_state=SensorHealthState.NORMAL,
                packet_received=True,
                is_simulated=True,
                data_source="iot_simulation",
                simulation_tag="SIMULATED",
                notes=note,
            )
        )
    return readings


def readings_to_dataframe(readings: list[SensorReading]) -> pd.DataFrame:
    """Convert simulated readings into a Pandas DataFrame for AI/analytics teams."""
    if not readings:
        return pd.DataFrame(
            columns=[
                "reading_id",
                "drain_id",
                "sensor_id",
                "timestamp",
                "step_index",
                "water_level_cm",
                "flow_rate_lps",
                "rainfall_mm_hr",
                "fill_ratio",
                "pattern",
                "health_state",
                "packet_received",
                "is_simulated",
                "simulation_tag",
            ]
        )
    return pd.DataFrame([r.model_dump() for r in readings])


def _correlated_noise(
    rng: np.random.Generator, length: int, scale: float, rho: float
) -> np.ndarray:
    """Generate stationary AR(1) noise for smooth temporal continuity."""
    arr = np.zeros(length, dtype=float)
    innov_std = scale * np.sqrt(max(1e-6, 1.0 - rho ** 2))
    eps = rng.normal(0.0, innov_std, size=length)
    arr[0] = rng.normal(0.0, scale)
    for i in range(1, length):
        arr[i] = rho * arr[i - 1] + eps[i]
    return arr
