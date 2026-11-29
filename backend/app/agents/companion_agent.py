import logging
from typing import Any, Dict, List, Optional
from backend.app.agents.language_agent import translate_companion_text
from backend.app.agents.prompts import (
    COMPANION_PROMPT_TEMPLATE,
    ROUTINE_REWRITE_PROMPT_TEMPLATE,
    get_language_display_name,
    get_persona_instruction,
)
from backend.app.services.llm_providers import LLMProviderAdapter

logger = logging.getLogger(__name__)


class ConversationCompanionAgent:
    """Formats warm, clear, adaptive responses using Groq/Gemini when available, or deterministic RAG synthesis."""

    def __init__(self, llm_adapter: LLMProviderAdapter):
        self.llm_adapter = llm_adapter

    def _invoke_with_fallback(self, template, payload: Dict[str, Any]) -> Optional[str]:
        candidates: List[Optional[str]] = [None]
        if getattr(self.llm_adapter, "groq_key", ""):
            candidates.append("llama-3.1-8b-instant")

        for model_override in candidates:
            try:
                chat_model = (
                    self.llm_adapter.get_chat_model(model_name=model_override)
                    if model_override is not None
                    else self.llm_adapter.get_chat_model()
                )
            except TypeError:
                chat_model = self.llm_adapter.get_chat_model()
            if chat_model is None:
                return None
            try:
                chain = template | chat_model
                ai_msg = chain.invoke(payload)
                content = str(ai_msg.content).strip()
                if content:
                    return content
            except Exception as exc:
                logger.warning("Companion LLM call failed (model=%s): %s", model_override or "default", exc)
        return None

    def polish_grounded_reply(
        self,
        question: str,
        factual_summary: str,
        language: str,
        persona: str = "family",
        user_name: str = "friend",
        explanation_style: str = "concise",
    ) -> Optional[str]:
        """Use Groq (when configured) to turn verified schedule/inventory/chat facts into warm human conversation."""
        if not (factual_summary or "").strip():
            return None
        return self._invoke_with_fallback(
            ROUTINE_REWRITE_PROMPT_TEMPLATE,
            {
                "language": language,
                "language_name": get_language_display_name(language),
                "persona_label": persona or "family member",
                "persona_instruction": get_persona_instruction(persona),
                "user_name": user_name or "friend",
                "question": question,
                "factual_summary": factual_summary,
                "explanation_style": explanation_style,
            },
        )

    def compose_response(
        self,
        question: str,
        language: str,
        rag_result: Dict[str, Any],
        explanation_style: str = "concise",
        persona: str = "family",
        user_name: str = "friend",
        user_context: str = "",
    ) -> Dict[str, str]:
        if not rag_result.get("found"):
            unavailable = {
                "en": "I don't have verified clinical reference data for this medicine yet, so I won't guess. Please confirm its details with your doctor, pharmacist, or printed leaflet.",
                "hi": "मेरे पास इस दवाई की सत्यापित जानकारी अभी उपलब्ध नहीं है, इसलिए मैं अनुमान नहीं लगाऊँगा। कृपया डॉक्टर या फार्मासिस्ट से पूछें।",
                "gu": "મારી પાસે આ દવાની ચકાસાયેલ માહિતી ઉપલબ્ધ નથી, તેથી હું અંદાજ નહીં લગાવું. કૃપા કરીને ડોક્ટરને પૂછો.",
                "mr": "माझ्याकडे या औषधाची पडताळलेली माहिती नाही, त्यामुळे मी अंदाज बांधणार नाही. कृपया डॉक्टरांशी संपर्क साधा.",
                "kn": "ಈ ಔಷಧಿಯ ಬಗ್ಗೆ ಪರಿಶೀಲಿಸಿದ ಮಾಹಿತಿ ನನ್ನ ಬಳಿ ಇಲ್ಲ, ಆದ್ದರಿಂದ ನಾನು ಊಹಿಸುವುದಿಲ್ಲ. ದಯವಿಟ್ಟು ವೈದ್ಯರನ್ನು ಕೇಳಿ.",
            }
            msg = unavailable.get(language) or translate_companion_text(unavailable["en"], language)
            return {"answer": msg, "concise_summary": msg}

        med = rag_result["medicine"]
        chunks = rag_result["chunks"]
        sources = rag_result["sources"]
        verified_context = "\n".join(f"- {c['section'].upper()}: {c['text']}" for c in chunks)

        content = self._invoke_with_fallback(
            COMPANION_PROMPT_TEMPLATE,
            {
                "language": language,
                "language_name": get_language_display_name(language),
                "persona_instruction": get_persona_instruction(persona),
                "user_name": user_name or "friend",
                "explanation_style": explanation_style,
                "question": question,
                "user_context": user_context or "No personal schedule context needed.",
                "verified_context": verified_context,
                "sources": ", ".join(sources),
            },
        )
        if content:
            first_line = content.splitlines()[0]
            return {"answer": content, "concise_summary": first_line[:240]}

        # Deterministic RAG-grounded response when external LLM keys are not configured
        by_sec = {c["section"]: c["text"] for c in chunks}
        q_low = question.lower()
        header = f"{med['brand_name']} ({med['generic_name']} {med['strength']})"

        if explanation_style == "concise":
            if any(w in q_low for w in ["side effect", "precaution", "नुकसान", "સાવધાની", "काळजी", "ಅಡ್ಡಪರಿಣಾಮ"]):
                body = f"{by_sec.get('precautions', '')} {by_sec.get('side_effects', '')}"
            elif any(w in q_low for w in ["how", "work", "कैसे", "કેવી રીતે", "कसे", "ಹೇಗೆ"]):
                body = f"{by_sec.get('mechanism', '')} ({by_sec.get('ingredients', '')})"
            else:
                body = f"{by_sec.get('uses', '')} {by_sec.get('precautions', '').split('.')[0]}."
            body_text = body.strip()
            if language != "en" and body_text:
                body_text = translate_companion_text(body_text, language)
            summary = f"{header}: {body_text}"
            return {"answer": summary, "concise_summary": summary[:220]}

        detailed_en = (
            f"Uses: {by_sec.get('uses', '')} "
            f"Active Ingredients: {by_sec.get('ingredients', '')} "
            f"How It Works: {by_sec.get('mechanism', '')} "
            f"Precautions: {by_sec.get('precautions', '')} "
            f"Side Effects: {by_sec.get('side_effects', '')} "
            f"Storage: {by_sec.get('storage', '')}"
        )
        detailed_body = translate_companion_text(detailed_en, language) if language != "en" else detailed_en
        detailed = f"{header}\n{detailed_body}"
        uses_text = translate_companion_text(by_sec.get("uses", ""), language) if language != "en" else by_sec.get("uses", "")
        summary = f"{header}: {uses_text}"
        return {"answer": detailed, "concise_summary": summary[:220]}
