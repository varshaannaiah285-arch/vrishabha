from datetime import datetime, timedelta, timezone
import random
from sqlalchemy.orm import Session

from app.models import Drain, SensorReading, SimulationState, WeatherSnapshot
from app.services.intelligence import assess_all_drains


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


AVAILABLE_SCENARIOS = [
    {
        "id": "normal_baseline",
        "name": "Normal Baseline",
        "description": "Moderate rainfall (14 mm/hr) with early blockage at Riverside B2 and sensorless citizen report at Old Bazaar E1.",
    },
    {
        "id": "monsoon_surge",
        "name": "Heavy Monsoon Surge",
        "description": "Extreme rainfall (52 mm/hr) causing critical surcharge, spatial sensorless propagation, and blind-spot inspection alerts.",
    },
    {
        "id": "localized_plastic_clog",
        "name": "Localized Plastic & Silt Clog",
        "description": "Light rain (18 mm/hr) but Market Square Culvert A1 exhibits high water level with collapsed outflow and turbidity spike.",
    },
    {
        "id": "sensor_outage_sensorless_test",
        "name": "IoT Sensor Outage (Sensorless Fallback)",
        "description": "Simulates IoT telemetry drop on DRN-001 and DRN-002 to demonstrate sensorless fallback and missing-evidence safety.",
    },
    {
        "id": "post_maintenance_recovery",
        "name": "Post-Maintenance Recovery",
        "description": "Sensors restored online after desilting; outflow velocity normalizes and water levels drop below warning thresholds.",
    },
]

_SCENARIO_CONFIGS = {
    "normal_baseline": {
        "rainfall_mm_hr": 14.0,
        "rainfall_24h_mm": 32.5,
        "forecast_intensity": "moderate",
        "notes": "Baseline urban drainage simulation with early-stage blockage at DRN-002 and sensorless citizen report at DRN-005.",
        "online_override": True,
        "profiles": {
            "DRN-001": (48.0, 18.5, 65.0, 94.0),
            "DRN-002": (96.0, 4.8, 215.0, 86.0),
            "DRN-003": (38.0, 24.0, 42.0, 97.0),
            "DRN-004": (66.0, 13.5, 110.0, 91.0),
        },
    },
    "monsoon_surge": {
        "rainfall_mm_hr": 52.0,
        "rainfall_24h_mm": 118.0,
        "forecast_intensity": "extreme",
        "notes": "Heavy monsoon surge (52 mm/hr): multiple critical waterlogging alerts and spatial sensorless escalation.",
        "online_override": True,
        "profiles": {
            "DRN-001": (128.0, 7.2, 260.0, 91.0),
            "DRN-002": (124.0, 3.1, 310.0, 82.0),
            "DRN-003": (106.0, 21.0, 145.0, 95.0),
            "DRN-004": (118.0, 5.5, 235.0, 88.0),
        },
    },
    "localized_plastic_clog": {
        "rainfall_mm_hr": 18.0,
        "rainfall_24h_mm": 39.0,
        "forecast_intensity": "moderate",
        "notes": "Localized plastic & silt blockage at DRN-001: level rises to 122 cm while outflow drops to 2.4 L/s.",
        "online_override": True,
        "profiles": {
            "DRN-001": (122.0, 2.4, 295.0, 92.0),
            "DRN-002": (72.0, 11.0, 120.0, 85.0),
            "DRN-003": (44.0, 22.0, 55.0, 96.0),
            "DRN-004": (58.0, 16.0, 88.0, 90.0),
        },
    },
    "sensor_outage_sensorless_test": {
        "rainfall_mm_hr": 24.0,
        "rainfall_24h_mm": 54.0,
        "forecast_intensity": "heavy",
        "notes": "Simulated IoT outage on DRN-001 and DRN-002: tests automatic sensorless fallback and unknown-evidence guard.",
        "online_override": {"DRN-001": False, "DRN-002": False, "DRN-003": True, "DRN-004": True},
        "profiles": {
            "DRN-003": (74.0, 19.5, 92.0, 94.0),
            "DRN-004": (88.0, 10.2, 165.0, 87.0),
        },
    },
    "post_maintenance_recovery": {
        "rainfall_mm_hr": 10.0,
        "rainfall_24h_mm": 22.0,
        "forecast_intensity": "light",
        "notes": "Post-cleaning recovery: all sensors online, channels cleared, outflow velocities restored.",
        "online_override": True,
        "profiles": {
            "DRN-001": (30.0, 26.5, 32.0, 95.0),
            "DRN-002": (34.0, 24.0, 38.0, 89.0),
            "DRN-003": (28.0, 28.0, 29.0, 97.0),
            "DRN-004": (36.0, 22.5, 41.0, 92.0),
        },
    },
}


