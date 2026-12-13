from __future__ import annotations

import json
import os
import re
from typing import Any
import httpx
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.models import (
    Alert,
    CitizenReport,
    Drain,
    MaintenanceTask,
    RiskAssessment,
    SensorReading,
    User,
    WeatherSnapshot,
)

SUPPORTED_LANGUAGES = {
    "en": {"name": "English", "speech_locale": "en-IN"},
    "kn": {"name": "ಕನ್ನಡ (Kannada)", "speech_locale": "kn-IN"},
    "hi": {"name": "हिन्दी (Hindi)", "speech_locale": "hi-IN"},
    "te": {"name": "తెలుగు (Telugu)", "speech_locale": "te-IN"},
    "ta": {"name": "தமிழ் (Tamil)", "speech_locale": "ta-IN"},
}

_INTENT_KEYWORDS = {
    "scenario": [
        "scenario", "simulation", "simulated", "baseline", "changed", "continue", "what if",
        "ಸನ್ನಿವೇಶ", "ಸಿಮ್ಯುಲೇಶನ್", "परिदृश्य", "सिमुलेशन", "దృశ్యం", "సిమ్యులేషన్", "சூழ்நிலை", "சிமுலேஷன்",
    ],
    "report_ctx": [
        "my report", "this report", "selected report", "report status", "report number", "been saved",
        "acknowledged my report", "have you recorded", "what was recorded", "citizen report",
        "ನನ್ನ ವರದಿ", "ಈ ವರದಿ", "ವರದಿ ಸ್ಥಿತಿ", "ವರದಿ ಸಂಖ್ಯೆ", "ಉಳಿಸಲಾಗಿದೆಯೇ", "ದಾಖಲಿಸಿದ್ದೀರಿ",
        "मेरी रिपोर्ट", "यह रिपोर्ट", "रिपोर्ट स्थिति", "रिपोर्ट नंबर", "दर्ज किया", "सेव हुई",
        "నా నివేదిక", "ఈ నివేదిక", "నివేదిక స్థితి", "నివేదిక సంఖ్య", "సేవ్ అయిందా", "నమోదు",
        "என் புகார்", "இந்த புகார்", "புகார் நிலை", "புகார் எண்", "சேமிக்கப்பட்டதா", "பதிவு",
    ],
    "risk_meaning": [
        "what does this risk", "risk percentage mean", "percentage mean",
        "ಶೇಕಡಾವಾರು ಅರ್ಥ", "अर्थ क्या है", "ప్రమాద శాతం అంటే", "சதவீதம் என்றால்",
    ],
    "alert_ctx": [
        "this alert", "selected alert", "alert significance",
        "ಈ ಎಚ್ಚರಿಕೆ", "यह अलर्ट", "ఈ అలర్ట్", "இந்த எச்சரிக்கை",
    ],
    "high_risk": [
        "high", "critical", "flood", "danger", "risk",
        "ಹೆಚ್ಚು", "ಪ್ರವಾಹ", "ಅಪಾಯ", "अधिक", "बाढ़", "खतरा", "ఎక్కువ", "వరద", "ప్రమాదం", "அதிக", "வெள்ளம்", "ஆபத்து",
    ],
    "blockage": [
        "block", "clog", "jam", "debris", "plastic", "silt",
        "ತಡೆ", "ಕಸ", "अवरोध", "जाम", "कचरा", "అడ్డంకి", "చెత్త", "அடைப்பு", "குப்பை",
    ],
    "why_risk": [
        "why", "reason", "cause", "explain", "this drain", "this location", "selected",
        "ಏಕೆ", "ಕಾರಣ", "ವಿವರಿಸಿ", "क्यों", "कारण", "समझाएं", "ఎందుకు", "కారణం", "వివరించండి", "ஏன்", "காரணம்", "விளக்குக",
    ],
    "maintenance": [
        "clean", "maint", "repair", "crew", "priority", "first", "what should", "do first",
        "ಸ್ವಚ್ಛ", "ನಿರ್ವಹಣೆ", "ಮೊದಲು", "ಏನು ಮಾಡಬೇಕು", "सफाई", "मरम्मत", "पहले", "क्या करना", "శుభ్రం", "నిర్వహణ", "ముందుగా", "ఏమి చేయాలి", "சுத்தம்", "பராமரிப்பு", "முதலில்", "என்ன செய்ய",
    ],
    "rainfall": [
        "rain", "monsoon", "increase", "weather", "forecast", "significantly",
        "ಮಳೆ", "ಹೆಚ್ಚಾದರೆ", "बारिश", "मानसून", "बढ़ती", "వర్షం", "పెరిగితే", "மழை", "அதிகரித்தால்",
    ],
    "incidents": [
        "incident", "report", "recent", "citizen",
        "ಘಟನೆ", "ವರದಿ", "घटना", "रिपोर्ट", "సంఘటన", "నివేదిక", "சம்பவம்", "புகார்",
    ],
    "sensorless": [
        "sensorless", "no sensor", "without sensor", "blind",
        "ಸೆನ್ಸರ್ ಇಲ್ಲ", "बिना सेंसर", "సెన్సార్ లేని", "சென்சார் இல்லாத",
    ],
}


def detect_script_language(text: str, fallback: str = "en") -> str:
    """Detect Indian language Unicode script automatically if present in user input."""
    counts = {"kn": 0, "hi": 0, "te": 0, "ta": 0}
    for ch in text:
        code = ord(ch)
        if 0x0C80 <= code <= 0x0CFF:
            counts["kn"] += 1
        elif 0x0900 <= code <= 0x097F:
            counts["hi"] += 1
        elif 0x0C00 <= code <= 0x0C7F:
            counts["te"] += 1
        elif 0x0B80 <= code <= 0x0BFF:
            counts["ta"] += 1
    best_lang, best_cnt = max(counts.items(), key=lambda item: item[1])
    if best_cnt > 0:
        return best_lang
    return fallback if fallback in SUPPORTED_LANGUAGES else "en"


