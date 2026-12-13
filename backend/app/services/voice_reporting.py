from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from sqlalchemy.orm import Session

from app.models import Drain
from app.services.assistant import SUPPORTED_LANGUAGES, detect_script_language
from app.services.intelligence import find_nearest_drain

ISSUE_LABELS: dict[str, dict[str, str]] = {
    "surface_waterlogging": {
        "en": "Surface waterlogging / drainage blockage",
        "kn": "ರಸ್ತೆ ನೀರು ನಿಲ್ಲುವಿಕೆ ಮತ್ತು ಚರಂಡಿ ತಡೆ",
        "hi": "सड़क जलभराव / नाला अवरोध",
        "te": "రోడ్డుపై నీరు నిలవడం / డ్రెయిన్ అడ్డంకి",
        "ta": "சாலை நீர் தேக்கம் / வடிகால் அடைப்பு",
    },
    "visible_trash_clog": {
        "en": "Visible solid waste / plastic clog",
        "kn": "ಪ್ಲಾಸ್ಟಿಕ್ ಮತ್ತು ಘನ ತ್ಯಾಜ್ಯ ತಡೆ",
        "hi": "कचरा और प्लास्टिक से नाला जाम",
        "te": "చెత్త మరియు ప్లాస్టిక్ అడ్డంకి",
        "ta": "குப்பை மற்றும் பிளாஸ்டிக் அடைப்பு",
    },
    "overflowing_grate": {
        "en": "Overflowing storm grate / culvert",
        "kn": "ಚರಂಡಿ ಜಾಲರಿಯಿಂದ ನೀರು ಉಕ್ಕಿ ಹರಿಯುತ್ತಿದೆ",
        "hi": "ओवरफ्लो होता नाला / स्टॉर्म ग्रेट",
        "te": "పొంగిపొర్లుతున్న డ్రెయిన్ / మ్యాన్‌హోల్",
        "ta": "வழிந்தோடும் மழைநீர் வடிகால்",
    },
    "foul_odor_stagnation": {
        "en": "Stagnant water & foul odour",
        "kn": "ನಿಂತ ಕಲುಷಿತ ನೀರು ಮತ್ತು ದುರ್ವಾಸನೆ",
        "hi": "रुका हुआ गंदा पानी और बदबू",
        "te": "నిలిచిన మురుగునీరు మరియు దుర్వాసన",
        "ta": "தேங்கிய கழிவுநீர் மற்றும் துர்நாற்றம்",
    },
    "structural_damage": {
        "en": "Damaged drain cover / structural collapse",
        "kn": "ಹಾನಿಗೊಳಗಾದ ಚರಂಡಿ ಮುಚ್ಚಳ / ರಚನೆ ಹಾನಿ",
        "hi": "टूटा हुआ नाला कवर / संरचनात्मक क्षति",
        "te": "దెబ్బతిన్న డ్రెయిన్ కవర్ / నిర్మాణ నష్టం",
        "ta": "சேதமடைந்த வடிகால் மூடி / கட்டமைப்பு சேதம்",
    },
}

SEVERITY_LABELS: dict[str, dict[str, str]] = {
    "low": {"en": "Low", "kn": "ಕಡಿಮೆ", "hi": "कम", "te": "తక్కువ", "ta": "குறைவு"},
    "moderate": {"en": "Moderate", "kn": "ಮಧ್ಯಮ", "hi": "मध्यम", "te": "మధ్యస్థం", "ta": "நடுத்தரம்"},
    "high": {"en": "High", "kn": "ಹೆಚ್ಚು", "hi": "उच्च", "te": "అధికం", "ta": "அதிகம்"},
    "critical": {"en": "Critical", "kn": "ಗಂಭೀರ", "hi": "गंभीर", "te": "తీవ్రమైన", "ta": "அவசர நிலை"},
}

