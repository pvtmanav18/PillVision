from typing import Any, Dict


class SupervisorAgent:
    """Central orchestrator: classifies user intent and routes to the right specialized workflow."""

    def classify_intent(self, text: str) -> str:
        t = (text or "").lower().strip()
        if not t or len(t) < 2:
            return "unclear_input"
        if any(w in t for w in ["scan", "prescription", "upload", "parcha", "પ્રિસ્ક્રિપ્શન", "प्रिस्क्रिप्शन", "ಪ್ರಿಸ್ಕ್ರಿಪ್ಷನ್"]):
            return "prescription_scan"
        if any(w in t for w in ["schedule", "timing", "set reminder", "time table", "સમયપત્રક", "वेळापत्रक", "ವೇಳಾಪಟ್ಟಿ"]):
            return "schedule_management"
        if any(w in t for w in ["taken", "not yet", "remind later", "le li", "લીધી", "घेतले", "ತೆಗೆದುಕೊಂಡೆ"]):
            return "reminder_response"
        if any(w in t for w in ["identify", "package", "strip", "label", "ओळख", "ઓળખ", "ಗುರುತಿಸಿ"]):
            return "medicine_identification"
        return "medicine_question"

    def route(self, state: Dict[str, Any]) -> str:
        if state.get("is_emergency"):
            return "safety_node"
        intent = state.get("intent", "medicine_question")
        if intent == "prescription_scan":
            return "prescription_node"
        if intent == "medicine_identification":
            return "identification_node"
        if intent == "schedule_management":
            return "schedule_node"
        if intent == "reminder_response":
            return "reminder_node"
        return "medical_knowledge_node"