def _collect_live_context(
    db: Session,
    focus_drain_id: str | None = None,
    focus_report_id: int | None = None,
    focus_alert_id: int | None = None,
    current_view: str | None = None,
    active_scenario: dict[str, Any] | None = None,
    current_user: User | None = None,
    message: str = "",
) -> dict[str, Any]:
    drains = db.query(Drain).order_by(Drain.id.asc()).all()
    drain_items = []
    for d in drains:
        assess = (
            db.query(RiskAssessment)
            .filter(RiskAssessment.drain_id == d.id)
            .order_by(desc(RiskAssessment.assessed_at), desc(RiskAssessment.id))
            .first()
        )
        reading = (
            db.query(SensorReading)
            .filter(SensorReading.drain_id == d.id)
            .order_by(desc(SensorReading.recorded_at), desc(SensorReading.id))
            .first()
        )
        cause_label = "Unknown"
        next_step = "Inspect channel and verify telemetry."
        if assess and assess.assessment_payload_json:
            try:
                payload = json.loads(assess.assessment_payload_json)
                cause_label = payload.get("suspected_cause", {}).get("label", "Unknown")
                next_step = payload.get("recommended_action") or next_step
            except json.JSONDecodeError:
                pass

        drain_items.append(
            {
                "id": d.id,
                "name": d.name,
                "zone": d.zone,
                "has_sensor": d.has_sensor,
                "sensor_online": d.sensor_online,
                "risk_status": assess.risk_status if assess else "unknown",
                "risk_score": assess.risk_score if assess else None,
                "monitoring_mode": assess.monitoring_mode if assess else "insufficient_evidence",
                "priority_score": assess.cleaning_priority_score if assess else 0,
                "explanation": assess.explanation_summary if assess else "",
                "suspected_cause": cause_label,
                "recommended_action": next_step,
                "water_level_cm": reading.water_level_cm if reading else None,
                "flow_rate_lps": reading.flow_rate_lps if reading else None,
                "rainfall_mm_hr": reading.rainfall_mm_hr if reading else None,
            }
        )

    alerts = db.query(Alert).filter(Alert.status.in_(["active", "acknowledged"])).order_by(desc(Alert.created_at)).limit(6).all()
    reports = db.query(CitizenReport).order_by(desc(CitizenReport.created_at)).limit(6).all()
    tasks = db.query(MaintenanceTask).filter(MaintenanceTask.status.in_(["pending", "in_progress"])).order_by(desc(MaintenanceTask.priority_score_at_creation)).limit(5).all()
    weather = db.query(WeatherSnapshot).order_by(desc(WeatherSnapshot.recorded_at)).first()

    focus_report = None
    r_obj = None
    m_code = re.search(r"RPT-(\d+)", message.upper())
    if focus_report_id:
        r_obj = db.query(CitizenReport).filter(CitizenReport.id == focus_report_id).first()
    elif m_code:
        r_obj = db.query(CitizenReport).filter(CitizenReport.id == int(m_code.group(1))).first()
    elif current_user is not None:
        r_obj = (
            db.query(CitizenReport)
            .filter(CitizenReport.submitted_by_user_id == current_user.id)
            .order_by(desc(CitizenReport.created_at), desc(CitizenReport.id))
            .first()
        )
    if r_obj is None and (not current_user or current_user.role != "Citizen"):
        r_obj = db.query(CitizenReport).order_by(desc(CitizenReport.created_at), desc(CitizenReport.id)).first()

    # Enforce report visibility: Citizen users may only view their own submitted reports
    if r_obj and current_user and current_user.role == "Citizen" and r_obj.submitted_by_user_id != current_user.id:
        r_obj = None

    if r_obj:
        focus_report = {
            "id": r_obj.id,
            "code": r_obj.report_code or f"RPT-{r_obj.id:04d}",
            "location": r_obj.location_text,
            "status": r_obj.status,
            "severity": r_obj.severity_reported,
            "drain_id": r_obj.drain_id,
            "description": r_obj.voice_transcript or r_obj.description,
            "language": r_obj.language or "en",
            "assigned_authority": r_obj.assigned_authority,
            "acknowledged_by": r_obj.acknowledged_by,
            "acknowledged_at": r_obj.acknowledged_at.isoformat() if r_obj.acknowledged_at else None,
            "resolved_by": r_obj.resolved_by,
            "resolution_notes": r_obj.resolution_notes,
            "created_at": r_obj.created_at.strftime("%Y-%m-%d %H:%M UTC"),
        }

    focus_alert = None
    if focus_alert_id:
        a_obj = db.query(Alert).filter(Alert.id == focus_alert_id).first()
        if a_obj:
            focus_alert = {
                "id": a_obj.id,
                "drain_id": a_obj.drain_id,
                "severity": a_obj.severity,
                "title": a_obj.title,
                "status": a_obj.status,
                "message": a_obj.message,
            }

    return {
        "focus_drain_id": focus_drain_id,
        "focus_report": focus_report,
        "focus_alert": focus_alert,
        "current_view": current_view,
        "active_scenario": active_scenario,
        "rainfall_mm_hr": weather.rainfall_mm_hr if weather else 0.0,
        "drains": drain_items,
        "active_alerts": [{"id": a.id, "drain_id": a.drain_id, "severity": a.severity, "title": a.title, "status": a.status} for a in alerts],
        "recent_reports": [
            {"code": r.report_code or f"RPT-{r.id:04d}", "location": r.location_text, "status": r.status, "severity": r.severity_reported, "drain_id": r.drain_id}
            for r in reports
        ],
        "pending_tasks": [{"drain_id": t.drain_id, "title": t.title, "priority": t.priority_score_at_creation, "team": t.assigned_team} for t in tasks],
    }


def _detect_intent(
    message: str,
    drains: list[dict[str, Any]],
    ctx: dict[str, Any],
) -> tuple[str, dict[str, Any] | None]:
    q = message.lower()
    matched_drain = None
    for d in drains:
        if d["id"].lower() in q or d["zone"].lower() in q or any(tok in q for tok in d["name"].lower().split() if len(tok) > 4):
            matched_drain = d
            break

    if not matched_drain and ctx.get("focus_drain_id"):
        matched_drain = next((d for d in drains if d["id"] == ctx["focus_drain_id"]), None)

    if re.search(r"RPT-\d+", q.upper()) or ("status" in q and "report" in q):
        return "report_ctx", matched_drain

    for intent, words in _INTENT_KEYWORDS.items():
        if any(w in q for w in words):
            if intent == "scenario" and not ctx.get("active_scenario"):
                continue
            if intent == "alert_ctx" and not ctx.get("focus_alert"):
                continue
            return intent, matched_drain

    if ctx.get("active_scenario") and ctx.get("current_view") == "simulation":
        return "scenario", matched_drain
    if matched_drain and ("why" in q or ctx.get("focus_drain_id")):
        return "why_risk", matched_drain
    return "overview", matched_drain


