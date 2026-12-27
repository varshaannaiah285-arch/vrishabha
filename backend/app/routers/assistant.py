import base64
import os
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
import httpx
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.schemas import AssistantQueryRequest, VoiceReportUnderstandRequest
from app.services.assistant import SUPPORTED_LANGUAGES, answer_assistant_query
from app.services.auth import get_optional_current_user
from app.services.intelligence import find_nearest_drain
from app.services.voice_reporting import understand_voice_report

router = APIRouter(prefix="/api/assistant", tags=["Multilingual AI Assistant"])


def _get_configured_stt_keys() -> dict[str, str]:
    keys: dict[str, str] = {}
    for name in ("OPENAI_API_KEY", "GEMINI_API_KEY", "GROQ_API_KEY"):
        val = (os.getenv(name) or "").strip()
        if val and not val.startswith("your_"):
            keys[name] = val
    return keys


@router.get("/languages")
def get_supported_languages():
    keys = _get_configured_stt_keys()
    configured = bool(keys)
    return {
        "languages": [
            {"code": code, **meta} for code, meta in SUPPORTED_LANGUAGES.items()
        ],
        "llm_configured": configured,
        "speech_backend_configured": configured,
        "configured_providers": list(keys.keys()),
    }


@router.post("/understand-report")
def understand_voice_report_endpoint(
    payload: VoiceReportUnderstandRequest,
    db: Session = Depends(get_db),
):
    return understand_voice_report(
        db=db,
        transcript=payload.transcript,
        language=payload.language,
        location_text=payload.location_text,
        latitude=payload.latitude,
        longitude=payload.longitude,
        drain_id=payload.drain_id,
    )


@router.post("/query")
async def query_assistant(
    payload: AssistantQueryRequest,
    current_user: User | None = Depends(get_optional_current_user),
    db: Session = Depends(get_db),
):
    return await answer_assistant_query(
        db=db,
        message=payload.message,
        language=payload.language,
        focus_drain_id=payload.drain_id,
        focus_report_id=payload.report_id,
        focus_alert_id=payload.alert_id,
        current_view=payload.current_view,
        active_scenario=payload.active_scenario,
        current_user=current_user,
    )


@router.post("/transcribe")
async def transcribe_audio(
    language: str = Form(default="en"),
    audio: UploadFile = File(...),
):
    """
    Transcribe uploaded voice audio via OpenAI Whisper, Groq Whisper, or Gemini multimodal audio when configured.
    Never fakes transcription if no backend STT key is configured.
    """
    keys = _get_configured_stt_keys()
    openai_key = keys.get("OPENAI_API_KEY", "")
    gemini_key = keys.get("GEMINI_API_KEY", "")
    groq_key = keys.get("GROQ_API_KEY", "")
    if not (openai_key or gemini_key or groq_key):
        return {
            "available": False,
            "transcript": None,
            "fallback": "browser_speech_api",
            "message": "Server STT API key (OPENAI_API_KEY, GEMINI_API_KEY, or GROQ_API_KEY) is not configured; using browser Web Speech API when supported or manual text entry.",
        }

    audio_bytes = await audio.read()
    clean_mime = (audio.content_type or "audio/webm").split(";")[0].strip() or "audio/webm"
    provider_errors: list[str] = []
    try:
        if openai_key:
            async with httpx.AsyncClient(timeout=25.0) as client:
                resp = await client.post(
                    "https://api.openai.com/v1/audio/transcriptions",
                    headers={"Authorization": f"Bearer {openai_key}"},
                    data={"model": "whisper-1", "language": language},
                    files={"file": (audio.filename or "voice.webm", audio_bytes, clean_mime)},
                )
                if resp.status_code == 200:
                    return {
                        "available": True,
                        "transcript": resp.json().get("text", ""),
                        "provider": "openai_whisper",
                    }
                provider_errors.append(f"OpenAI HTTP {resp.status_code}")

        if groq_key:
            async with httpx.AsyncClient(timeout=25.0) as client:
                resp = await client.post(
                    "https://api.groq.com/openai/v1/audio/transcriptions",
                    headers={"Authorization": f"Bearer {groq_key}"},
                    data={"model": os.getenv("VRISHABHA_GROQ_STT_MODEL", "whisper-large-v3-turbo"), "language": language},
                    files={"file": (audio.filename or "voice.webm", audio_bytes, clean_mime)},
                )
                if resp.status_code == 200:
                    return {
                        "available": True,
                        "transcript": resp.json().get("text", ""),
                        "provider": "groq_whisper",
                    }
                provider_errors.append(f"Groq HTTP {resp.status_code}")

        if gemini_key:
            model = os.getenv("VRISHABHA_GEMINI_MODEL", "gemini-2.0-flash")
            b64 = base64.b64encode(audio_bytes).decode("ascii")
            lang_name = SUPPORTED_LANGUAGES.get(language, SUPPORTED_LANGUAGES["en"])["name"]
            async with httpx.AsyncClient(timeout=25.0) as client:
                resp = await client.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={gemini_key}",
                    json={
                        "contents": [
                            {
                                "parts": [
                                    {"text": f"Transcribe the spoken audio verbatim in its original script ({lang_name} or mixed speech). Return ONLY the transcript text."},
                                    {"inlineData": {"mimeType": clean_mime, "data": b64}},
                                ]
                            }
                        ]
                    },
                )
                if resp.status_code == 200:
                    txt = resp.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
                    return {
                        "available": True,
                        "transcript": txt,
                        "provider": "gemini_audio",
                    }
                provider_errors.append(f"Gemini HTTP {resp.status_code}")

        detail = f" ({', '.join(provider_errors)})" if provider_errors else ""
        return {
            "available": False,
            "transcript": None,
            "fallback": "browser_speech_api",
            "message": f"Configured speech transcription service failed to return a transcript{detail}.",
        }
    except Exception as exc:
        return {
            "available": False,
            "transcript": None,
            "fallback": "browser_speech_api",
            "message": f"Transcription request failed: {exc}",
        }


