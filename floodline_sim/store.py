"""Backend storage repository for simulated readings, events, incidents, and maintenance tasks."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from .maintenance import MaintenanceWorkflowManager
from .schemas import (
    ScenarioRunResult,
    SensorReading,
    SensorlessIncidentResult,
    SimulationEvent,
)


class SimulationBackendStore:
    """In-memory + optional JSON-persisted store acting as the backend contract store."""

    def __init__(self, persist_path: Optional[Path] = None) -> None:
        self.persist_path = persist_path
        self.scenario_runs: dict[str, ScenarioRunResult] = {}
        self.readings: list[SensorReading] = []
        self.events: list[SimulationEvent] = []
        self.sensorless_incidents: list[SensorlessIncidentResult] = []
        self.maintenance = MaintenanceWorkflowManager()

    def save_scenario_run(self, result: ScenarioRunResult) -> None:
        """Persist a scenario run's readings, events, and sensorless incidents."""
        self.scenario_runs[result.scenario_run_id] = result
        self.readings.extend(result.readings)
        self.events.extend(result.events)
        self.sensorless_incidents.extend(result.sensorless_incidents)
        self._flush_if_configured()

    def save_sensorless_incident(self, incident: SensorlessIncidentResult) -> None:
        self.sensorless_incidents.append(incident)
        self._flush_if_configured()

    def get_readings(
        self,
        drain_id: Optional[str] = None,
        limit: int = 200,
    ) -> list[SensorReading]:
        items = self.readings
        if drain_id:
            items = [r for r in items if r.drain_id == drain_id]
        return items[-limit:]

    def get_events(
        self,
        drain_id: Optional[str] = None,
        limit: int = 100,
    ) -> list[SimulationEvent]:
        items = self.events
        if drain_id:
            items = [e for e in items if e.drain_id == drain_id]
        return items[-limit:]

    def clear(self) -> None:
        self.scenario_runs.clear()
        self.readings.clear()
        self.events.clear()
        self.sensorless_incidents.clear()
        self.maintenance = MaintenanceWorkflowManager()
        self._flush_if_configured()

    def _flush_if_configured(self) -> None:
        if not self.persist_path:
            return
        self.persist_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "scenario_run_ids": list(self.scenario_runs.keys()),
            "reading_count": len(self.readings),
            "event_count": len(self.events),
            "sensorless_incident_count": len(self.sensorless_incidents),
            "events": [e.model_dump(mode="json") for e in self.events[-200:]],
            "sensorless_incidents": [i.model_dump(mode="json") for i in self.sensorless_incidents[-100:]],
        }
        self.persist_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