_ISSUE_KEYWORDS = {
    "visible_trash_clog": [
        "plastic", "trash", "garbage", "waste", "debris", "leaves", "clog", "blocked", "block",
        "ಕಸ", "ಪ್ಲಾಸ್ಟಿಕ್", "ತಡೆ", "ಕಟ್ಟಿದೆ", "मुह", "कचरा", "प्लास्टिक", "जाम", "बंद",
        "చెత్త", "ప్లాస్టిక్", "అడ్డంకి", "పూడిక", "குப்பை", "பிளாஸ்டிக்", "அடைப்பு",
    ],
    "overflowing_grate": [
        "overflow", "overflowing", "spill", "grate", "manhole", "bubbling",
        "ಉಕ್ಕಿ", "ಜಾಲರಿ", "ओवरफ्लो", "उफन", "मैनहोल", "పొంగి", "మ్యాన్‌హోల్", "வழிந்து", "நிரம்பி",
    ],
    "structural_damage": [
        "broken", "collapsed", "crack", "damage", "slab", "missing cover",
        "ಮುರಿದಿದೆ", "ಹಾನಿ", "ಕಲ್ಲು", "टूटा", "क्षति", "ढक्कन", "విరిగిన", "పగులు", "ఉடைந்து", "சேதம்",
    ],
    "foul_odor_stagnation": [
        "smell", "stink", "odour", "odor", "stagnant", "mosquito",
        "ವಾಸನೆ", "ದುರ್ವಾಸನೆ", "ನಿಂತ", "बदबू", "गंध", "रुका", "దుర్వాసన", "దోమలు", "துர்நாற்றம்", "கொசு",
    ],
    "surface_waterlogging": [
        "water", "flood", "flooding", "waterlogging", "accumulating", "accumulated", "pooling", "street", "road",
        "ನೀರು", "ರಸ್ತೆ", "ಬೀದಿ", "ಜಲಾವೃತ", "ತುಂಬಿದೆ", "ನಿಂತಿದೆ",
        "पानी", "जलभराव", "सड़क", "गली", "भरा", "बाढ़",
        "నీరు", "వరద", "రోడ్డు", "వీధి", "నిలిచింది",
        "தண்ணீர்", "நீர்", "வெள்ளம்", "தெரு", "சாலை", "தேங்கி",
    ],
}

_CRITICAL_WORDS = [
    "chest", "knee", "entering house", "homes", "emergency", "severe", "heavy flood", "critical",
    "ಮನೆಗೆ", "ತುರ್ತು", "ಗಂಭೀರ", "ತೀವ್ರ", "ಘोर", "घर में", "आपात", "गंभीर",
    "ఇంట్లోకి", "తీవ్ర", "ప్రమాదం", "வீட்டிற்குள்", "அவசரம்", "கடுமையான",
]
_HIGH_WORDS = [
    "blocked", "overflow", "accumulating", "high", "urgent", "traffic", "school",
    "ತಡೆ", "ಕಟ್ಟಿದೆ", "ಉಕ್ಕಿ", "ಹೆಚ್ಚು", "ಜಲಾವೃತ", "जाम", "बंद", "उच्च", "ज्यादा",
    "అడ్డంకి", "పొంగి", "ఎక్కువ", "அடைப்பு", "நிரம்பி", "அதிக",
]


def _classify_transcript(transcript: str) -> tuple[str, str]:
    q = transcript.lower()
    issue_type = "surface_waterlogging"
    for candidate, kws in _ISSUE_KEYWORDS.items():
        if any(kw in q for kw in kws):
            issue_type = candidate
            break

    severity = "moderate"
    if any(kw in q for kw in _CRITICAL_WORDS):
        severity = "critical"
    elif any(kw in q for kw in _HIGH_WORDS):
        severity = "high"
    return issue_type, severity


