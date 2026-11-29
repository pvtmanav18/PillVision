"""
voice_engine.py — Self-contained TTS + STT for the prototype.

Priority chain:
  TTS: 1) Sarvam AI Bulbul (needs SARVAM_API_KEY)
       2) Returns use_browser_tts=True  → frontend falls back to browser SpeechSynthesis

  STT: 1) Sarvam AI Saarika (needs SARVAM_API_KEY)
       2) Returns use_browser=True      → frontend uses Web Speech API (already wired)

No heavy local models are needed. The app starts and runs voice features
out-of-the-box if the key is set, and gracefully degrades to the browser
speech engine if not.
"""

import base64
import hashlib
import io
import os
import uuid
import wave
from typing import Any, Dict, Optional

import httpx

SARVAM_TTS_URL = "https://api.sarvam.ai/text-to-speech"
SARVAM_STT_URL = "https://api.sarvam.ai/speech-to-text"

SARVAM_LANG_LOCALES: Dict[str, str] = {
    "en": "en-IN",
    "hi": "hi-IN",
    "gu": "gu-IN",
    "mr": "mr-IN",
    "kn": "kn-IN",
    "ta": "ta-IN",
    "te": "te-IN",
    "ml": "ml-IN",
    "bn": "bn-IN",
    "pa": "pa-IN",
}

# Sarvam speaker names for each voice ID used by the frontend
SARVAM_SPEAKERS: Dict[str, str] = {
    "charvi": "meera",   # closest feminine Indian voice
    "satvik": "yuv",
    "ahana":  "meera",
    "anirban": "yuv",
    "vaidehi": "meera",
    "nakul": "yuv",
    "malini": "meera",
    "vasant": "yuv",
    "jahnavi": "meera",
    "siddhant": "yuv",
}


def _sarvam_key() -> str:
    return (os.environ.get("SARVAM_API_KEY") or "").strip()


def _upload_dir() -> str:
    d = os.environ.get("UPLOAD_DIR", "./backend/uploads")
    os.makedirs(d, exist_ok=True)
    return d


def _cache_key(text: str, language: str, voice: str) -> str:
    h = hashlib.md5(f"{text}::{language}::{voice}".encode()).hexdigest()[:12]
    return f"tts_{language}_{voice}_{h}.wav"


def synthesize_speech(
    text: str,
    language: str = "en",
    voice: str = "charvi",
    upload_dir: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Synthesize speech for `text`.

    Returns one of:
      {"audio_url": "/uploads/tts_<hash>.wav", "voice_used": voice, "provider": "sarvam_ai"}
      {"use_browser_tts": True, "voice_used": voice, "provider": "browser"}
    """
    key = _sarvam_key()
    udir = upload_dir or _upload_dir()
    fname = _cache_key(text, language, voice)
    fpath = os.path.join(udir, fname)

    # Serve from cache if already synthesized
    if os.path.exists(fpath) and os.path.getsize(fpath) > 44:
        return {
            "audio_url": f"/uploads/{fname}",
            "voice_used": voice,
            "provider": "sarvam_ai_cached",
        }

    if not key:
        return {"use_browser_tts": True, "voice_used": voice, "provider": "browser"}

    locale = SARVAM_LANG_LOCALES.get(language, "en-IN")
    speaker = SARVAM_SPEAKERS.get(voice, "meera")

    try:
        resp = httpx.post(
            SARVAM_TTS_URL,
            headers={"api-subscription-key": key, "Content-Type": "application/json"},
            json={
                "inputs": [text[:500]],
                "target_language_code": locale,
                "speaker": speaker,
                "pace": 0.9,
                "enable_preprocessing": True,
                "model": "bulbul:v1",
            },
            timeout=15.0,
        )
        if resp.status_code == 200:
            data = resp.json()
            audios = data.get("audios", [])
            if audios:
                audio_b64 = audios[0]
                wav_bytes = base64.b64decode(audio_b64)
                with open(fpath, "wb") as f:
                    f.write(wav_bytes)
                return {
                    "audio_url": f"/uploads/{fname}",
                    "voice_used": voice,
                    "provider": "sarvam_ai",
                }
        # API error — degrade gracefully
        return {"use_browser_tts": True, "voice_used": voice, "provider": "browser",
                "reason": f"Sarvam HTTP {resp.status_code}"}
    except Exception as exc:
        return {"use_browser_tts": True, "voice_used": voice, "provider": "browser",
                "reason": str(exc)}


def transcribe_audio(
    audio_bytes: bytes,
    language: str = "en",
    filename: str = "voice_query.wav",
) -> Dict[str, Any]:
    """
    Transcribe audio bytes to text.

    Returns one of:
      {"transcript": "...", "detected_language": "en", "provider": "sarvam_ai"}
      {"transcript": "", "use_browser": True, "provider": "browser"}
    """
    key = _sarvam_key()
    if not key:
        return {"transcript": "", "use_browser": True, "provider": "browser",
                "language": language}

    locale = SARVAM_LANG_LOCALES.get(language, "en-IN")
    if language == "auto":
        locale = "hi-IN"  # Sarvam auto-detects better from Hindi default

    try:
        resp = httpx.post(
            SARVAM_STT_URL,
            headers={"api-subscription-key": key},
            files={"file": (filename, io.BytesIO(audio_bytes), "audio/wav")},
            data={
                "language_code": locale,
                "model": "saarika:v2",
                "with_timestamps": "false",
            },
            timeout=20.0,
        )
        if resp.status_code == 200:
            data = resp.json()
            transcript = (data.get("transcript") or "").strip()
            detected = data.get("language_code", locale).split("-")[0].lower()
            return {
                "transcript": transcript,
                "detected_language": detected,
                "language": language,
                "provider": "sarvam_ai",
            }
        return {"transcript": "", "use_browser": True, "provider": "browser",
                "language": language, "reason": f"Sarvam HTTP {resp.status_code}"}
    except Exception as exc:
        return {"transcript": "", "use_browser": True, "provider": "browser",
                "language": language, "reason": str(exc)}
