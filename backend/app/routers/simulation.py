from datetime import datetime, timezone
import random
from fastapi import APIRouter, Depends
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.database import get_db
from app.intelligence import evaluate_sensor_risk, evaluate_sensorless_risk
from app.models import Drain, RiskAssessment, SensorReading, SimulationState, WeatherSnapshot
from app.schemas import CustomScenarioRequest, SimulationScenarioRequest, SimulationStatusOut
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


@router.post("/tick")
def simulate_live_tick(db: Session = Depends(get_db)):
    """Emit a realistic new simulated telemetry tick for online IoT sensors and recompute risks."""
    now = datetime.now(timezone.utc)
    rng = random.Random()
    state = db.query(SimulationState).filter(SimulationState.id == 1).first()
    if not state:
        state = SimulationState(id=1, active_scenario="normal_baseline", rainfall_mm_hr=14.0, tick_count=1, last_tick_at=now)
        db.add(state)

    state.tick_count = (state.tick_count or 0) + 1
    state.last_tick_at = now
    rain = max(0.0, round(state.rainfall_mm_hr + rng.uniform(-2.5, 3.5), 1))
    state.rainfall_mm_hr = rain

    db.add(
        WeatherSnapshot(
            zone="CITYWIDE",
            rainfall_mm_hr=rain,
            rainfall_24h_mm=round(rain * 2.4, 1),
            forecast_intensity="extreme" if rain >= 45 else ("heavy" if rain >= 25 else ("moderate" if rain >= 10 else "light")),
            is_simulated=True,
            recorded_at=now,
        )
    )

    drains = db.query(Drain).filter(Drain.has_sensor.is_(True), Drain.sensor_online.is_(True)).all()
    emitted = 0
    for drain in drains:
        latest = (
            db.query(SensorReading)
            .filter(SensorReading.drain_id == drain.id)
            .order_by(desc(SensorReading.recorded_at), desc(SensorReading.id))
            .first()
        )
        base_lvl = latest.water_level_cm if latest else 45.0
        base_flow = latest.flow_rate_lps if latest else 18.0
        base_turb = latest.turbidity_ntu if latest else 65.0
        base_bat = latest.battery_pct if latest else 92.0

        new_lvl = round(max(8.0, min(drain.depth_cm, base_lvl + rng.uniform(-3.0, 5.5))), 1)
        new_flow = round(max(0.5, base_flow + rng.uniform(-1.5, 1.5)), 1)
        new_turb = round(max(12.0, base_turb + rng.uniform(-8.0, 12.0)), 1)

        db.add(
            SensorReading(
                drain_id=drain.id,
                water_level_cm=new_lvl,
                flow_rate_lps=new_flow,
                turbidity_ntu=new_turb,
                rainfall_mm_hr=rain,
                battery_pct=round(max(10.0, base_bat - 0.1), 1),
                is_simulated=True,
                data_source="simulated_iot",
                scenario_tag=state.active_scenario,
                recorded_at=now,
            )
        )
        emitted += 1

    db.flush()
    assessments = assess_all_drains(db)
    db.commit()
    return {
        "tick_count": state.tick_count,
        "rainfall_mm_hr": rain,
        "readings_emitted": emitted,
        "reassessed_drains": len(assessments),
        "is_simulated": True,
        "recorded_at": now.isoformat(),
    }