def _match_location_from_text(db: Session, text: str) -> tuple[Drain | None, str | None]:
    q = text.lower()
    drains = db.query(Drain).all()
    zone_aliases = {
        "DRN-001": ["market square", "market", "ಮಾರುಕಟ್ಟೆ", "मार्केट", "మార్కెట్", "மார்க்கெட்"],
        "DRN-002": ["station road", "station", "ರೈಲು", "ಸ್ಟೇಷನ್", "स्टेशन", "స్టేషన్", "ஸ்டேஷன்"],
        "DRN-003": ["lowland", "slum", "ತಗ್ಗು", "निचला", "లోతట్టు", "தாழ்வான"],
        "DRN-004": ["canal", "vrishabha", "vrishabhavathi", "ಕಾಲುವೆ", "ವೃಷಭಾವತಿ", "नहर", "కాలువ", "கால்வாய்"],
        "DRN-005": ["tech park", "corridor", "ಟೆಕ್ ಪಾರ್ಕ್", "टेक पार्क", "టెక్ పార్క్", "டெக் பார்க்"],
        "DRN-006": ["riverfront", "nadi", "ನದಿ", "नदी", "నది", "நதி"],
        "DRN-007": ["school", "lane", "ಶಾಲೆ", "स्कूल", "పాఠశాల", "பள்ளி"],
        "DRN-008": ["north residential", "park gate", "ಉತ್ತರ", "उत्तरी", "ఉత్తర", "வடக்கு"],
    }
    for d in drains:
        if d.id.lower() in q or d.zone.lower() in q:
            return d, f"{d.zone} ({d.name})"
        for alias in zone_aliases.get(d.id, []):
            if alias in q:
                return d, d.zone
    return None, None