def _format_scenario_explanation(lang: str, sc: dict[str, Any]) -> str:
    params = sc.get("parameters") or sc
    rain = params.get("rainfall_mm_hr", sc.get("rainfall_mm_hr", "--"))
    dur = params.get("duration_hrs", sc.get("duration_hrs", "--"))
    lvl = params.get("water_level_increase_cm", sc.get("water_level_increase_cm", "--"))
    flow = params.get("flow_rate_reduction_pct", sc.get("flow_rate_reduction_pct", "--"))
    sev = params.get("blockage_severity", sc.get("blockage_severity", "moderate"))
    base_pct = sc.get("baseline_risk_pct", 0)
    sim_pct = sc.get("simulated_risk_pct", 0)
    pp = sc.get("percentage_point_change", 0)
    cat = str(sc.get("risk_category") or sc.get("simulated_category") or "high").upper()
    inc = sc.get("increased_locations", [])
    top_locs = ", ".join(
        f"{x.get('drain_id') or x.get('name') or 'Drain'} "
        f"({x.get('baseline_risk_pct', base_pct)}%→{x.get('simulated_risk_pct', sim_pct)}%)"
        for x in inc[:3]
    ) or "None"
    actions = " ".join(sc.get("recommended_actions", [])[:2])

    if lang == "kn":
        return (
            f"ಸನ್ನಿವೇಶ ವಿಶ್ಲೇಷಣೆ: ಮಳೆ ತೀವ್ರತೆ {rain} mm/hr ({dur} ಗಂಟೆಗಳು), ನೀರಿನ ಮಟ್ಟ +{lvl} cm ಮತ್ತು ಹರಿವಿನ ಇಳಿಕೆ {flow}% (ಅಡೆತಡೆ: {sev}) ಅನ್ವಯಿಸಲಾಗಿದೆ. "
            f"ಇದರಿಂದ ಸರಾಸರಿ ಅಪಾಯ {base_pct}% ರಿಂದ {sim_pct}% ಕ್ಕೆ (+{pp} ಶೇಕಡಾವಾರು ಅಂಶಗಳು, ವರ್ಗ: {cat}) ಏರಿದೆ. "
            f"ಹೆಚ್ಚು ಪ್ರಭಾವಿತ ಸ್ಥಳಗಳು: {top_locs}. ಪರಿಸ್ಥಿತಿ ಮುಂದುವರಿದರೆ ತಗ್ಗು ಪ್ರದೇಶಗಳಲ್ಲಿ ರಸ್ತೆ ನೀರು ನಿಲ್ಲುವ ಸಾಧ್ಯತೆ ಇದೆ. "
            f"ಮುಂದಿನ ಕ್ರಮ: {actions}"
        )
    if lang == "hi":
        return (
            f"परिदृश्य विश्लेषण: वर्षा {rain} mm/hr ({dur} घंटे), जल स्तर +{lvl} cm, प्रवाह में कमी {flow}% और अवरोध स्तर '{sev}' लागू किया गया। "
            f"इससे औसत जोखिम {base_pct}% से बढ़कर {sim_pct}% (+{pp} प्रतिशत अंक, श्रेणी: {cat}) हो गया है। "
            f"सर्वाधिक प्रभावित स्थान: {top_locs}। यदि यह स्थिति जारी रही तो निचले इलाकों में जलभराव हो सकता है। "
            f"सुझाई गई कार्रवाई: {actions}"
        )
    if lang == "te":
        return (
            f"దృశ్య విశ్లేషణ: వర్షపాతం {rain} mm/hr ({dur} గంటలు), నీటి మట్టం +{lvl} cm, ప్రవాహ తగ్గుదల {flow}% మరియు అడ్డంకి '{sev}' వర్తింపజేయబడింది. "
            f"దీనివల్ల సగటు ప్రమాదం {base_pct}% నుండి {sim_pct}% కి (+{pp} శాతం పాయింట్లు, వర్గం: {cat}) పెరిగింది. "
            f"ఎక్కువ ప్రభావిత ప్రాంతాలు: {top_locs}. పరిస్థితి కొనసాగితే లోతట్టు ప్రాంతాల్లో నీరు నిలిచే ప్రమాదం ఉంది. "
            f"తక్షణ చర్యలు: {actions}"
        )
    if lang == "ta":
        return (
            f"சூழ்நிலை விளக்கம்: மழை {rain} mm/hr ({dur} மணி நேரம்), நீர் மட்டம் +{lvl} cm, ஓட்ட குறைவு {flow}% மற்றும் அடைப்பு '{sev}' பயன்படுத்தப்பட்டது. "
            f"இதனால் சராசரி அபாயம் {base_pct}% இலிருந்து {sim_pct}% ஆக (+{pp} சதவீத புள்ளிகள், நிலை: {cat}) உயர்ந்துள்ளது. "
            f"அதிகம் பாதிக்கப்பட்ட இடங்கள்: {top_locs}. நிலைமை தொடர்ந்தால் தாழ்வான சாலைகளில் நீர் தேங்கும் அபாயம் உள்ளது. "
            f"பரிந்துரைக்கப்பட்ட நடவடிக்கை: {actions}"
        )
    return (
        f"Scenario Explanation: Parameters applied — {rain} mm/hr rainfall for {dur}h, +{lvl} cm water-level rise, {flow}% flow reduction, and '{sev}' blockage severity. "
        f"Baseline risk rose from {base_pct}% to {sim_pct}% (+{pp} percentage points, category: {cat}). "
        f"Most affected locations: {top_locs}. If these conditions continue, lowland culverts risk surface waterlogging. "
        f"Authorities should prioritize: {actions}"
    )


