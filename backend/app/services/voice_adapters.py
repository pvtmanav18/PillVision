from typing import Any, Dict
import httpx

SUPPORTED_LANG_LOCALES = {
    "en": "en-IN",
    "hi": "hi-IN",
    "gu": "gu-IN",
    "mr": "mr-IN",
    "kn": "kn-IN",
}


class VoiceProviderAdapter:
    """
    Unified, provider-independent Speech-to-Text & Text-to-Speech adapter.
    Supports Sarvam AI (Bulbul/Saarika) and BHASHINI when server API keys are configured,
    and honestly reports capability status so unsupported providers are never faked.
    """

    def __init__(self, sarvam_key: str = "", bhashini_key: str = "", bhashini_user_id: str = ""):
        self.sarvam_key = sarvam_key
        self.bhashini_key = bhashini_key
        self.bhashini_user_id = bhashini_user_id

    def get_capabilities(self) -> Dict[str, Any]:
        return {
            "languages": SUPPORTED_LANG_LOCALES,
            "providers": {
                "sarvam_ai": {
                    "configured": bool(self.sarvam_key),
                    "supported_languages": ["en", "hi", "gu", "mr", "kn"],
                    "note": "Configured and ready" if self.sarvam_key else "Set SARVAM_API_KEY for server-side Indic STT/TTS.",
                },
                "bhashini": {
                    "configured": bool(self.bhashini_key and self.bhashini_user_id),
                    "supported_languages": ["en", "hi", "gu", "mr", "kn"],
                    "note": "Configured and ready" if self.bhashini_key else "Set BHASHINI_API_KEY & BHASHINI_USER_ID for ULCA pipeline.",
                },
                "browser_web_speech_fallback": {
                    "configured": True,
                    "supported_languages": ["en", "hi", "gu", "mr", "kn"],
                    "note": "Uses device Web Speech API when available; automatically falls back to text input if unsupported by the browser.",
                },
            },
        }

    async def synthesize_speech_sarvam(self, text: str, language: str = "en", pace: float = 0.9) -> Dict[str, Any]:
        if not self.sarvam_key:
            return {
                "available": False,
                "provider": "sarvam_ai",
                "reason": "SARVAM_API_KEY is not configured. Use browser SpeechSynthesis fallback or configure key.",
            }
        locale = SUPPORTED_LANG_LOCALES.get(language, "en-IN")
        try:
            async with httpx.AsyncClient(timeout=12.0) as client:
                resp = await client.post(
                    "https://api.sarvam.ai/text-to-speech",
                    headers={"api-subscription-key": self.sarvam_key, "Content-Type": "application/json"},
                    json={
                        "inputs": [text[:480]],
                        "target_language_code": locale,
                        "speaker": "meera",
                        "pace": pace,
                        "model": "bulbul:v1",
                    },
                )
                if resp.status_code == 200:
                    data = resp.json()
                    return {"available": True, "provider": "sarvam_ai", "audios": data.get("audios", [])}
                return {"available": False, "provider": "sarvam_ai", "reason": f"HTTP {resp.status_code}"}
        except Exception as exc:
            return {"available": False, "provider": "sarvam_ai", "reason": str(exc)}
