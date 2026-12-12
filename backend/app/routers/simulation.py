from datetime import datetime, timezone
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import SimulationState
from app.schemas import SimulationScenarioRequest, SimulationStatusOut
from app.services.intelligence import assess_all_drains
from app.services.serializers import serialize_assessment
from app.simulation import AVAILABLE_SCENARIOS, apply_simulation_scenario

router = APIRouter(prefix="/api/simulation", tags=["Simulation"])


@router.get("/status", response_model=SimulationStatusOut)
def get_simulation_status(db: Session = Depends(get_db)):
    state = db.query(SimulationState).filter(SimulationState.id == 1).first()
    if not state:
        state = SimulationState(
            id=1,
            active_scenario="normal_baseline",
            rainfall_mm_hr=14.0,
            tick_count=1,
            is_running=False,
            last_tick_at=datetime.now(timezone.utc),
            notes="Baseline simulation state.",
        )
        db.add(state)
        db.commit()
        db.refresh(state)

    return SimulationStatusOut(
        active_scenario=state.active_scenario,
        rainfall_mm_hr=state.rainfall_mm_hr,
        tick_count=state.tick_count,
        is_running=state.is_running,
        last_tick_at=state.last_tick_at,
        notes=state.notes,
        is_simulated=True,
        available_scenarios=AVAILABLE_SCENARIOS,
    )


@router.post("/scenario")
def trigger_simulation_scenario(payload: SimulationScenarioRequest, db: Session = Depends(get_db)):
    state = apply_simulation_scenario(
        db,
        scenario=payload.scenario,
        advance_tick=payload.advance_tick,
        seed_history=False,
    )
    assessments = assess_all_drains(db)
    db.commit()
    db.refresh(state)

    return {
        "simulation": SimulationStatusOut(
            active_scenario=state.active_scenario,
            rainfall_mm_hr=state.rainfall_mm_hr,
            tick_count=state.tick_count,
            is_running=state.is_running,
            last_tick_at=state.last_tick_at,
            notes=state.notes,
            is_simulated=True,
            available_scenarios=AVAILABLE_SCENARIOS,
        ).model_dump(),
        "reassessed_drains": len(assessments),
        "assessments": [serialize_assessment(a).model_dump() for a in assessments],
    }
