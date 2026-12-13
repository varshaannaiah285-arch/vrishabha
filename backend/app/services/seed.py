from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session

from app.models import (
    CitizenReport,
    Drain,
    MaintenanceTask,
    SimulationState,
    User,
    WeatherSnapshot,
)
from app.services.auth import hash_password


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


DEMO_DRAINS = [
    {
        "id": "DRN-001",
        "name": "Demo: Market Square Culvert A1",
        "zone": "Central Market",
        "latitude": 12.9718,
        "longitude": 77.5946,
        "drain_type": "box_culvert",
        "depth_cm": 160.0,
        "warning_level_cm": 95.0,
        "critical_level_cm": 130.0,
        "has_sensor": True,
        "sensor_id": "SIM-IOT-001",
        "sensor_online": True,
        "is_demo_location": True,
        "historical_incidents": 4,
        "elevation_m": 12.2,
        "population_impact_score": 88.0,
        "critical_infra_note": "High pedestrian density & central produce market",
        "days_since_clean": 38,
    },
    {
        "id": "DRN-002",
        "name": "Demo: Riverside Underpass Grate B2",
        "zone": "Riverside Lowland",
        "latitude": 12.9652,
        "longitude": 77.6010,
        "drain_type": "storm_grate",
        "depth_cm": 140.0,
        "warning_level_cm": 85.0,
        "critical_level_cm": 115.0,
        "has_sensor": True,
        "sensor_id": "SIM-IOT-002",
        "sensor_online": True,
        "is_demo_location": True,
        "historical_incidents": 5,
        "elevation_m": 9.8,
        "population_impact_score": 92.0,
        "critical_infra_note": "Arterial road underpass & emergency ambulance route",
        "days_since_clean": 46,
    },
    {
        "id": "DRN-003",
        "name": "Demo: Metro Junction Chamber C1",
        "zone": "Transit Hub",
        "latitude": 12.9765,
        "longitude": 77.5902,
        "drain_type": "junction_chamber",
        "depth_cm": 180.0,
        "warning_level_cm": 110.0,
        "critical_level_cm": 150.0,
        "has_sensor": True,
        "sensor_id": "SIM-IOT-003",
        "sensor_online": True,
        "is_demo_location": True,
        "historical_incidents": 2,
        "elevation_m": 14.5,
        "population_impact_score": 95.0,
        "critical_infra_note": "Metro station entrance & bus interchange",
        "days_since_clean": 18,
    },
    {
        "id": "DRN-004",
        "name": "Demo: East Industrial Open Channel D4",
        "zone": "East Industrial",
        "latitude": 12.9684,
        "longitude": 77.6140,
        "drain_type": "open_channel",
        "depth_cm": 150.0,
        "warning_level_cm": 90.0,
        "critical_level_cm": 125.0,
        "has_sensor": True,
        "sensor_id": "SIM-IOT-004",
        "sensor_online": True,
        "is_demo_location": True,
        "historical_incidents": 3,
        "elevation_m": 11.4,
        "population_impact_score": 68.0,
        "critical_infra_note": "Substation perimeter & logistics corridor",
        "days_since_clean": 29,
    },
    {
        "id": "DRN-005",
        "name": "Demo: Old Bazaar Narrow Grate E1 (Sensorless)",
        "zone": "Central Market",
        "latitude": 12.9735,
        "longitude": 77.5972,
        "drain_type": "storm_grate",
        "depth_cm": 120.0,
        "warning_level_cm": 75.0,
        "critical_level_cm": 100.0,
        "has_sensor": False,
        "sensor_id": None,
        "sensor_online": False,
        "is_demo_location": True,
        "historical_incidents": 4,
        "elevation_m": 12.0,
        "population_impact_score": 84.0,
        "critical_infra_note": "Crowded market alley & primary clinic access",
        "days_since_clean": 52,
    },
    {
        "id": "DRN-006",
        "name": "Demo: Canal Road Feeder Inlet F3 (Sensorless)",
        "zone": "Riverside Lowland",
        "latitude": 12.9630,
        "longitude": 77.6042,
        "drain_type": "storm_grate",
        "depth_cm": 135.0,
        "warning_level_cm": 80.0,
        "critical_level_cm": 110.0,
        "has_sensor": False,
        "sensor_id": None,
        "sensor_online": False,
        "is_demo_location": True,
        "historical_incidents": 3,
        "elevation_m": 10.1,
        "population_impact_score": 74.0,
        "critical_infra_note": "Lowland residential cluster",
        "days_since_clean": 33,
    },
    {
        "id": "DRN-007",
        "name": "Demo: South School Crossing Drain G2 (Sensorless)",
        "zone": "Transit Hub",
        "latitude": 12.9781,
        "longitude": 77.5928,
        "drain_type": "storm_grate",
        "depth_cm": 130.0,
        "warning_level_cm": 80.0,
        "critical_level_cm": 108.0,
        "has_sensor": False,
        "sensor_id": None,
        "sensor_online": False,
        "is_demo_location": True,
        "historical_incidents": 1,
        "elevation_m": 15.8,
        "population_impact_score": 82.0,
        "critical_infra_note": "Public school pedestrian crossing",
        "days_since_clean": 24,
    },
    {
        "id": "DRN-008",
        "name": "Demo: North Residential Park Inlet H1 (Unmonitored Blind Spot)",
        "zone": "North Residential",
        "latitude": 12.9910,
        "longitude": 77.5810,
        "drain_type": "storm_grate",
        "depth_cm": 140.0,
        "warning_level_cm": 85.0,
        "critical_level_cm": 115.0,
        "has_sensor": False,
        "sensor_id": None,
        "sensor_online": False,
        "is_demo_location": True,
        "historical_incidents": 0,
        "elevation_m": 18.2,
        "population_impact_score": 45.0,
        "critical_infra_note": "Neighborhood park perimeter",
        "days_since_clean": 40,
    },
]


