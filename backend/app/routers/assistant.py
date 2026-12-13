import base64
import os
from fastapi import APIRouter, Depends, File, Form, UploadFile
import httpx
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.schemas import AssistantQueryRequest, VoiceReportUnderstandRequest
from app.services.assistant import SUPPORTED_LANGUAGES, answer_assistant_query
from app.services.auth import get_optional_current_user
from app.services.voice_reporting import understand_voice_report

router = APIRouter(prefix="/api/assistant", tags=["Multilingual AI Assistant"])


def _get_configured_stt_keys() -> tuple[str, str]:
    openai_key = (os.getenv("OPENAI_API_KEY") or "").strip()
    gemini_key = (os.getenv("GEMINI_API_KEY") or "").strip()
    if openai_key.startswith("your_"):
        openai_key = ""
    if gemini_key.startswith("your_"):
        gemini_key = ""
    return openai_key, gemini_key


@router.get("/languages")
def get_supported_languages():
    openai_key, gemini_key = _get_configured_stt_keys()
    configured = bool(openai_key or gemini_key)
    return {
        "languages": [
            {"code": code, **meta} for code, meta in SUPPORTED_LANGUAGES.items()
        ],
        "llm_configured": configured,
        "speech_backend_configured": configured,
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
    Transcribe uploaded voice audio via OpenAI Whisper or Gemini multimodal audio when configured.
    Never fakes transcription if no backend STT key is configured.
    """
    openai_key = (os.getenv("OPENAI_API_KEY") or "").strip()
    gemini_key = (os.getenv("GEMINI_API_KEY") or "").strip()
    if openai_key.startswith("your_"):
        openai_key = ""
    if gemini_key.startswith("your_"):
        gemini_key = ""
    if not openai_key and not gemini_key:
        return {
            "available": False,
            "transcript": None,
            "fallback": "browser_speech_api",
            "message": "Server STT API key (OPENAI_API_KEY or GEMINI_API_KEY) is not configured; using browser Web Speech API when supported.",
        }

    audio_bytes = await audio.read()
    clean_mime = (audio.content_type or "audio/webm").split(";")[0].strip()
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
        return {
            "available": False,
            "transcript": None,
            "fallback": "browser_speech_api",
            "message": "Configured speech transcription service failed to return a transcript.",
        }
    except Exception as exc:
        return {
            "available": False,
            "transcript": None,
            "fallback": "browser_speech_api",
            "message": f"Transcription request failed: {exc}",
        }
