"""Generate repeatable sample outputs for all FLOODLINE scenarios and maintenance workflow."""

from __future__ import annotations

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from floodline_sim.maintenance import MaintenanceWorkflowManager
from floodline_sim.scenario_engine import run_scenario
from floodline_sim.schemas import (
    DrainagePattern,
    ScenarioType,
    SensorHealthState,
    TriggerScenarioRequest,
)
from floodline_sim.sensor_simulator import get_drain_location, simulate_sensor_series


def main() -> None:
    out_dir = ROOT / "sample_outputs"
    out_dir.mkdir(parents=True, exist_ok=True)

    summary_rows: list[dict] = []

    for scenario in ScenarioType:
        req = TriggerScenarioRequest(
            scenario=scenario,
            drain_id="DRAIN-SL1" if scenario == ScenarioType.SENSORLESS_CITIZEN_REPORT else "DRAIN-A1",
            steps=16,
            interval_minutes=5,
            seed=42,
            fault_mode=SensorHealthState.STUCK if scenario == ScenarioType.SENSOR_FAILURE else None,
        )
        result = run_scenario(req)
        file_path = out_dir / f"scenario_{scenario.value}.json"
        file_path.write_text(result.model_dump_json(indent=2), encoding="utf-8")

        summary_rows.append(
            {
                "scenario": scenario.value,
                "run_id": result.scenario_run_id,
                "readings_count": len(result.readings),
                "events": [e.classification.value for e in result.events],
                "sensor_faults": result.summary_stats.get("sensor_faults_detected", 0),
                "sensorless_incidents": result.summary_stats.get("sensorless_incidents", 0),
                "output_file": str(file_path.relative_to(ROOT)),
            }
        )

    # Maintenance workflow sample output
    mgr = MaintenanceWorkflowManager()
    task = mgr.create_task(
        drain_id="DRAIN-A1",
        has_sensor=True,
        sensor_id="SENS-A1-01",
        before_photo_uri="uploads/mnt/drain-a1-before.jpg",
        task_id="MNT-DEMO-001",
    )
    mgr.assign_task(task.task_id, "crew-north-01")
    mgr.start_task(task.task_id)
    mgr.upload_after_photo(task.task_id, "uploads/mnt/drain-a1-after.jpg")
    drain = get_drain_location("DRAIN-A1")
    mgr.attach_sensor_snapshots(
        task.task_id,
        before_readings=simulate_sensor_series(drain, DrainagePattern.PARTIAL_BLOCKAGE, steps=6, seed=1),
        after_readings=simulate_sensor_series(drain, DrainagePattern.NORMAL, steps=6, seed=2),
    )
    mgr.submit_for_verification(task.task_id)
    verified = mgr.review_and_decide(
        task.task_id,
        reviewer_id="inspector-04",
        approved=True,
        comments="After-cleaning photo and telemetry confirm normal flow restored.",
    )
    mnt_path = out_dir / "maintenance_workflow_sample.json"
    mnt_path.write_text(verified.model_dump_json(indent=2), encoding="utf-8")

    index_path = out_dir / "summary.json"
    index_path.write_text(
        json.dumps({"scenarios": summary_rows, "maintenance_sample": str(mnt_path.relative_to(ROOT))}, indent=2),
        encoding="utf-8",
    )
    print(f"Generated {len(summary_rows)} scenario sample files + maintenance sample in {out_dir}")


if __name__ == "__main__":
    main()