def seed_default_user(db: Session) -> None:
    """Ensure demo operator and administrator accounts exist for hackathon testing."""
    demo_accounts = [
        ("Aarav Nair (Demo Operator)", "operator@vrishabha.city", "Vrishabha@2026", "Monitoring Operator"),
        ("Vikram Menon (System Admin)", "admin@vrishabha.city", "Admin@2026", "Administrator"),
        ("Ananya Rao (Demo Citizen)", "citizen@vrishabha.city", "Citizen@2026", "Citizen"),
    ]
    created = False
    for full_name, email, pw, role in demo_accounts:
        if db.query(User).filter(User.email == email).first() is None:
            db.add(
                User(
                    full_name=full_name,
                    email=email,
                    password_hash=hash_password(pw),
                    role=role,
                    is_active=True,
                    created_at=utcnow(),
                )
            )
            created = True
    if created:
        db.commit()


def seed_initial_data(db: Session) -> None:
    """Populate realistic demonstration locations, reports, tasks, and initial simulation state if DB is empty."""
    seed_default_user(db)
    if db.query(Drain).count() > 0:
        return

    now = utcnow()
    for item in DEMO_DRAINS:
        days_clean = item["days_since_clean"]
        db.add(
            Drain(
                id=item["id"],
                name=item["name"],
                zone=item["zone"],
                latitude=item["latitude"],
                longitude=item["longitude"],
                drain_type=item["drain_type"],
                depth_cm=item["depth_cm"],
                warning_level_cm=item["warning_level_cm"],
                critical_level_cm=item["critical_level_cm"],
                has_sensor=item["has_sensor"],
                sensor_id=item["sensor_id"],
                sensor_online=item["sensor_online"],
                is_demo_location=item["is_demo_location"],
                historical_incidents=item["historical_incidents"],
                elevation_m=item["elevation_m"],
                population_impact_score=item["population_impact_score"],
                critical_infra_note=item["critical_infra_note"],
                last_cleaned_at=now - timedelta(days=days_clean),
                created_at=now,
                updated_at=now,
            )
        )

    db.add(
        WeatherSnapshot(
            zone="CITYWIDE",
            rainfall_mm_hr=14.0,
            rainfall_24h_mm=32.5,
            forecast_intensity="moderate",
            is_simulated=True,
            recorded_at=now,
        )
    )

    db.add(
        SimulationState(
            id=1,
            active_scenario="normal_baseline",
            rainfall_mm_hr=14.0,
            tick_count=1,
            is_running=False,
            last_tick_at=now,
            notes="Baseline urban drainage simulation with one localized sensor clog and one sensorless citizen report.",
        )
    )

    # Seed realistic citizen reports on sensorless and hybrid drains (leaving DRN-007 & DRN-008 without reports!)
    db.add_all(
        [
            CitizenReport(
                drain_id="DRN-005",
                reporter_name="Meera K. (Demo)",
                location_text="Old Bazaar Lane near Vegetable Stalls",
                latitude=12.9736,
                longitude=77.5971,
                issue_type="visible_trash_clog",
                severity_reported="high",
                description="Plastic bags and vegetable market waste packed over storm grate; water beginning to pool on curb.",
                photo_url=None,
                status="open",
                is_demo_data=True,
                created_at=now - timedelta(minutes=35),
            ),
            CitizenReport(
                drain_id="DRN-002",
                reporter_name="Arjun R. (Demo)",
                location_text="Riverside Underpass East Ramp",
                latitude=12.9651,
                longitude=77.6012,
                issue_type="surface_waterlogging",
                severity_reported="high",
                description="Ankle-deep water accumulating at underpass low point even though rain is moderate.",
                photo_url=None,
                status="open",
                is_demo_data=True,
                created_at=now - timedelta(minutes=20),
            ),
        ]
    )

    # Seed one completed task with before/after evidence + one pending task
    db.add_all(
        [
            MaintenanceTask(
                drain_id="DRN-003",
                title="Routine Silt Trap Inspection & Grate Clear",
                description="Pre-monsoon silt trap clearing at Metro Junction Chamber C1.",
                priority_score_at_creation=48,
                status="verified",
                assigned_team="Crew Bravo",
                before_notes="Before cleaning: 62 cm standing water with moderate leaf/silt accumulation on primary screen.",
                before_photo_url=None,
                before_water_level_cm=62.0,
                after_notes="After cleaning: Removed ~18 kg silt and plastic debris. Flow restored from 6.5 L/s to 21.0 L/s.",
                after_photo_url=None,
                after_water_level_cm=24.0,
                created_at=now - timedelta(days=2),
                updated_at=now - timedelta(days=1),
                completed_at=now - timedelta(days=1),
            ),
            MaintenanceTask(
                drain_id="DRN-005",
                title="Clear Old Bazaar Grate Debris",
                description="Citizen-reported plastic waste blockage on sensorless storm grate DRN-005.",
                priority_score_at_creation=74,
                status="pending",
                assigned_team="Crew Alpha",
                before_notes="Reported by citizen: visible plastic/organic clog causing curb pooling.",
                before_water_level_cm=None,
                created_at=now - timedelta(minutes=25),
                updated_at=now - timedelta(minutes=25),
            ),
        ]
    )

    db.flush()

    # Generate initial historical + current simulated readings via simulation engine
    from app.simulation.engine import apply_simulation_scenario

    apply_simulation_scenario(db, scenario="normal_baseline", advance_tick=False, seed_history=True)
    db.commit()
