import re
from typing import Dict

SUPPORTED_10_LANGUAGES = {"en", "hi", "mr", "gu", "bn", "te", "ml", "kn", "ta", "pa"}

LANGUAGE_SCRIPT_PATTERNS = {
    "hi": re.compile(r"[\u0900-\u097F]"),  # Devanagari (shared with Marathi)
    "bn": re.compile(r"[\u0980-\u09FF]"),  # Bengali
    "pa": re.compile(r"[\u0A00-\u0A7F]"),  # Punjabi (Gurmukhi)
    "gu": re.compile(r"[\u0A80-\u0AFF]"),  # Gujarati
    "ta": re.compile(r"[\u0B80-\u0BFF]"),  # Tamil
    "te": re.compile(r"[\u0C00-\u0C7F]"),  # Telugu
    "kn": re.compile(r"[\u0C80-\u0CFF]"),  # Kannada
    "ml": re.compile(r"[\u0D00-\u0D7F]"),  # Malayalam
}

MARATHI_MARKERS = ["औषध", "गोळी", "कधी", "घ्यायची", "काय आहे", "दुखत", "काळजी", "घेतले", "मराठी"]
HINGLISH_PHRASES = [
    "kab leni", "le li", "ke bare mein", "pet mein", "samjhao",
]
HINGLISH_STRONG_RE = re.compile(
    r"\b(mujhe|meri|mera|mere|maine|kaunsi|konsi|kitni|kitne|kitna|bachi|bacha|kab|leni|lena|lenge|kyun|kya|subah|dopahar|sham|raat|samjhao|batao|bataiye|hai|hain|mein)\b"
)
PUNJABI_ROMAN_RE = re.compile(r"\b(tusi|kive|kiwe|kehdi|saanu|menu|twanu|changa|khadi|puchhna)\b")
ENGLISH_WORD_RE = re.compile(
    r"\b(what|which|when|where|who|why|how|many|much|left|remaining|should|take|took|taken|have|did|do|does|is|are|was|were|my|your|today|medicine|medicines|tablet|tablets|pill|pills|after|before|morning|afternoon|evening|night|lunch|breakfast|dinner|used|for|with|about|routine|schedule|pending|skipped|missed)\b"
)


def translate_companion_text(text: str, target_language: str) -> str:
    """Return verified companion text directly (translation engine removed for prototype)."""
    return (text or "").strip()


class LanguageAgent:
    """Detects the language in which the user asked their question across all 10 languages."""

    def detect_language(self, text: str, preferred_language: str = "en") -> str:
        t = (text or "").strip()
        pref = (preferred_language or "en").strip().lower()
        fallback = pref if pref in SUPPORTED_10_LANGUAGES else "en"
        if not t:
            return fallback

        # 1. Native Indic Unicode scripts always determine the response language directly
        for code in ("gu", "kn", "bn", "ta", "te", "ml", "pa"):
            if LANGUAGE_SCRIPT_PATTERNS[code].search(t):
                return code

        if LANGUAGE_SCRIPT_PATTERNS["hi"].search(t):
            if pref == "mr" or any(m in t for m in MARATHI_MARKERS):
                return "mr"
            return "hi"

        low = t.lower()
        words = t.split()
        hindi_hits = len(HINGLISH_STRONG_RE.findall(low))
        punjabi_hits = len(PUNJABI_ROMAN_RE.findall(low))
        det_lang = None
        conf = 0.0
        is_mixed = False

        # 2. Run IndicLID for Romanized Indian languages & English
        if len(words) >= 2:
            try:
                from backend.app.services.indic_lid import get_indic_lid_engine

                det = get_indic_lid_engine().detect(t)
                det_lang = det.get("detected_language")
                conf = float(det.get("confidence") or 0.0)
                is_mixed = bool(det.get("is_code_mixed"))
            except Exception:
                det_lang = None

        # 3. Disambiguate Romanized Hindi ("Meri kitni medicine bachi hai?") from Punjabi/English
        if (hindi_hits >= 2 or (hindi_hits >= 1 and any(p in low for p in HINGLISH_PHRASES))) and punjabi_hits == 0:
            if det_lang in (None, "hi", "en", "pa"):
                return "hi"

        # 4. Trust confident IndicLID detection for Romanized Indic or clear English questions
        if det_lang and det_lang in SUPPORTED_10_LANGUAGES:
            if det_lang != "en" and conf >= 0.70:
                return det_lang
            if det_lang == "en" and not is_mixed and conf >= 0.85 and len(words) >= 3:
                return "en"

        # 5. Clear pure-English question when IndicLID was uncertain on short Latin text
        if hindi_hits == 0 and (det_lang is None or det_lang == "en") and len(ENGLISH_WORD_RE.findall(low)) >= 2:
            return "en"

        return fallback