@router.get("/reverse-geocode")
async def reverse_geocode_coords(
    lat: float = Query(..., ge=-90.0, le=90.0),
    lon: float = Query(..., ge=-180.0, le=180.0),
    db: Session = Depends(get_db),
):
    """
    Resolve real device GPS coordinates to a readable street/area address via OpenStreetMap Nominatim,
    plus closest prototype catchment node if nearby. Never fabricates GPS coordinates.
    """
    matched_drain, dist_km = find_nearest_drain(db, lat, lon, max_km=3.0)
    nearest_info = (
        {
            "drain_id": matched_drain.id,
            "name": matched_drain.name,
            "zone": matched_drain.zone,
            "distance_km": round(dist_km, 2),
        }
        if matched_drain
        else None
    )

    reverse_url = (os.getenv("REVERSE_GEOCODE_URL") or "https://nominatim.openstreetmap.org/reverse").strip()
    user_agent = (os.getenv("REVERSE_GEOCODE_USER_AGENT") or "VRISHABHA-Drainage-Intelligence/1.0").strip()

    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(
                reverse_url,
                params={"format": "jsonv2", "lat": lat, "lon": lon, "zoom": 17, "addressdetails": 1},
                headers={"User-Agent": user_agent},
            )
            if resp.status_code == 200:
                payload = resp.json()
                addr_parts = payload.get("address") or {}
                concise_tokens = [
                    addr_parts.get("road") or addr_parts.get("pedestrian") or addr_parts.get("amenity"),
                    addr_parts.get("neighbourhood") or addr_parts.get("suburb") or addr_parts.get("city_district"),
                    addr_parts.get("city") or addr_parts.get("town") or addr_parts.get("state_district"),
                ]
                short_label = ", ".join([t for t in concise_tokens if t]) or payload.get("display_name")
                if short_label:
                    return {
                        "resolved": True,
                        "address": payload.get("display_name") or short_label,
                        "short_label": short_label,
                        "latitude": lat,
                        "longitude": lon,
                        "nearest_drain": nearest_info,
                        "provider": "nominatim_osm",
                    }
    except Exception:
        pass

    return {
        "resolved": False,
        "address": None,
        "short_label": None,
        "latitude": lat,
        "longitude": lon,
        "nearest_drain": nearest_info,
        "provider": "coordinates_only",
    }
