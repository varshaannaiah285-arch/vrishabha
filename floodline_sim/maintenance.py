"""Before-and-after maintenance workflow state machine for FLOODLINE.

Supports:
1. Capture/upload before-cleaning photo.
2. Create or receive a maintenance task ID.
3. Mark the task as In Progress (supports Pending -> Assigned -> In Progress).
4. Upload an after-cleaning photo (never auto-verifies!).
5. Attach available before-and-after sensor readings ONLY when sensors exist.
6. Submit evidence for verification (Awaiting Verification).
7. Require intelligence assessment + authorized human reviewer decision to reach
   Verified or Rejected.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional
import uuid

from .schemas import (
    IntelligenceAssessment,
    HumanReviewDecision,
    MaintenancePhotoEvidence,
    MaintenanceState,
    MaintenanceTask,
    SensorReading,
    SensorSnapshotSummary,
)


ALLOWED_TRANSITIONS: dict[MaintenanceState, set[MaintenanceState]] = {
    MaintenanceState.PENDING: {MaintenanceState.ASSIGNED, MaintenanceState.IN_PROGRESS},
    MaintenanceState.ASSIGNED: {MaintenanceState.IN_PROGRESS},
    MaintenanceState.IN_PROGRESS: {MaintenanceState.AWAITING_VERIFICATION},
    MaintenanceState.AWAITING_VERIFICATION: {
        MaintenanceState.VERIFIED,
        MaintenanceState.REJECTED,
    },
    MaintenanceState.VERIFIED: set(),
    MaintenanceState.REJECTED: {MaintenanceState.IN_PROGRESS},
}


class MaintenanceWorkflowError(ValueError):
    """Raised on invalid maintenance state transition or missing required evidence."""


class MaintenanceWorkflowManager:
    """Manages before-and-after maintenance tasks and enforces verification rules."""

    def __init__(self) -> None:
        self._tasks: dict[str, MaintenanceTask] = {}

    def create_task(
        self,
        drain_id: str,
        has_sensor: bool = True,
        sensor_id: Optional[str] = None,
        before_photo_uri: Optional[str] = None,
        uploaded_by: str = "field-crew-01",
        caption: Optional[str] = "Before cleaning condition",
        notes: Optional[str] = None,
        task_id: Optional[str] = None,
        now: Optional[datetime] = None,
    ) -> MaintenanceTask:
        """Create a maintenance task in Pending state with optional before photo."""
        ts = now or datetime.now(timezone.utc)
        resolved_id = task_id or f"MNT-{uuid.uuid4().hex[:8].upper()}"
        if resolved_id in self._tasks:
            raise MaintenanceWorkflowError(f"Maintenance task '{resolved_id}' already exists.")

        if has_sensor and not sensor_id:
            sensor_id = f"SENS-{drain_id}"
        if not has_sensor:
            sensor_id = None

        before_photo = (
            MaintenancePhotoEvidence(
                photo_uri=before_photo_uri,
                captured_at=ts,
                caption=caption,
                uploaded_by=uploaded_by,
            )
            if before_photo_uri
            else None
        )

        task = MaintenanceTask(
            task_id=resolved_id,
            drain_id=drain_id,
            has_sensor=has_sensor,
            sensor_id=sensor_id,
            state=MaintenanceState.PENDING,
            created_at=ts,
            updated_at=ts,
            before_photo=before_photo,
            notes=notes,
            state_history=[
                {
                    "from_state": None,
                    "to_state": MaintenanceState.PENDING.value,
                    "timestamp": ts.isoformat(),
                    "note": "Task created",
                }
            ],
        )
        self._tasks[resolved_id] = task
        return task

    def get_task(self, task_id: str) -> MaintenanceTask:
        if task_id not in self._tasks:
            raise KeyError(f"Maintenance task '{task_id}' not found.")
        return self._tasks[task_id]

    def list_tasks(self) -> list[MaintenanceTask]:
        return list(self._tasks.values())

    def upload_before_photo(
        self,
        task_id: str,
        photo_uri: str,
        uploaded_by: str = "field-crew-01",
        caption: Optional[str] = "Before cleaning condition",
        now: Optional[datetime] = None,
    ) -> MaintenanceTask:
        task = self.get_task(task_id)
        ts = now or datetime.now(timezone.utc)
        task.before_photo = MaintenancePhotoEvidence(
            photo_uri=photo_uri,
            captured_at=ts,
            caption=caption,
            uploaded_by=uploaded_by,
        )
        task.updated_at = ts
        return task

    def assign_task(
        self,
        task_id: str,
        assigned_to: str,
        now: Optional[datetime] = None,
    ) -> MaintenanceTask:
        task = self.get_task(task_id)
        self._transition(task, MaintenanceState.ASSIGNED, f"Assigned to {assigned_to}", now)
        task.assigned_to = assigned_to
        return task

    def start_task(
        self,
        task_id: str,
        now: Optional[datetime] = None,
    ) -> MaintenanceTask:
        """Mark task as In Progress (valid from Pending, Assigned, or Rejected)."""
        task = self.get_task(task_id)
        self._transition(task, MaintenanceState.IN_PROGRESS, "Work started by maintenance crew", now)
        return task

    def upload_after_photo(
        self,
        task_id: str,
        after_photo_uri: str,
        uploaded_by: str = "field-crew-01",
        caption: Optional[str] = "After cleaning condition",
        now: Optional[datetime] = None,
    ) -> MaintenanceTask:
        """Attach after-cleaning photo. Explicitly does NOT auto-mark Verified."""
        task = self.get_task(task_id)
        if task.state not in {MaintenanceState.IN_PROGRESS, MaintenanceState.AWAITING_VERIFICATION}:
            raise MaintenanceWorkflowError(
                f"Cannot upload after-cleaning photo while task is in state '{task.state.value}'. "
                "Mark task as 'In Progress' first."
            )
        ts = now or datetime.now(timezone.utc)
        task.after_photo = MaintenancePhotoEvidence(
            photo_uri=after_photo_uri,
            captured_at=ts,
            caption=caption,
            uploaded_by=uploaded_by,
        )
        task.updated_at = ts
        # Explicitly keep state as In Progress (never auto-verify!)
        return task

    def attach_sensor_snapshots(
        self,
        task_id: str,
        before_readings: Optional[list[SensorReading]] = None,
        after_readings: Optional[list[SensorReading]] = None,
        now: Optional[datetime] = None,
    ) -> MaintenanceTask:
        """Attach before/after sensor snapshots ONLY if the drain has a physical sensor."""
        task = self.get_task(task_id)
        if not task.has_sensor or not task.sensor_id:
            if before_readings or after_readings:
                raise MaintenanceWorkflowError(
                    f"Drain '{task.drain_id}' is sensorless; cannot attach fabricated sensor readings."
                )
            task.before_sensor_snapshot = None
            task.after_sensor_snapshot = None
            task.updated_at = now or datetime.now(timezone.utc)
            return task

        if before_readings is not None:
            task.before_sensor_snapshot = _summarize_readings(task.sensor_id, before_readings)
        if after_readings is not None:
            task.after_sensor_snapshot = _summarize_readings(task.sensor_id, after_readings)
        task.updated_at = now or datetime.now(timezone.utc)
        return task

    def submit_for_verification(
        self,
        task_id: str,
        now: Optional[datetime] = None,
    ) -> MaintenanceTask:
        """Move task to Awaiting Verification once before and after photos are present."""
        task = self.get_task(task_id)
        if not task.before_photo:
            raise MaintenanceWorkflowError("Before-cleaning photo is required before submitting for verification.")
        if not task.after_photo:
            raise MaintenanceWorkflowError("After-cleaning photo is required before submitting for verification.")

        self._transition(
            task,
            MaintenanceState.AWAITING_VERIFICATION,
            "Before/after evidence submitted for intelligence + human verification",
            now,
        )
        return task

    def review_and_decide(
        self,
        task_id: str,
        reviewer_id: str,
        approved: bool,
        comments: str,
        reviewer_role: str = "municipal_inspector",
        visual_clearance_score: float = 0.92,
        intelligence_notes: str = "Debris cleared and drainage path visually unobstructed.",
        now: Optional[datetime] = None,
    ) -> MaintenanceTask:
        """Run intelligence assessment + authorized human review to move to Verified or Rejected."""
        task = self.get_task(task_id)
        if task.state != MaintenanceState.AWAITING_VERIFICATION:
            raise MaintenanceWorkflowError(
                f"Task '{task_id}' must be in 'Awaiting Verification' before review "
                f"(current state: '{task.state.value}')."
            )
        if not reviewer_id.strip():
            raise MaintenanceWorkflowError("Authorized human reviewer_id is required.")

        ts = now or datetime.now(timezone.utc)
        hydraulic_score = _compute_hydraulic_recovery_score(task)
        recommendation = "approve" if (approved and visual_clearance_score >= 0.70) else "reject"
        if approved and hydraulic_score is not None and hydraulic_score < 0.35:
            recommendation = "needs_reinspection"

        task.intelligence_assessment = IntelligenceAssessment(
            assessed_at=ts,
            visual_clearance_score=visual_clearance_score,
            hydraulic_recovery_score=hydraulic_score,
            recommendation=recommendation,
            notes=intelligence_notes,
        )
        task.human_review = HumanReviewDecision(
            reviewer_id=reviewer_id,
            reviewer_role=reviewer_role,
            approved=approved,
            reviewed_at=ts,
            comments=comments,
        )

        target_state = MaintenanceState.VERIFIED if approved else MaintenanceState.REJECTED
        self._transition(
            task,
            target_state,
            f"Reviewed by {reviewer_id} ({reviewer_role}): {'approved' if approved else 'rejected'}",
            ts,
        )
        return task

    def _transition(
        self,
        task: MaintenanceTask,
        target: MaintenanceState,
        note: str,
        now: Optional[datetime] = None,
    ) -> None:
        allowed = ALLOWED_TRANSITIONS.get(task.state, set())
        if target not in allowed:
            raise MaintenanceWorkflowError(
                f"Invalid maintenance state transition: '{task.state.value}' -> '{target.value}'."
            )
        ts = now or datetime.now(timezone.utc)
        prev = task.state
        task.state = target
        task.updated_at = ts
        task.state_history.append(
            {
                "from_state": prev.value,
                "to_state": target.value,
                "timestamp": ts.isoformat(),
                "note": note,
            }
        )


def _summarize_readings(sensor_id: str, readings: list[SensorReading]) -> SensorSnapshotSummary:
    valid_levels = [r.water_level_cm for r in readings if r.water_level_cm is not None]
    valid_flows = [r.flow_rate_lps for r in readings if r.flow_rate_lps is not None]
    return SensorSnapshotSummary(
        sensor_id=sensor_id,
        reading_count=len(readings),
        avg_water_level_cm=round(sum(valid_levels) / len(valid_levels), 2) if valid_levels else None,
        avg_flow_rate_lps=round(sum(valid_flows) / len(valid_flows), 2) if valid_flows else None,
        max_water_level_cm=round(max(valid_levels), 2) if valid_levels else None,
        min_flow_rate_lps=round(min(valid_flows), 2) if valid_flows else None,
        readings=readings,
    )


def _compute_hydraulic_recovery_score(task: MaintenanceTask) -> Optional[float]:
    if not task.has_sensor:
        return None
    before = task.before_sensor_snapshot
    after = task.after_sensor_snapshot
    if not before or not after:
        return None
    if (
        before.avg_water_level_cm is None
        or after.avg_water_level_cm is None
        or before.avg_flow_rate_lps is None
        or after.avg_flow_rate_lps is None
    ):
        return None

    level_drop = max(0.0, before.avg_water_level_cm - after.avg_water_level_cm)
    level_norm = min(1.0, level_drop / max(10.0, before.avg_water_level_cm))
    flow_gain = max(0.0, after.avg_flow_rate_lps - before.avg_flow_rate_lps)
    flow_norm = min(1.0, flow_gain / max(10.0, after.avg_flow_rate_lps))
    return round(0.5 * level_norm + 0.5 * flow_norm, 3)