def _format_grounded_response(
    intent: str,
    lang: str,
    ctx: dict[str, Any],
    matched_drain: dict[str, Any] | None,
) -> str:
    if intent == "scenario" and ctx.get("active_scenario"):
        return _format_scenario_explanation(lang, ctx["active_scenario"])

    drains = ctx["drains"]
    high_risk = [d for d in drains if d["risk_status"] in {"high", "critical"}]
    sensorless = [d for d in drains if d["monitoring_mode"] == "sensorless"]
    unknown_list = [d for d in drains if d["risk_status"] == "unknown"]
    top_maint = sorted(drains, key=lambda x: x["priority_score"], reverse=True)[:3]

    high_str = ", ".join(f"{d['id']} ({d['zone']}, {d['risk_score']}%)" for d in high_risk) or "None"
    maint_str = ", ".join(f"{d['id']} ({d['priority_score']}/100)" for d in top_maint)
    sl_str = ", ".join(f"{d['id']} ({d['zone']}, {d['risk_status']})" for d in sensorless) or "None"
    rep_str = ", ".join(f"{r['code']} ({r['location']}, {r['status']})" for r in ctx["recent_reports"][:3]) or "None"
    rain = ctx["rainfall_mm_hr"]
    top_node = top_maint[0] if top_maint else None

    if intent == "report_ctx" and not ctx.get("focus_report"):
        no_rep = {
            "kn": "ನಿಮ್ಮ ಖಾತೆಯಲ್ಲಿ ಇನ್ನೂ ಯಾವುದೇ ಉಳಿಸಿದ ವರದಿ ಕಂಡುಬಂದಿಲ್ಲ. ಮೈಕ್ರೋಫೋನ್ ಒತ್ತಿ ನಿಮ್ಮ ದೂರು ದಾಖಲಿಸಿ.",
            "hi": "आपके खाते में अभी कोई सहेजी गई रिपोर्ट नहीं मिली। कृपया माइक दबाकर अपनी रिपोर्ट दर्ज करें।",
            "te": "మీ ఖాతాలో ఇంకా సేవ్ చేసిన నివేదిక ఏదీ కనుగొనబడలేదు. దయచేసి మైక్ నొక్కి నివేదిక నమోదు చేయండి.",
            "ta": "உங்கள் கணக்கில் இன்னும் சேமிக்கப்பட்ட புகார் எதுவும் இல்லை. தயவுசெய்து மைக் அழுத்தி புகாரைப் பதிவு செய்யுங்கள்.",
            "en": "No saved report was found for your account yet. Press the microphone on Overview to submit a voice report.",
        }
        return no_rep.get(lang, no_rep["en"])

    if intent == "report_ctx" and ctx.get("focus_report"):
        rep = ctx["focus_report"]
        ack_txt_en = f"Acknowledged by {rep['acknowledged_by']}." if rep.get("acknowledged_by") else "Not yet acknowledged by an Administrator; awaiting review."
        ack_txt_kn = f"ನಿರ್ವಾಹಕ {rep['acknowledged_by']} ಅವರಿಂದ ಅಂಗೀಕರಿಸಲಾಗಿದೆ." if rep.get("acknowledged_by") else "ಇನ್ನೂ ನಿರ್ವಾಹಕರಿಂದ ಅಂಗೀಕರಿಸಲ್ಪಟ್ಟಿಲ್ಲ; ಪರಿಶೀಲನೆ ಬಾಕಿ ಇದೆ."
        ack_txt_hi = f"प्रशासक {rep['acknowledged_by']} द्वारा स्वीकार किया गया।" if rep.get("acknowledged_by") else "अभी प्रशासक द्वारा स्वीकार नहीं किया गया है; समीक्षा लंबित है।"
        ack_txt_te = f"అడ్మిన్ {rep['acknowledged_by']} గారు ఆమోదించారు." if rep.get("acknowledged_by") else "ఇంకా అడ్మిన్ ఆమోదించలేదు; సమీక్షలో ఉంది."
        ack_txt_ta = f"நிர்வாகி {rep['acknowledged_by']} அங்கீகரித்துள்ளார்." if rep.get("acknowledged_by") else "இன்னும் நிர்வாகி அங்கீகரிக்கவில்லை; பரிசீலனையில் உள்ளது."

        if lang == "kn":
            return f"ವರದಿ ಸಂಖ್ಯೆ {rep['code']} ({rep['location']}, {rep['created_at']}) ಡೇಟಾಬೇಸ್‌ನಲ್ಲಿ ಸುರಕ್ಷಿತವಾಗಿ ಉಳಿಸಲಾಗಿದೆ. ಪ್ರಸ್ತುತ ಸ್ಥಿತಿ: '{rep['status']}' (ತೀವ್ರತೆ: {rep['severity']}). ದಾಖಲಾದ ವಿವರ: \"{rep['description']}\". {ack_txt_kn} ನಿಯೋಜಿತ ತಂಡ: {rep['assigned_authority'] or 'ಇನ್ನೂ ನಿಯೋಜಿಸಿಲ್ಲ'}."
        if lang == "hi":
            return f"रिपोर्ट नंबर {rep['code']} ({rep['location']}, {rep['created_at']}) डेटाबेस में सुरक्षित है। वर्तमान स्थिति: '{rep['status']}' (गंभीरता: {rep['severity']})। दर्ज विवरण: \"{rep['description']}\"। {ack_txt_hi} नियुक्त टीम: {rep['assigned_authority'] or 'लंबित'}।"
        if lang == "te":
            return f"నివేదిక సంఖ్య {rep['code']} ({rep['location']}, {rep['created_at']}) డేటాబేస్‌లో సేవ్ చేయబడింది. ప్రస్తుత స్థితి: '{rep['status']}' (తీవ్రత: {rep['severity']}). నమోదు చేసిన వివరాలు: \"{rep['description']}\". {ack_txt_te} కేటాయించిన బృందం: {rep['assigned_authority'] or 'ఇంకా కేటాయించలేదు'}."
        if lang == "ta":
            return f"புகார் எண் {rep['code']} ({rep['location']}, {rep['created_at']}) தரவுத்தளத்தில் சேமிக்கப்பட்டுள்ளது. தற்போதைய நிலை: '{rep['status']}' (தீவிரம்: {rep['severity']}). பதிவு செய்யப்பட்ட விவரம்: \"{rep['description']}\". {ack_txt_ta} ஒதுக்கப்பட்ட குழு: {rep['assigned_authority'] or 'நிலுவையில்'}."
        return f"Report {rep['code']} ({rep['location']}, saved {rep['created_at']}) is confirmed in the database. Current status: '{rep['status']}' (severity: {rep['severity']}). Recorded transcript/details: \"{rep['description']}\". {ack_txt_en} Assigned team: {rep['assigned_authority'] or 'Pending admin assignment'}."

    if intent == "risk_meaning":
        target = matched_drain or (top_maint[0] if top_maint else None)
        score = target["risk_score"] if target and target["risk_score"] is not None else 50
        name_txt = f"{target['id']} ({target['zone']})" if target else "VRISHABHA"
        if lang == "kn":
            return f"{name_txt} ಅಪಾಯದ ಶೇಕಡಾವಾರು ({score}%) ಎಂದರೆ ನೀರಿನ ಮಟ್ಟ, ಹರಿವಿನ ಇಳಿಕೆ, ಮಳೆ ಮತ್ತು ನಾಗರಿಕ ವರದಿಗಳ ಆಧಾರದ ಮೇಲೆ ಉಕ್ಕಿ ಹರಿಯುವ ಅಥವಾ ತಡೆಯಾಗುವ ಸಾಧ್ಯತೆ. 0–34% ಕಡಿಮೆ, 35–59% ಮಧ್ಯಮ, 60–79% ಹೆಚ್ಚು ಮತ್ತು 80%+ ಗಂಭೀರ ಹಂತವಾಗಿದೆ."
        if lang == "hi":
            return f"{name_txt} का जोखिम प्रतिशत ({score}%) जल स्तर, प्रवाह में कमी, वर्षा और नागरिक रिपोर्ट के आधार पर जलभराव की संभावना को दर्शाता है। 0–34% कम, 35–59% मध्यम, 60–79% उच्च और 80%+ गंभीर स्तर है।"
        if lang == "te":
            return f"{name_txt} యొక్క ప్రమాద శాతం ({score}%) నీటి మట్టం, ప్రవాహ తగ్గుదల, వర్షం మరియు పౌర నివేదికల ఆధారంగా నీరు నిలిచే సంభావ్యతను చూపుతుంది. 0–34% తక్కువ, 35–59% మధ్యస్థం, 60–79% అధికం, 80%+ తీవ్ర స్థాయి."
        if lang == "ta":
            return f"{name_txt} அபாய சதவீதம் ({score}%) நீர் மட்டம், ஓட்டக் குறைவு, மழை மற்றும் குடிமக்கள் புகார்கள் அடிப்படையில் நீர் தேங்கும் வாய்ப்பைக் குறிக்கிறது. 0–34% குறைவு, 35–59% நடுத்தரம், 60–79% அதிகம், 80%+ அவசர நிலை."
        return f"The risk percentage ({score}% at {name_txt}) estimates drainage surcharge or blockage likelihood from water level, flow, rainfall, and citizen reports: 0–34% Low, 35–59% Moderate, 60–79% High (dispatch inspection), and 80%+ Critical (immediate clearing & dewatering)."

    if intent == "alert_ctx" and ctx.get("focus_alert"):
        al = ctx["focus_alert"]
        if lang == "kn":
            return f"ಎಚ್ಚರಿಕೆ #{al['id']} ({al['drain_id']}): {al['title']} — ಸ್ಥಿತಿ '{al['status']}', ತೀವ್ರತೆ '{al['severity']}'. ತಕ್ಷಣ ಸ್ಥಳೀಯ ಚರಂಡಿ ಹರಿವನ್ನು ಪರಿಶೀಲಿಸಿ ಮತ್ತು ಅಗತ್ಯವಿದ್ದರೆ ಸಿಬ್ಬಂದಿಯನ್ನು ಕಳುಹಿಸಿ."
        if lang == "hi":
            return f"अलर्ट #{al['id']} ({al['drain_id']}): {al['title']} — स्थिति '{al['status']}', गंभीरता '{al['severity']}'। तुरंत मौके पर जल प्रवाह की जांच करें और सफाई दल भेजें।"
        if lang == "te":
            return f"అలర్ట్ #{al['id']} ({al['drain_id']}): {al['title']} — స్థితి '{al['status']}', తీవ్రత '{al['severity']}'. వెంటనే డ్రెయిన్ ప్రవాహాన్ని తనిఖీ చేసి సిబ్బందిని పంపండి."
        if lang == "ta":
            return f"எச்சரிக்கை #{al['id']} ({al['drain_id']}): {al['title']} — நிலை '{al['status']}', தீவிரம் '{al['severity']}'. உடனடியாக வடிகால் ஓட்டத்தை ஆய்வு செய்து குழுவை அனுப்பவும்."
        return f"Alert #{al['id']} for {al['drain_id']} ({al['severity'].upper()}): {al['title']} is '{al['status']}'. Recommended response: acknowledge the alert, inspect outflow restriction, and dispatch desilting crew."

    if intent == "why_risk" and matched_drain:
        d = matched_drain
        score_txt = f"{d['risk_score']}%" if d["risk_score"] is not None else "Unknown"
        if lang == "kn":
            return (
                f"{d['id']} ({d['zone']}) ಪ್ರಸ್ತುತ {d['risk_status'].upper()} ಅಪಾಯದಲ್ಲಿದೆ (ಅಂಕ: {score_txt}, ವಿಧಾನ: {d['monitoring_mode']}). "
                f"ಮಳೆ {d['rainfall_mm_hr'] or rain} mm/hr, ನೀರಿನ ಮಟ್ಟ {d['water_level_cm'] or 'ಲಭ್ಯವಿಲ್ಲ'} cm, ಹರಿವು {d['flow_rate_lps'] or 'ಲಭ್ಯವಿಲ್ಲ'} L/s. "
                f"ಸಂಭಾವ್ಯ ಕಾರಣ: {d['suspected_cause']}. ಮಾಡಬೇಕಾದ ಕ್ರಮ: {d['recommended_action']}"
            )
        if lang == "hi":
            return (
                f"{d['id']} ({d['zone']}) अभी {d['risk_status'].upper()} जोखिम पर है (स्कोर: {score_txt}, मोड: {d['monitoring_mode']})। "
                f"वर्षा {d['rainfall_mm_hr'] or rain} mm/hr, जल स्तर {d['water_level_cm'] or 'अनुपलब्ध'} cm, प्रवाह {d['flow_rate_lps'] or 'अनुपलब्ध'} L/s। "
                f"संभावित कारण: {d['suspected_cause']}। क्या करें: {d['recommended_action']}"
            )
        if lang == "te":
            return (
                f"{d['id']} ({d['zone']}) ప్రస్తుతం {d['risk_status'].upper()} ప్రమాదంలో ఉంది (స్కోర్: {score_txt}, విధానం: {d['monitoring_mode']}). "
                f"వర్షపాతం {d['rainfall_mm_hr'] or rain} mm/hr, నీటి మట్టం {d['water_level_cm'] or 'లభ్యం కాదు'} cm, ప్రవాహం {d['flow_rate_lps'] or 'లభ్యం కాదు'} L/s. "
                f"అంచనా కారణం: {d['suspected_cause']}. చేయవలసిన పని: {d['recommended_action']}"
            )
        if lang == "ta":
            return (
                f"{d['id']} ({d['zone']}) தற்போது {d['risk_status'].upper()} அபாயத்தில் உள்ளது (மதிப்பெண்: {score_txt}, முறை: {d['monitoring_mode']}). "
                f"மழை {d['rainfall_mm_hr'] or rain} mm/hr, நீர் மட்டம் {d['water_level_cm'] or 'இல்லை'} cm, ஓட்டம் {d['flow_rate_lps'] or 'இல்லை'} L/s. "
                f"காரணம்: {d['suspected_cause']}. செய்ய வேண்டியது: {d['recommended_action']}"
            )
        return (
            f"{d['id']} ({d['name']}, {d['zone']}) is at {d['risk_status'].upper()} risk ({score_txt}, mode: {d['monitoring_mode']}). "
            f"Rainfall: {d['rainfall_mm_hr'] or rain} mm/hr, water level: {d['water_level_cm'] or 'N/A'} cm, flow: {d['flow_rate_lps'] or 'N/A'} L/s. "
            f"Suspected cause: {d['suspected_cause']}. What to do next: {d['recommended_action']}"
        )

    if intent == "high_risk":
        if lang == "kn":
            return f"ಪ್ರಸ್ತುತ {len(high_risk)} ಪ್ರದೇಶಗಳಲ್ಲಿ ಹೆಚ್ಚಿನ ಪ್ರವಾಹದ ಅಪಾಯವಿದೆ: {high_str}. ಮಳೆ {rain} mm/hr ಇದ್ದು {len(ctx['active_alerts'])} ಎಚ್ಚರಿಕೆಗಳಿವೆ. ಮಾಡಬೇಕಾದ ಕ್ರಮ: ಮೊದಲು {maint_str} ಸ್ಥಳಗಳಲ್ಲಿ ತಡೆ ತೆರವುಗೊಳಿಸಿ ಮತ್ತು ತಾತ್ಕಾಲಿಕ ಪಂಪ್‌ಗಳನ್ನು ಸಿದ್ಧಪಡಿಸಿ."
        if lang == "hi":
            return f"वर्तमान में {len(high_risk)} स्थानों पर उच्च बाढ़ जोखिम है: {high_str}। वर्षा {rain} mm/hr है और {len(ctx['active_alerts'])} सक्रिय अलर्ट हैं। क्या करें: सबसे पहले {maint_str} पर जल निकासी साफ करें और पंप तैयार रखें।"
        if lang == "te":
            return f"ప్రస్తుతం {len(high_risk)} ప్రాంతాల్లో అధిక వరద ప్రమాదం ఉంది: {high_str}. వర్షం {rain} mm/hr ఉంది, {len(ctx['active_alerts'])} అలర్ట్‌లు ఉన్నాయి. చేయవలసిన చర్య: ముందుగా {maint_str} వద్ద అడ్డంకులు తొలగించి పంపింగ్ ఏర్పాట్లు చేయండి."
        if lang == "ta":
            return f"தற்போது {len(high_risk)} இடங்களில் அதிக வெள்ள அபாயம் உள்ளது: {high_str}. மழை {rain} mm/hr மற்றும் {len(ctx['active_alerts'])} எச்சரிக்கைகள் உள்ளன. செய்ய வேண்டியது: முதலில் {maint_str} இடங்களில் அடைப்பை அகற்றி பம்புகளைத் தயாராக வைக்கவும்."
        return f"{len(high_risk)} location(s) are at High/Critical flood risk: {high_str}. Rainfall is {rain} mm/hr with {len(ctx['active_alerts'])} active alert(s). Recommended action: dispatch crews to {maint_str} first and stage dewatering pumps."

    if intent == "blockage":
        if lang == "kn":
            return f"ಚರಂಡಿ ತಡೆ ಅಪಾಯವಿರುವ ಪ್ರಮುಖ ಸ್ಥಳಗಳು: {high_str}. ಕಾರಣ: ನಿಂತ ನೀರಿನ ಮಟ್ಟ ಏರಿಕೆ ಮತ್ತು ಕಡಿಮೆ ಹರಿವು ಅಥವಾ ನಾಗರಿಕ ವರದಿಗಳು. ಕ್ರಮ: {maint_str} ಆದ್ಯತೆಯ ಮೇರೆಗೆ ತಕ್ಷಣ ತಪಾಸಣೆ ಮತ್ತು ಸ್ವಚ್ಛತೆ ನಡೆಸಿ."
        if lang == "hi":
            return f"संभावित नाला अवरोध वाले स्थान: {high_str}। कारण: जल स्तर बढ़ना और प्रवाह में कमी या नागरिक रिपोर्ट। कार्रवाई: {maint_str} पर तुरंत जाली की सफाई और गाद निकासी कराएं।"
        if lang == "te":
            return f"డ్రైనేజీ అడ్డంకి ఉన్న ప్రాంతాలు: {high_str}. కారణం: నీటి మట్టం పెరుగుదల మరియు తక్కువ ప్రవాహం లేదా పౌర నివేదికలు. చర్య: {maint_str} వద్ద తక్షణ శుభ్రత మరియు తనిఖీ చేపట్టండి."
        if lang == "ta":
            return f"வடிகால் அடைப்பு அபாயம் உள்ள இடங்கள்: {high_str}. காரணம்: உயரும் நீர் மட்டம் மற்றும் குறைந்த ஓட்டம் அல்லது குடிமக்கள் புகார்கள். நடவடிக்கை: {maint_str} இடங்களில் உடனடியாக கழிவுகளை அகற்றவும்."
        return f"Potential blockage hotspots: {high_str}. Elevated water depth with restricted outflow or citizen reports indicate clogging. Action: prioritize grate clearing and desilting at {maint_str}."

    if intent == "maintenance":
        first_action = top_node["recommended_action"] if top_node else "Inspect priority nodes."
        if lang == "kn":
            return f"ನಗರಸಭೆ ತಂಡ ಮೊದಲು {maint_str} ಸ್ಥಳಗಳತ್ತ ಗಮನಹರಿಸಬೇಕು. ಬಾಕಿ ಕಾರ್ಯಗಳು: {len(ctx['pending_tasks'])}, ಇತ್ತೀಚಿನ ವರದಿಗಳು: {rep_str}. ತುರ್ತು ಕ್ರಮ: ತಡೆ ತೆರವುಗೊಳಿಸಿ, ಹೂಳು ತೆಗೆಯಿರಿ ಮತ್ತು ನೀರಿನ ಮಟ್ಟವನ್ನು ಪರಿಶೀಲಿಸಿ."
        if lang == "hi":
            return f"नगरपालिका टीम को सबसे पहले {maint_str} पर ध्यान देना चाहिए। लंबित कार्य: {len(ctx['pending_tasks'])}, हाल की रिपोर्टें: {rep_str}। तत्काल कदम: नाले की जाली साफ करें, गाद निकालें और प्रवाह बहाल करें।"
        if lang == "te":
            return f"మున్సిపల్ బృందం ముందుగా {maint_str} ప్రాంతాలపై దృష్టి పెట్టాలి. పెండింగ్ పనులు: {len(ctx['pending_tasks'])}, ఇటీవలి నివేదికలు: {rep_str}. తక్షణ చర్య: అడ్డంకులు తొలగించి, పూడిక తీసి ప్రవాహాన్ని పునరుద్ధరించండి."
        if lang == "ta":
            return f"நகராட்சி குழு முதலில் {maint_str} இடங்களில் கவனம் செலுத்த வேண்டும். நிலுவை பணிகள்: {len(ctx['pending_tasks'])}, சமீபத்திய புகார்கள்: {rep_str}. உடனடி நடவடிக்கை: வடிகால் அடைப்பை நீக்கி வண்டலை அகற்றி நீரோட்டத்தை சீராக்கவும்."
        return f"Municipal crews should act first on {maint_str} (0–100 priority). Pending tasks: {len(ctx['pending_tasks'])}; recent citizen reports: {rep_str}. Immediate step: {first_action}"

    if intent == "rainfall":
        if lang == "kn":
            return f"ಪ್ರಸ್ತುತ ಸಿಮ್ಯುಲೇಟೆಡ್ ಮಳೆ {rain} mm/hr ಇದೆ. ಮಳೆ ತೀವ್ರವಾಗಿ ಹೆಚ್ಚಾದರೆ ತಗ್ಗು ಪ್ರದೇಶಗಳಾದ {high_str} ಮತ್ತು ಸೆನ್ಸಾರ್ ರಹಿತ ಸ್ಥಳಗಳು ({sl_str}) ಮೊದಲು ಜಲಾವೃತವಾಗುವ ಅಪಾಯವಿದೆ. ಕ್ರಮ: ಮುಂಚಿತವಾಗಿ ಚರಂಡಿ ಜಾಲರಿಗಳನ್ನು ಸ್ವಚ್ಛಗೊಳಿಸಿ ಮತ್ತು ಕ್ರಿಟಿಕಲ್ ಎಚ್ಚರಿಕೆಗಳಿಗೆ ಆದ್ಯತೆ ನೀಡಿ."
        if lang == "hi":
            return f"वर्तमान सिम्युलेटेड वर्षा {rain} mm/hr है। यदि वर्षा तेजी से बढ़ती है, तो {high_str} और बिना सेंसर वाले क्षेत्र ({sl_str}) सबसे पहले जलभराव के जोखिम में होंगे। क्या करें: पूर्व-निरीक्षण करें, नालियां साफ कराएं और उच्च/गंभीर अलर्ट को प्राथमिकता दें।"
        if lang == "te":
            return f"ప్రస్తుత సిమ్యులేటెడ్ వర్షపాతం {rain} mm/hr ఉంది. వర్షం బాగా పెరిగితే {high_str} మరియు సెన్సార్ లేని ప్రాంతాలు ({sl_str}) ముందుగా ముంపునకు గురవుతాయి. చర్య: ముందుస్తు తనిఖీలు చేపట్టి, కీలక అలర్ట్‌లకు ప్రాధాన్యత ఇవ్వండి."
        if lang == "ta":
            return f"தற்போதைய மழை {rain} mm/hr. மழை கடுமையாக அதிகரித்தால் {high_str} மற்றும் சென்சார் இல்லாத பகுதிகள் ({sl_str}) முதலில் வெள்ள அபாயத்தை சந்திக்கும். நடவடிக்கை: முன்னெச்சரிக்கை ஆய்வு நடத்தி முக்கிய எச்சரிக்கைகளுக்கு முன்னுரிமை அளிக்கவும்."
        return f"Current simulated rainfall is {rain} mm/hr. If rainfall increases sharply, vulnerable hotspots ({high_str}) and sensorless lowlands ({sl_str}) may surcharge rapidly. Recommended action: conduct preventive grate inspections, pre-position pumps, and prioritize critical alerts."

    if intent == "incidents":
        if lang == "kn":
            return f"ಇತ್ತೀಚಿನ ನಾಗರಿಕ ವರದಿಗಳು: {rep_str}. ಕ್ರಮ: ಬಾಕಿ ಇರುವ ವರದಿಗಳನ್ನು ನಿರ್ವಾಹಕರು ಪರಿಶೀಲಿಸಿ ಸಿಬ್ಬಂದಿಗೆ ನಿಯೋಜಿಸಬೇಕು."
        if lang == "hi":
            return f"हाल की नागरिक रिपोर्टें: {rep_str}। कार्रवाई: व्यवस्थापक लंबित रिपोर्टों को स्वीकार कर सफाई टीम को सौंपें।"
        if lang == "te":
            return f"ఇటీవలి పౌర నివేదికలు: {rep_str}. చర్య: పెండింగ్ నివేదికలను అడ్మిన్ సమీక్షించి సిబ్బందికి కేటాయించాలి."
        if lang == "ta":
            return f"சமீபத்திய குடிமக்கள் புகார்கள்: {rep_str}. நடவடிக்கை: நிலுவை புகார்களை நிர்வாகி அங்கீகரித்து பராமரிப்பு குழுவிற்கு ஒதுக்க வேண்டும்."
        return f"Recent citizen incidents: {rep_str}. Recommended action: Administrator should review Submitted reports, assign field teams, and track resolution."

    if intent == "sensorless":
        if lang == "kn":
            return f"ಸೆನ್ಸಾರ್ ಇಲ್ಲದೆ ಅಪಾಯ ಅಂದಾಜಿಸಲಾದ ಸ್ಥಳಗಳು: {sl_str}. ಸಾಕ್ಷ್ಯವಿಲ್ಲದ {len(unknown_list)} ಸ್ಥಳಗಳನ್ನು 'Unknown' ಎಂದು ಗುರುತಿಸಲಾಗಿದೆ. ಕ್ರಮ: ಕ್ಷೇತ್ರ ಸಿಬ್ಬಂದಿ ಅಥವಾ ನಾಗರಿಕ ಫೋಟೋ ವರದಿ ಮೂಲಕ ಪರಿಶೀಲಿಸಿ."
        if lang == "hi":
            return f"बिना भौतिक सेंसर के अनुमानित जोखिम वाले स्थान: {sl_str}। {len(unknown_list)} स्थानों पर साक्ष्य न होने के कारण उन्हें 'Unknown' रखा गया है। कार्रवाई: इन स्थलों का प्रत्यक्ष निरीक्षण कराएं।"
        if lang == "te":
            return f"భౌతిక సెన్సార్ లేకుండా ప్రమాదం అంచనా వేసిన ప్రాంతాలు: {sl_str}. ఆధారాలు లేని {len(unknown_list)} ప్రాంతాలను 'Unknown' గా ఉంచాము. చర్య: క్షేత్ర సిబ్బంది ద్వారా తనిఖీ చేయండి."
        if lang == "ta":
            return f"சென்சார் இல்லாமல் அபாயம் கணிக்கப்பட்ட இடங்கள்: {sl_str}. ஆதாரம் இல்லாத {len(unknown_list)} இடங்கள் 'Unknown' என வைக்கப்பட்டுள்ளன. நடவடிக்கை: கள ஆய்வு அல்லது புகைப்பட அறிக்கை மூலம் சரிபார்க்கவும்."
        return f"Sensorless locations with predicted risk: {sl_str}. Additionally, {len(unknown_list)} unmonitored blind-spot node(s) are marked Unknown rather than safe. Action: dispatch scouts or collect citizen photo reports."

    if lang == "kn":
        return f"VRISHABHA ಲೈವ್ ಸ್ಥಿತಿ: {len(drains)} ಚರಂಡಿಗಳು, {len(high_risk)} ಹೆಚ್ಚಿನ ಅಪಾಯ ({high_str}), {len(sensorless)} ಸೆನ್ಸಾರ್ ರಹಿತ ಸ್ಥಳಗಳು ಮತ್ತು {len(ctx['active_alerts'])} ಎಚ್ಚರಿಕೆಗಳು. ಆದ್ಯತೆ ಕ್ರಮ: {maint_str} ಪರಿಶೀಲಿಸಿ."
    if lang == "hi":
        return f"VRISHABHA लाइव स्थिति: {len(drains)} नाले, {len(high_risk)} उच्च जोखिम ({high_str}), {len(sensorless)} सेंसर-रहित अनुमान, और {len(ctx['active_alerts'])} सक्रिय अलर्ट। प्राथमिकता कार्रवाई: {maint_str} की जांच करें।"
    if lang == "te":
        return f"VRISHABHA లైవ్ స్థితి: {len(drains)} డ్రెయిన్లు, {len(high_risk)} అధిక ప్రమాదం ({high_str}), {len(sensorless)} సెన్సార్-రహిత అంచనాలు, మరియు {len(ctx['active_alerts'])} అలర్ట్‌లు. ప్రాధాన్యత చర్య: {maint_str} తనిఖీ చేయండి."
    if lang == "ta":
        return f"VRISHABHA நேரலை நிலை: {len(drains)} வடிகால்கள், {len(high_risk)} அதிக அபாயம் ({high_str}), {len(sensorless)} சென்சார் இல்லாத இடங்கள், மற்றும் {len(ctx['active_alerts'])} எச்சரிக்கைகள். முன்னுரிமை: {maint_str} ஆய்வு செய்யவும்."
    return f"VRISHABHA live summary: {len(drains)} drains, {len(high_risk)} high/critical ({high_str}), {len(sensorless)} sensorless predictions ({sl_str}), {len(unknown_list)} unknown blind spots, and {len(ctx['active_alerts'])} active alert(s). Recommended priority: inspect {maint_str}."


