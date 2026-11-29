from datetime import datetime, timedelta, timezone
from typing import Any, Dict


class ReminderAgent:
    """Manages spoken reminder phrasing and strict Confirmed / Missed / Unconfirmed dose state updates."""

    REMINDER_PROMPTS = {
        "en": "It's time for your scheduled medicine. Have you taken it?",
        "hi": "आपकी तय की गई दवाई का समय हो गया है। क्या आपने इसे ले लिया है?",
        "gu": "તમારી નિયત દવાનો સમય થઈ ગયો છે. શું તમે દવા લઈ લીધી છે?",
        "mr": "आपल्या औषधाची वेळ झाली आहे. आपण औषध घेतले आहे का?",
        "kn": "ನಿಮ್ಮ ನಿಗದಿತ ಔಷಧಿಯ ಸಮಯವಾಗಿದೆ. ನೀವು ಅದನ್ನು ತೆಗೆದುಕೊಂಡಿದ್ದೀರಾ?",
    }

    def get_spoken_prompt(self, language: str, medicine_name: str, strength: str = "") -> str:
        base = self.REMINDER_PROMPTS.get(language, self.REMINDER_PROMPTS["en"])
        return f"{base} ({medicine_name} {strength})".strip()

    def compute_dose_transition(self, action: str) -> Dict[str, Any]:
        now = datetime.now(timezone.utc)
        if action == "taken":
            return {"status": "Confirmed", "snoozed_until": None, "confirmed_at": now.isoformat()}
        if action == "mark_missed":
            return {"status": "Missed", "snoozed_until": None}
        if action == "remind_later":
            # Never assumes taken; remains Unconfirmed
            return {"status": "Unconfirmed", "snoozed_until": now + timedelta(minutes=15)}
        return {"status": "Unconfirmed", "snoozed_until": None}
