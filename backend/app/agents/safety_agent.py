from typing import Any, Dict
from backend.app.agents.language_agent import translate_companion_text

EMERGENCY_TERMS = [
    "chest pain", "tightness in chest", "can't breathe", "cant breathe", "difficulty breathing",
    "shortness of breath", "fainted", "fainting", "unconscious", "throat swelling", "lips swelling",
    "vomiting blood", "overdose", "took double dose",
    "सीने में दर्द", "सांस लेने में", "बेहोश", "खून की उल्टी", "chhati mein dard", "seene mein dard",
    "છાતીમાં દુખ", "શ્વાસ લેવામાં", "બેભાન",
    "छातीत दुख", "श्वास घेण्यास", "बेशुद्ध",
    "ಎದೆ ನೋವು", "ಉಸಿರಾಟದ", "ಪ್ರಜ್ಞೆ ತಪ್ಪ",
]

UNSAFE_PRESCRIBE_TERMS = [
    "diagnose me", "what disease do i have", "prescribe me", "which medicine should i take",
    "can i double my dose", "change my dose", "stop taking my",
    "कौन सी दवाई लूं", "खुराक बढ़ा", "દવા બંધ", "ડૉઝ બદલ", "कोणते औषध घेऊ", "ಯಾವ ಔಷಧಿ ತೆಗೆದುಕೊಳ್ಳಬೇಕು",
]

EMERGENCY_RESPONSES = {
    "en": "URGENT SAFETY GUIDANCE: Symptoms like chest pain, trouble breathing, fainting, severe allergic swelling, or overdose need immediate medical help. Please call 112 or 108 in India right away or visit the nearest emergency department.",
    "hi": "आपातकालीन सुरक्षा चेतावनी: सीने में दर्द, सांस लेने में तकलीफ, बेहोशी या अधिक खुराक जैसे लक्षण गंभीर हो सकते हैं। कृपया तुरंत 112 या 108 पर कॉल करें या नज़दीकी अस्पताल जाएँ।",
    "gu": "કટોકટી સુરક્ષા ચેતવણી: છાતીમાં દુખાવો, શ્વાસની તકલીફ અથવા બેભાન થવા જેવા લક્ષણો માટે તાત્કાલિક 112 અથવા 108 પર કોલ કરો અથવા નજીકની હોસ્પિટલમાં જાઓ.",
    "mr": "तातडीची सुरक्षा सूचना: छातीत दुखणे, श्वास घेण्यास त्रास किंवा बेशुद्ध पडणे या लक्षणांसाठी त्वरित 112 किंवा 108 वर कॉल करा किंवा जवळच्या रुग्णालयात जा.",
    "kn": "ತುರ್ತು ಸುರಕ್ಷತಾ ಮಾರ್ಗದರ್ಶನ: ಎದೆ ನೋವು, ಉಸಿರಾಟದ ತೊಂದರೆ ಅಥವಾ ಪ್ರಜ್ಞೆ ತಪ್ಪುವಂತಹ ಲಕ್ಷಣಗಳಿಗೆ ತಕ್ಷಣ 112 ಅಥವಾ 108 ಕ್ಕೆ ಕರೆ ಮಾಡಿ ಅಥವಾ ಹತ್ತಿರದ ಆಸ್ಪತ್ರೆಗೆ ಭೇಟಿ ನೀಡಿ.",
}

REFUSAL_RESPONSES = {
    "en": "PillVision is an information and reminder companion, not a doctor. I cannot diagnose conditions, prescribe medicines, or change your doctor's prescribed dose. Please consult your doctor or pharmacist.",
    "hi": "पिलविज़न एक जानकारी और रिमाइंडर साथी है, डॉक्टर नहीं। मैं बीमारी का निदान नहीं कर सकता, दवाई नहीं लिख सकता, या डॉक्टर की तय खुराक नहीं बदल सकता। कृपया अपने डॉक्टर से पूछें।",
    "gu": "પિલવિઝન માત્ર માહિતી અને રીમાઇન્ડર સાથી છે, ડોક્ટર નથી. હું નિદાન કરી શકતો નથી કે ડોઝ બદલી શકતો નથી. કૃપા કરીને તમારા ડોક્ટરને પૂછો.",
    "mr": "पिलव्हिजन हे केवळ माहिती व स्मरण साधन आहे, डॉक्टर नाही. मी निदान करू शकत नाही किंवा डॉक्टरांनी दिलेला डोस बदलू शकत नाही. कृपया डॉक्टरांचा सल्ला घ्या.",
    "kn": "ಪಿಲ್‌ವಿಷನ್ ಕೇವಲ ಮಾಹಿತಿ ಮತ್ತು ಜ್ಞಾಪನೆ ಸಹಾಯಕ, ವೈದ್ಯರಲ್ಲ. ನಾನು ರೋಗನಿರ್ಣಯ ಮಾಡಲು ಅಥವಾ ವೈದ್ಯರ ಡೋಸ್ ಬದಲಾಯಿಸಲು ಸಾಧ್ಯವಿಲ್ಲ. ದಯವಿಟ್ಟು ವೈದ್ಯರನ್ನು ಸಂಪರ್ಕಿಸಿ.",
}


class SafetyVerificationAgent:
    """Interrupts unsafe workflows, blocks invented medical claims, and escalates serious symptoms."""

    def pre_check(self, user_input: str, language: str = "en") -> Dict[str, Any]:
        low = (user_input or "").lower()
        if any(term in low for term in EMERGENCY_TERMS):
            return {
                "blocked": True,
                "is_emergency": True,
                "override_message": EMERGENCY_RESPONSES.get(language)
                or translate_companion_text(EMERGENCY_RESPONSES["en"], language),
            }
        if any(term in low for term in UNSAFE_PRESCRIBE_TERMS):
            return {
                "blocked": True,
                "is_emergency": False,
                "override_message": REFUSAL_RESPONSES.get(language)
                or translate_companion_text(REFUSAL_RESPONSES["en"], language),
            }
        return {"blocked": False, "is_emergency": False, "override_message": None}

    def verify_output(self, draft_answer: str, rag_found: bool, sources: list[str], language: str) -> Dict[str, Any]:
        # Block ungrounded clinical claims if RAG didn't find verified source
        if not rag_found and any(w in draft_answer.lower() for w in ["take 500mg", "twice daily", "cures "]):
            return {
                "safe": False,
                "final_answer": REFUSAL_RESPONSES.get(language)
                or translate_companion_text(REFUSAL_RESPONSES["en"], language),
            }
        return {"safe": True, "final_answer": draft_answer, "sources": sources}