async def _try_external_llm(message: str, lang: str, ctx: dict[str, Any]) -> tuple[str | None, str | None]:
    """Optional modular external LLM hook (Gemini or OpenAI) configured solely via env vars."""
    lang_name = SUPPORTED_LANGUAGES.get(lang, SUPPORTED_LANGUAGES["en"])["name"]
    system_prompt = (
        f"You are VRISHABHA AI Assistant. Respond ONLY in {lang_name} using ONLY the provided live JSON database & active scenario context. "
        "Explain WHAT TO DO (risk reasons, affected drains, and concrete preventive actions). Do not invent readings.\n\n"
        f"LIVE_CONTEXT={json.dumps(ctx, default=str)}"
    )

    openai_key = os.getenv("OPENAI_API_KEY")
    if openai_key:
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {openai_key}"},
                    json={
                        "model": os.getenv("VRISHABHA_OPENAI_MODEL", "gpt-4o-mini"),
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": message},
                        ],
                        "temperature": 0.2,
                    },
                )
                if resp.status_code == 200:
                    data = resp.json()
                    return data["choices"][0]["message"]["content"], "openai_llm"
        except Exception:
            pass

    gemini_key = os.getenv("GEMINI_API_KEY")
    if gemini_key:
        try:
            model = os.getenv("VRISHABHA_GEMINI_MODEL", "gemini-2.0-flash")
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={gemini_key}",
                    json={
                        "contents": [{"parts": [{"text": f"{system_prompt}\n\nUser Question: {message}"}]}],
                    },
                )
                if resp.status_code == 200:
                    data = resp.json()
                    text = data["candidates"][0]["content"]["parts"][0]["text"]
                    return text, "gemini_llm"
        except Exception:
            pass

    return None, None


