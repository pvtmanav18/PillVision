from sqlalchemy.orm import Session
from backend.app.models.entities import (
    FamilyProfile,
    MemorySummary,
    Notification,
    User,
    UserPreference,
)


def get_or_create_preferences(db: Session, user_id: str, lang: str = "en") -> UserPreference:
    prefs = db.query(UserPreference).filter(UserPreference.user_id == user_id).first()
    if not prefs:
        prefs = UserPreference(
            user_id=user_id,
            preferred_language=lang,
            speaking_speed="slow",
            explanation_style="concise",
            elderly_simple_mode=True,
            voice_responses_enabled=True,
            memory_personalization_consent=True,
        )
        db.add(prefs)
        db.commit()
        db.refresh(prefs)
    return prefs


def get_user_profiles(db: Session, user_id: str) -> list[FamilyProfile]:
    return db.query(FamilyProfile).filter(FamilyProfile.owner_user_id == user_id).all()


def get_approved_memories(db: Session, user_id: str) -> list[MemorySummary]:
    return (
        db.query(MemorySummary)
        .filter(MemorySummary.user_id == user_id, MemorySummary.is_user_approved.is_(True))
        .order_by(MemorySummary.created_at.desc())
        .all()
    )


def create_notification(
    db: Session,
    user_id: str,
    title: str,
    message: str,
    category: str = "reminder",
    profile_id: str | None = None,
) -> Notification:
    notif = Notification(
        user_id=user_id,
        profile_id=profile_id,
        category=category,
        title=title,
        message=message,
    )
    db.add(notif)
    db.commit()
    db.refresh(notif)
    return notif