def understand_voice_report(
    db: Session,
    transcript: str,
    language: str = "en",
    location_text: str | None = None,
    latitude: float | None = None,
    longitude: float | None = None,
    drain_id: str | None = None,
) -> dict[str, Any]:
    """Understand a multilingual voice report and produce same-language readback & next-steps explanation."""
    raw = (transcript or "").strip()
    lang = detect_script_language(raw, fallback=language)
    speech_locale = SUPPORTED_LANGUAGES.get(lang, SUPPORTED_LANGUAGES["en"])["speech_locale"]

    if len(raw) < 3:
        empty_msgs = {
            "kn": "ಧ್ವನಿ ಸ್ಪಷ್ಟವಾಗಿ ದಾಖಲಾಗಲಿಲ್ಲ. ದಯವಿಟ್ಟು ಮೈಕ್ರೋಫೋನ್ ಒತ್ತಿ ಮತ್ತೊಮ್ಮೆ ಸ್ಪಷ್ಟವಾಗಿ ಮಾತನಾಡಿ.",
            "hi": "आवाज़ स्पष्ट रूप से रिकॉर्ड नहीं हो पाई। कृपया माइक दबाकर फिर से बोलें।",
            "te": "మీ మాట స్పష్టంగా నమోదు కాలేదు. దయచేసి మైక్ నొక్కి మళ్లీ స్పష్టంగా చెప్పండి.",
            "ta": "குரல் தெளிவாகப் பதிவாகவில்லை. தயவுசெய்து மைக் பொத்தானை அழுத்தி மீண்டும் தெளிவாகப் பேசவும்.",
            "en": "No clear speech was recognised. Please press the microphone and speak clearly, or retry.",
        }
        return {
            "valid": False,
            "detected_language": lang,
            "speech_locale": speech_locale,
            "error": empty_msgs[lang],
        }

    issue_type, severity = _classify_transcript(raw)
    issue_label = ISSUE_LABELS[issue_type][lang]
    sev_label = SEVERITY_LABELS[severity][lang]

    matched_drain: Drain | None = None
    location_source = "missing"
    inferred_location = (location_text or "").strip() or None

    if drain_id:
        matched_drain = db.query(Drain).filter(Drain.id == drain_id).first()
        if matched_drain:
            location_source = "drain_selected"
            inferred_location = inferred_location or f"{matched_drain.zone} ({matched_drain.name})"
    elif latitude is not None and longitude is not None:
        matched_drain, dist_km = find_nearest_drain(db, latitude, longitude, max_km=2.0)
        location_source = "gps"
        if matched_drain and not inferred_location:
            inferred_location = f"GPS ({latitude:.4f}, {longitude:.4f}) near {matched_drain.zone}"
        elif not inferred_location:
            inferred_location = f"GPS ({latitude:.4f}, {longitude:.4f})"
    else:
        matched_drain, hinted_zone = _match_location_from_text(db, f"{raw} {inferred_location or ''}")
        if matched_drain:
            location_source = "transcript_or_text"
            inferred_location = inferred_location or hinted_zone

    needs_location = inferred_location is None
    normalised_summary = (
        f"[Language: {lang.upper()}] {ISSUE_LABELS[issue_type]['en']} | "
        f"Severity: {severity.upper()} | Location: {inferred_location or 'Pending verbal/GPS confirmation'} | "
        f"Original transcript preserved verbatim."
    )

    loc_display = inferred_location or {
        "kn": "ಸ್ಥಳ ಇನ್ನೂ ಸ್ಪಷ್ಟವಾಗಿಲ್ಲ (ದಯವಿಟ್ಟು GPS ಅನುಮತಿ ನೀಡಿ ಅಥವಾ ಬೀದಿ ಹೆಸರನ್ನು ಸೇರಿಸಿ)",
        "hi": "स्थान अभी दर्ज नहीं है (कृपया GPS अनुमति दें या गली/मोहल्ले का नाम बताएं)",
        "te": "స్థలం ఇంకా గుర్తించబడలేదు (దయచేసి GPS అనుమతి ఇవ్వండి లేదా వీధి పేరు చెప్పండి)",
        "ta": "இடம் இன்னும் உறுதிப்படுத்தப்படவில்லை (தயவுசெய்து GPS அனுமதி அளிக்கவும் அல்லது தெரு பெயரைக் கூறவும்)",
        "en": "Location not yet identified (please allow GPS or add your street/area name)",
    }[lang]

    if lang == "kn":
        repeat_back = f"ನೀವು ಹೇಳಿದ್ದು: \"{raw}\". ಇದನ್ನು '{issue_label}' (ತೀವ್ರತೆ: {sev_label}) ಸಮಸ್ಯೆಯಾಗಿ ಗುರುತಿಸಲಾಗಿದೆ. ಸ್ಥಳ: {loc_display}."
        next_steps = (
            "ಮುಂದಿನ ಹಂತ: ನೀವು ದೃಢೀಕರಿಸಿದ ನಂತರ VRISHABHA ನಿಮ್ಮ ಮೂಲ ಕನ್ನಡ ವರದಿ ಮತ್ತು ಸ್ಥಳವನ್ನು ಸುರಕ್ಷಿತವಾಗಿ ಉಳಿಸುತ್ತದೆ, "
            "ಚರಂಡಿ ಪ್ರವಾಹ ಅಪಾಯದ ಮಟ್ಟವನ್ನು ನವೀಕರಿಸುತ್ತದೆ ಮತ್ತು ಪರಿಶೀಲನೆಗಾಗಿ ನಗರಸಭೆ ನಿರ್ವಾಹಕರಿಗೆ ಕಳುಹಿಸುತ್ತದೆ. "
            "ಸದ್ಯ ಇದು 'Submitted' ಸ್ಥಿತಿಯಲ್ಲಿ ದಾಖಲಾಗುತ್ತದೆ; ಅಧಿಕೃತ ತಂಡ ಪರಿಶೀಲಿಸಿ ಕ್ರಮ ಕೈಗೊಳ್ಳುತ್ತದೆ."
        )
    elif lang == "hi":
        repeat_back = f"आपने कहा: \"{raw}\"। इसे '{issue_label}' (गंभीरता: {sev_label}) समस्या के रूप में समझा गया है। स्थान: {loc_display}।"
        next_steps = (
            "अगला कदम: आपकी पुष्टि के बाद VRISHABHA आपकी मूल हिंदी रिपोर्ट और स्थान को डेटाबेस में सुरक्षित करेगा, "
            "जलभराव जोखिम स्कोर का आकलन करेगा और निरीक्षण के लिए नगर निगम अधिकारी को भेजेगा। "
            "सबमिट करने पर रिपोर्ट 'Submitted' स्थिति में दर्ज होगी; अधिकारी समीक्षा के बाद टीम भेजेंगे।"
        )
    elif lang == "te":
        repeat_back = f"మీరు చెప్పింది: \"{raw}\". దీనిని '{issue_label}' (తీవ్రత: {sev_label}) సమస్యగా గుర్తించాము. స్థలం: {loc_display}."
        next_steps = (
            "తదుపరి చర్యలు: మీరు నిర్ధారించిన తర్వాత VRISHABHA మీ తెలుగు నివేదిక మరియు స్థలాన్ని సేవ్ చేస్తుంది, "
            "వరద ప్రమాద అంచనాను నవీకరిస్తుంది మరియు సమీక్ష కోసం మున్సిపల్ అధికారికి పంపుతుంది. "
            "సమర్పించిన తర్వాత నివేదిక 'Submitted' స్థితిలో ఉంటుంది; అధికారి తనిఖీ చేసి తదుపరి చర్య తీసుకుంటారు."
        )
    elif lang == "ta":
        repeat_back = f"நீங்கள் கூறியது: \"{raw}\". இது '{issue_label}' (தீவிரம்: {sev_label}) பிரச்சனையாக அடையாளம் காணப்பட்டது. இடம்: {loc_display}."
        next_steps = (
            "அடுத்த கட்டம்: நீங்கள் உறுதிப்படுத்திய பிறகு VRISHABHA உங்கள் தமிழ் புகாரையும் இடத்தையும் சேமிக்கும், "
            "வடிகால் வெள்ள அபாய மதிப்பீட்டைப் புதுப்பிக்கும் மற்றும் ஆய்விற்காக நகராட்சி நிர்வாகிக்கு அனுப்பும். "
            "சமர்ப்பித்தவுடன் நிலை 'Submitted' எனப் பதிவாகும்; அதிகாரி பரிசீலித்து நடவடிக்கை எடுப்பார்."
        )
    else:
        repeat_back = f"I heard: \"{raw}\". I understood this as '{issue_label}' (severity: {sev_label}). Location: {loc_display}."
        next_steps = (
            "What VRISHABHA will do next: Once you confirm, I will save your original transcript and location, "
            "associate it with the drainage network risk engine, and route it for review by the responsible municipal authority. "
            "Submitting records the report as Submitted; an administrator must acknowledge and assign maintenance."
        )

    return {
        "valid": True,
        "detected_language": lang,
        "speech_locale": speech_locale,
        "transcript": raw,
        "issue_type": issue_type,
        "issue_label": issue_label,
        "severity_reported": severity,
        "severity_label": sev_label,
        "matched_drain_id": matched_drain.id if matched_drain else None,
        "matched_drain_name": matched_drain.name if matched_drain else None,
        "inferred_location": inferred_location,
        "location_source": location_source,
        "needs_location_clarification": needs_location,
        "normalised_summary": normalised_summary,
        "repeat_back_speech": repeat_back,
        "next_steps_speech": next_steps,
    }


