import os
from fastapi import APIRouter, Depends, File, Form, UploadFile
import httpx
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import AssistantQueryRequest
from app.services.assistant import SUPPORTED_LANGUAGES, answer_assistant_query

router = APIRouter(prefix="/api/assistant", tags=["Multilingual AI Assistant"])


@router.get("/languages")
def get_supported_languages():
    return {
        "languages": [
            {"code": code, **meta} for code, meta in SUPPORTED_LANGUAGES.items()
        ],
        "llm_configured": bool(os.getenv("OPENAI_API_KEY") or os.getenv("GEMINI_API_KEY")),
        "speech_backend_configured": bool(os.getenv("OPENAI_API_KEY")),
    }


@router.post("/query")
async def query_assistant(payload: AssistantQueryRequest, db: Session = Depends(get_db)):
    return await answer_assistant_query(
        db=db,
        message=payload.message,
        language=payload.language,
        focus_drain_id=payload.drain_id,
        focus_report_id=payload.report_id,
        focus_alert_id=payload.alert_id,
        current_view=payload.current_view,
        active_scenario=payload.active_scenario,
    )


@router.post("/transcribe")
async def transcribe_audio(
    language: str = Form(default="en"),
    audio: UploadFile = File(...),
):
    """
    Transcribe uploaded voice audio via OpenAI Whisper when OPENAI_API_KEY is configured.
    Never fakes transcription if no backend STT key is configured.
    """
    openai_key = os.getenv("OPENAI_API_KEY")
    if not openai_key:
        return {
            "available": False,
            "transcript": None,
            "fallback": "browser_speech_api",
            "message": "Server STT API key (OPENAI_API_KEY) is not configured; using browser Web Speech API when supported.",
        }

    audio_bytes = await audio.read()
    try:
        async with httpx.AsyncClient(timeout=25.0) as client:
            resp = await client.post(
                "https://api.openai.com/v1/audio/transcriptions",
                headers={"Authorization": f"Bearer {openai_key}"},
                data={"model": "whisper-1", "language": language},
                files={"file": (audio.filename or "voice.webm", audio_bytes, audio.content_type or "audio/webm")},
            )
            if resp.status_code == 200:
                return {
                    "available": True,
                    "transcript": resp.json().get("text", ""),
                    "provider": "openai_whisper",
                }
            return {
                "available": False,
                "transcript": None,
                "fallback": "browser_speech_api",
                "message": f"Transcription service returned HTTP {resp.status_code}.",
            }
    except Exception as exc:
        return {
            "available": False,
            "transcript": None,
            "fallback": "browser_speech_api",
            "message": f"Transcription request failed: {exc}",
        }