async def answer_assistant_query(
    db: Session,
    message: str,
    language: str = "en",
    focus_drain_id: str | None = None,
    focus_report_id: int | None = None,
    focus_alert_id: int | None = None,
    current_view: str | None = None,
    active_scenario: dict[str, Any] | None = None,
    current_user: User | None = None,
) -> dict[str, Any]:
    lang = detect_script_language(message, fallback=language)
    ctx = _collect_live_context(
        db,
        focus_drain_id=focus_drain_id,
        focus_report_id=focus_report_id,
        focus_alert_id=focus_alert_id,
        current_view=current_view,
        active_scenario=active_scenario,
        current_user=current_user,
        message=message,
    )
    intent, matched_drain = _detect_intent(message, ctx["drains"], ctx)

    llm_reply, llm_provider = await _try_external_llm(message, lang, ctx)
    if llm_reply:
        reply = llm_reply
        provider = llm_provider
    else:
        reply = _format_grounded_response(intent, lang, ctx, matched_drain)
        provider = "vrishabha_data_grounded_multilingual_engine"

    return {
        "reply": reply,
        "language": lang,
        "language_name": SUPPORTED_LANGUAGES[lang]["name"],
        "speech_locale": SUPPORTED_LANGUAGES[lang]["speech_locale"],
        "detected_intent": intent,
        "matched_drain_id": matched_drain["id"] if matched_drain else None,
        "provider": provider,
        "grounded_data_summary": {
            "total_drains": len(ctx["drains"]),
            "high_critical_count": sum(1 for d in ctx["drains"] if d["risk_status"] in {"high", "critical"}),
            "active_alerts_count": len(ctx["active_alerts"]),
            "rainfall_mm_hr": ctx["rainfall_mm_hr"],
        },
    }
