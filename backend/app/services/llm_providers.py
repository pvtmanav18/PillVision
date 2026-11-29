from typing import Any, Dict, Optional
import httpx


class LLMProviderAdapter:
    """
    Provider-independent LLM adapter:
    - Primary fast conversational inference: Groq (via langchain_groq.ChatGroq)
    - Secondary reasoning / multimodal vision: Gemini (via langchain_google_genai.ChatGoogleGenerativeAI)
    - Source discovery helper: SerpAPI (never used as authoritative medical truth)
    Falls back cleanly when API keys are absent, reporting provider status honestly.
    """

    def __init__(self, groq_key: str = "", gemini_key: str = "", serpapi_key: str = ""):
        self.groq_key = groq_key
        self.gemini_key = gemini_key
        self.serpapi_key = serpapi_key

    def provider_status(self) -> Dict[str, Any]:
        return {
            "groq_configured": bool(self.groq_key),
            "gemini_configured": bool(self.gemini_key),
            "serpapi_configured": bool(self.serpapi_key),
            "active_mode": "groq_primary" if self.groq_key else ("gemini_secondary" if self.gemini_key else "verified_rag_deterministic"),
        }

    def get_chat_model(self, prefer_gemini: bool = False, model_name: Optional[str] = None):
        if prefer_gemini and self.gemini_key:
            from langchain_google_genai import ChatGoogleGenerativeAI
            return ChatGoogleGenerativeAI(model="gemini-2.0-flash", google_api_key=self.gemini_key, temperature=0.3)
        if self.groq_key:
            from langchain_groq import ChatGroq
            return ChatGroq(
                model=model_name or "llama-3.3-70b-versatile",
                api_key=self.groq_key,
                temperature=0.4,
                timeout=12.0,
                max_retries=1,
            )
        if self.gemini_key:
            from langchain_google_genai import ChatGoogleGenerativeAI
            return ChatGoogleGenerativeAI(model="gemini-2.0-flash", google_api_key=self.gemini_key, temperature=0.3)
        return None

    async def discover_official_sources(self, medicine_name: str) -> Dict[str, Any]:
        """Uses SerpAPI only to discover candidate official references (WHO/CDSCO/NHS), never as medical truth."""
        if not self.serpapi_key:
            return {"configured": False, "results": []}
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.get(
                    "https://serpapi.com/search.json",
                    params={
                        "q": f"{medicine_name} site:who.int OR site:cdsco.gov.in OR site:nhs.uk",
                        "api_key": self.serpapi_key,
                        "num": 3,
                    },
                )
                if resp.status_code == 200:
                    organic = resp.json().get("organic_results", [])
                    return {
                        "configured": True,
                        "results": [{"title": r.get("title"), "link": r.get("link")} for r in organic[:3]],
                    }
                return {"configured": True, "results": []}
        except Exception:
            return {"configured": True, "results": []}