def analyze_uploaded_images(image_paths: list[Path]) -> dict[str, Any] | None:
    """
    Inspect uploaded report photos using OpenCV edge/surface cues as supporting evidence only.
    Never claims definitive blockage proof from imagery alone.
    """
    if not image_paths:
        return None
    try:
        import cv2
        import numpy as np
    except Exception:
        return {
            "analyzed_count": len(image_paths),
            "observation": "Images archived safely for human visual inspection (OpenCV analyser unavailable).",
            "requires_human_verification": True,
            "is_definitive_proof": False,
        }

    dark_ratios: list[float] = []
    edge_densities: list[float] = []
    for path in image_paths:
        img = cv2.imread(str(path))
        if img is None:
            continue
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        dark_ratio = float(np.mean(gray < 95))
        edges = cv2.Canny(gray, 60, 150)
        edge_density = float(np.mean(edges > 0))
        dark_ratios.append(dark_ratio)
        edge_densities.append(edge_density)

    if not dark_ratios:
        return None

    avg_dark = round(sum(dark_ratios) / len(dark_ratios), 3)
    avg_edges = round(sum(edge_densities) / len(edge_densities), 3)
    cues: list[str] = []
    if avg_dark >= 0.35:
        cues.append("dark pooled surface / standing water sheen cue")
    if avg_edges >= 0.08:
        cues.append("high surface texture / possible debris clutter cue")
    if not cues:
        cues.append("general street/drain surface visibility captured")

    return {
        "analyzed_count": len(dark_ratios),
        "dark_surface_ratio": avg_dark,
        "texture_edge_density": avg_edges,
        "visual_cues": cues,
        "observation": f"Supporting visual cues across {len(dark_ratios)} photo(s): {', '.join(cues)}.",
        "requires_human_verification": True,
        "is_definitive_proof": False,
    }