@router.post("/custom")
def run_custom_scenario_prediction(payload: CustomScenarioRequest, db: Session = Depends(get_db)):
    """
    Compute explainable baseline vs. simulated scenario risk percentage across drains
    using custom rainfall, duration, water-level rise, flow reduction, and blockage inputs.
    """
    drains = db.query(Drain).order_by(Drain.id.asc()).all()
    if payload.target_zone != "ALL":
        drains = [d for d in drains if d.zone == payload.target_zone]

    sev_boost = {"none": 0.0, "low": 8.0, "moderate": 18.0, "high": 28.0, "critical": 38.0}[payload.blockage_severity]
    duration_factor = min(1.35, 0.75 + (payload.duration_hrs / 12.0))

    per_location = []
    baseline_scores = []
    simulated_scores = []

    for drain in drains:
        latest_assess = (
            db.query(RiskAssessment)
            .filter(RiskAssessment.drain_id == drain.id)
            .order_by(desc(RiskAssessment.assessed_at), desc(RiskAssessment.id))
            .first()
        )
        latest_reading = (
            db.query(SensorReading)
            .filter(SensorReading.drain_id == drain.id)
            .order_by(desc(SensorReading.recorded_at), desc(SensorReading.id))
            .first()
        )

        # Unknown blind spots start with precautionary baseline 45% for scenario comparison while flagged clearly
        base_score = float(latest_assess.risk_score) if (latest_assess and latest_assess.risk_score is not None) else 45.0
        base_status = latest_assess.risk_status if latest_assess else "unknown"

        if drain.has_sensor and drain.sensor_online and latest_reading:
            sim_lvl = min(drain.depth_cm, latest_reading.water_level_cm + payload.water_level_increase_cm * duration_factor)
            sim_flow = max(0.3, latest_reading.flow_rate_lps * (1.0 - payload.flow_rate_reduction_pct / 100.0))
            sim_turb = min(500.0, latest_reading.turbidity_ntu + sev_boost * 3.5)
            sim_eval = evaluate_sensor_risk(
                readings=[
                    {
                        "water_level_cm": latest_reading.water_level_cm,
                        "flow_rate_lps": latest_reading.flow_rate_lps,
                        "turbidity_ntu": latest_reading.turbidity_ntu,
                        "rainfall_mm_hr": latest_reading.rainfall_mm_hr,
                        "is_simulated": True,
                        "recorded_at": "2026-12-12T10:00:00Z",
                    },
                    {
                        "water_level_cm": sim_lvl,
                        "flow_rate_lps": sim_flow,
                        "turbidity_ntu": sim_turb,
                        "rainfall_mm_hr": payload.rainfall_mm_hr,
                        "is_simulated": True,
                        "recorded_at": "2026-12-12T11:00:00Z",
                    },
                ],
                depth_cm=drain.depth_cm,
                warning_level_cm=drain.warning_level_cm,
                critical_level_cm=drain.critical_level_cm,
                has_sensor=True,
                sensor_online=True,
            )
            sim_score = round(min(99.0, max(base_score, float(sim_eval["score"] or base_score) + sev_boost * 0.45)), 1)
        else:
            # Sensorless / unmonitored stress projection
            rain_stress = min(32.0, (payload.rainfall_mm_hr / 55.0) * 28.0 * duration_factor)
            flow_stress = (payload.flow_rate_reduction_pct / 100.0) * 14.0
            elev_stress = 5.0 if drain.elevation_m <= 12.0 else 0.0
            sim_score = round(min(98.0, base_score + rain_stress * 0.65 + flow_stress * 0.5 + sev_boost * 0.55 + elev_stress), 1)

        sim_status = (
            "critical" if sim_score >= 78 else ("high" if sim_score >= 55 else ("moderate" if sim_score >= 32 else "low"))
        )
        pp_change = round(sim_score - base_score, 1)

        baseline_scores.append(base_score)
        simulated_scores.append(sim_score)
        per_location.append(
            {
                "drain_id": drain.id,
                "drain_name": drain.name,
                "zone": drain.zone,
                "baseline_risk_pct": round(base_score, 1),
                "simulated_risk_pct": sim_score,
                "percentage_point_change": pp_change,
                "baseline_status": base_status,
                "simulated_status": sim_status,
                "increased": pp_change > 0.5,
            }
        )

    avg_base = round(sum(baseline_scores) / max(1, len(baseline_scores)), 1)
    avg_sim = round(sum(simulated_scores) / max(1, len(simulated_scores)), 1)
    pp_delta = round(avg_sim - avg_base, 1)
    rel_delta = round((pp_delta / max(1.0, avg_base)) * 100.0, 1)
    overall_cat = (
        "critical" if avg_sim >= 78 else ("high" if avg_sim >= 55 else ("moderate" if avg_sim >= 32 else "low"))
    )

    increased_locs = sorted([p for p in per_location if p["increased"]], key=lambda x: x["simulated_risk_pct"], reverse=True)
    lang = payload.language
    _ACTION_LOCALES = {
        "en": {
            "pump": "Pre-position mobile dewatering pumps at top-scoring lowland culverts and underpasses.",
            "clear": "Dispatch rapid grate-clearing teams ahead of peak runoff to restore channel outflow capacity.",
            "scout": "Send field scouts to unmonitored (Unknown) blind-spot drains before rainfall arrives.",
            "routine": "Maintain routine preventive patrol and keep telemetry monitoring active.",
            "disclaimer": "Scenario prediction computed from heuristic hydraulic stress parameters—not actual measured sensor readings.",
        },
        "kn": {
            "pump": "ಹೆಚ್ಚಿನ ಅಪಾಯವಿರುವ ತಗ್ಗು ಪ್ರದೇಶದ ಚರಂಡಿ ಮತ್ತು ಅಂಡರ್‌ಪಾಸ್‌ಗಳಲ್ಲಿ ಮೊಬೈಲ್ ಪಂಪ್‌ಗಳನ್ನು ಸಿದ್ಧಪಡಿಸಿ.",
            "clear": "ಮಳೆ ಗರಿಷ್ಠ ಮಟ್ಟ ತಲುಪುವ ಮೊದಲು ಚರಂಡಿ ಜಾಲರಿಗಳನ್ನು ತೆರವುಗೊಳಿಸಲು ತಂಡಗಳನ್ನು ಕಳುಹಿಸಿ.",
            "scout": "ಮಳೆ ಆರಂಭವಾಗುವ ಮುನ್ನ 'Unknown' ಗುರುತಿಸಿದ ಸೆನ್ಸಾರ್ ರಹಿತ ಸ್ಥಳಗಳನ್ನು ಪರಿಶೀಲಿಸಿ.",
            "routine": "ನಿಯಮಿತ ತಪಾಸಣೆ ಮತ್ತು ಟೆಲಿಮೆಟ್ರಿ ಮೇಲ್ವಿಚಾರಣೆಯನ್ನು ಮುಂದುವರಿಸಿ.",
            "disclaimer": "ಈ ಸನ್ನಿವೇಶ ಫಲಿತಾಂಶವು ಮಾದರಿ ಒತ್ತಡ ಅಂದಾಜಾಗಿದೆ — ನೈಜ ಅಳತೆ ಮಾಡಿದ ಸೆನ್ಸಾರ್ ರೀಡಿಂಗ್ ಅಲ್ಲ.",
        },
        "hi": {
            "pump": "अधिक जोखिम वाले निचले पुलिया और अंडरपास पर मोबाइल डीवॉटरिंग पंप तैनात करें।",
            "clear": "अधिकतम अपवाह से पहले नाले की क्षमता बहाल करने के लिए सफाई दल भेजें।",
            "scout": "वर्षा से पहले 'Unknown' बिना-सेंसर वाले स्थानों का प्रत्यक्ष निरीक्षण कराएं।",
            "routine": "नियमित निवारक गश्त और टेलीमेट्री निगरानी जारी रखें।",
            "disclaimer": "यह परिदृश्य पूर्वानुमान हाइड्रोलिक तनाव पैरामीटर पर आधारित है — वास्तविक मापी गई रीडिंग नहीं।",
        },
        "te": {
            "pump": "అధిక ప్రమాదం ఉన్న లోతట్టు కల్వర్టులు మరియు అండర్‌పాస్‌ల వద్ద మొబైల్ పంపులను సిద్ధంగా ఉంచండి.",
            "clear": "వరద నీటి ప్రవాహం పెరగకముందే డ్రెయిన్ గ్రేట్లను శుభ్రం చేయడానికి బృందాలను పంపండి.",
            "scout": "వర్షం రాకముందే 'Unknown' గా గుర్తించిన సెన్సార్-రహిత ప్రదేశాలను తనిఖీ చేయండి.",
            "routine": "సాధారణ నివారణ పర్యవేక్షణను కొనసాగించండి.",
            "disclaimer": "ఈ దృశ్య అంచనా హైడ్రాలిక్ ఒత్తిడి పారామితుల ఆధారంగా లెక్కించబడింది — వాస్తవ సెన్సార్ కొలత కాదు.",
        },
        "ta": {
            "pump": "அதிக அபாயம் உள்ள தாழ்வான பாலங்கள் மற்றும் சுரங்கப்பாதைகளில் நீர் இறைக்கும் பம்புகளைத் தயாராக வைக்கவும்.",
            "clear": "மழை உச்சத்தை அடையும் முன் வடிகால் அடைப்புகளை அகற்ற குழுக்களை அனுப்பவும்.",
            "scout": "மழைக்கு முன் 'Unknown' என உள்ள சென்சார் இல்லாத இடங்களை கள ஆய்வு செய்யவும்.",
            "routine": "வழக்கமான தடுப்பு கண்காணிப்பைத் தொடரவும்.",
            "disclaimer": "இந்த சூழ்நிலை கணிப்பு மாதிரி அளவுருக்களை அடிப்படையாகக் கொண்டது — நேரடி சென்சார் அளவீடு அல்ல.",
        },
    }
    loc_txt = _ACTION_LOCALES.get(lang, _ACTION_LOCALES["en"])
    recs = []
    if avg_sim >= 70 or payload.rainfall_mm_hr >= 45:
        recs.append(loc_txt["pump"])
    if payload.blockage_severity in {"moderate", "high", "critical"} or payload.flow_rate_reduction_pct >= 40:
        recs.append(loc_txt["clear"])
    if any(p["baseline_status"] == "unknown" for p in per_location):
        recs.append(loc_txt["scout"])
    if not recs:
        recs.append(loc_txt["routine"])

    return {
        "is_scenario_prediction": True,
        "prediction_disclaimer": loc_txt["disclaimer"],
        "language": lang,
        "parameters": payload.model_dump(),
        "baseline_risk_pct": avg_base,
        "simulated_risk_pct": avg_sim,
        "percentage_point_change": pp_delta,
        "relative_change_pct": rel_delta,
        "risk_category": overall_cat,
        "per_location_comparison": per_location,
        "increased_locations": increased_locs,
        "recommended_actions": recs,
    }