def apply_simulation_scenario(
    db: Session,
    scenario: str,
    advance_tick: bool = True,
    seed_history: bool = False,
) -> SimulationState:
    """Apply a named simulation scenario, emit synthetic IoT readings, and recompute all drain risks."""
    cfg = _SCENARIO_CONFIGS[scenario]
    now = utcnow()
    rng = random.Random(42 if seed_history else None)

    state = db.query(SimulationState).filter(SimulationState.id == 1).first()
    if not state:
        state = SimulationState(id=1)
        db.add(state)

    state.active_scenario = scenario
    state.rainfall_mm_hr = cfg["rainfall_mm_hr"]
    state.tick_count = (state.tick_count or 0) + (1 if advance_tick else 0)
    state.last_tick_at = now
    state.notes = cfg["notes"]

    db.add(
        WeatherSnapshot(
            zone="CITYWIDE",
            rainfall_mm_hr=cfg["rainfall_mm_hr"],
            rainfall_24h_mm=cfg["rainfall_24h_mm"],
            forecast_intensity=cfg["forecast_intensity"],
            is_simulated=True,
            recorded_at=now,
        )
    )

    drains = db.query(Drain).filter(Drain.has_sensor.is_(True)).all()
    online_override = cfg["online_override"]
    profiles = cfg["profiles"]

    for drain in drains:
        if isinstance(online_override, dict):
            drain.sensor_online = online_override.get(drain.id, True)
        else:
            drain.sensor_online = bool(online_override)

        if not drain.sensor_online:
            continue

        base_level, base_flow, base_turb, base_bat = profiles.get(drain.id, (42.0, 18.0, 60.0, 92.0))

        if seed_history:
            for step in range(4, 0, -1):
                factor = 1.0 - (step * 0.08)
                db.add(
                    SensorReading(
                        drain_id=drain.id,
                        water_level_cm=round(max(10.0, base_level * factor + rng.uniform(-2.5, 2.5)), 1),
                        flow_rate_lps=round(max(0.5, base_flow * (1.0 + step * 0.05) + rng.uniform(-1.0, 1.0)), 1),
                        turbidity_ntu=round(max(15.0, base_turb * factor + rng.uniform(-6.0, 6.0)), 1),
                        rainfall_mm_hr=round(max(0.0, cfg["rainfall_mm_hr"] * (0.85 + 0.03 * (4 - step))), 1),
                        battery_pct=round(min(100.0, base_bat + step * 0.2), 1),
                        is_simulated=True,
                        data_source="simulated_iot",
                        scenario_tag=scenario,
                        recorded_at=now - timedelta(minutes=step * 15),
                    )
                )

        jitter_lvl = 0.0 if seed_history else rng.uniform(-2.0, 2.0)
        jitter_flow = 0.0 if seed_history else rng.uniform(-0.6, 0.6)
        db.add(
            SensorReading(
                drain_id=drain.id,
                water_level_cm=round(max(5.0, min(drain.depth_cm, base_level + jitter_lvl)), 1),
                flow_rate_lps=round(max(0.4, base_flow + jitter_flow), 1),
                turbidity_ntu=round(max(10.0, base_turb), 1),
                rainfall_mm_hr=cfg["rainfall_mm_hr"],
                battery_pct=base_bat,
                is_simulated=True,
                data_source="simulated_iot",
                scenario_tag=scenario,
                recorded_at=now,
            )
        )

    db.flush()
    assess_all_drains(db)
    db.flush()
    return state
