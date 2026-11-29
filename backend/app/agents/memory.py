from sqlalchemy.orm import Session
from backend.app.models.entities import MemorySummary, UserPreference
from backend.app.models.repositories import get_or_create_preferences


def adapt_preferences_from_interaction(
    db: Session,
    user_id: str,
    user_message: str,
    detected_language: str,
) -> UserPreference:
    """
    Adaptive communication personalization (never modifies clinical facts or prescriptions).
    Only updates communication style if memory_personalization_consent is True.
    """
    prefs = get_or_create_preferences(db, user_id, detected_language)
    if not prefs.memory_personalization_consent:
        return prefs

    msg = user_message.lower()
    changed = False

    # Adapt explanation brevity
    if any(p in msg for p in ["short", "brief", "concise", "chhota", "samajh", "simple", "in short"]):
        if prefs.explanation_style != "concise":
            prefs.explanation_style = "concise"
            changed = True
            db.add(
                MemorySummary(
                    user_id=user_id,
                    category="communication_preference",
                    summary_text="User prefers short, simple explanations.",
                    is_user_approved=True,
                )
            )

    if any(p in msg for p in ["detail", "explain more", "full info", "vistar"]):
        if prefs.explanation_style != "detailed":
            prefs.explanation_style = "detailed"
            changed = True

    # Adapt speaking speed preference
    if any(p in msg for p in ["speak slow", "slower", "dheere bolo", "dhire"]):
        if prefs.speaking_speed != "slow":
            prefs.speaking_speed = "slow"
            changed = True
            db.add(
                MemorySummary(
                    user_id=user_id,
                    category="communication_preference",
                    summary_text="User prefers slower, clearer spoken responses.",
                    is_user_approved=True,
                )
            )

    # Record Hinglish / mixed-language pattern
    if any(p in msg for p in ["dawai", "goli", "kab leni", "kyun", "pet mein"]):
        exists = (
            db.query(MemorySummary)
            .filter(
                MemorySummary.user_id == user_id,
                MemorySummary.summary_text.like("%Hinglish%"),
            )
            .first()
        )
        if not exists:
            db.add(
                MemorySummary(
                    user_id=user_id,
                    category="interaction_pattern",
                    summary_text="User comfortably interacts using Hinglish (Hindi-English code-switching).",
                    is_user_approved=True,
                )
            )
            changed = True

    if changed:
        db.commit()
        db.refresh(prefs)
    return prefs
