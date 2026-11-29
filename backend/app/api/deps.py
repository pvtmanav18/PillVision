import json
from datetime import datetime, timedelta, timezone
from typing import Optional
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from backend.app.core.settings import get_settings
from backend.app.core.database import get_db
from backend.app.models.entities import (
    AuthSession,
    DoseConfirmation,
    FamilyProfile,
    MedicationSchedule,
    ScheduledDose,
    User,
)
from backend.app.models.repositories import get_or_create_preferences
from backend.app.core.auth import decode_access_token, hash_password

settings = get_settings()
oauth2_scheme = OAuth2PasswordBearer(tokenUrl=f"{settings.API_V1_PREFIX}/auth/login", auto_error=False)


def ensure_demo_user(db: Session) -> User:
    user = db.query(User).filter(User.email == "demo@pillvision.in").first()
    if not user:
        user = User(
            id="user-demo-primary",
            email="demo@pillvision.in",
            hashed_password=hash_password("PillVisionDemo!2026"),
            full_name="Ramesh Ji",
            role="patient",
            preferred_language="en",
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        get_or_create_preferences(db, user.id, "en")

        p1 = FamilyProfile(
            id="profile-demo-self",
            owner_user_id=user.id,
            name="Ramesh Ji (Self)",
            relation="Self",
            age=68,
            preferred_language="en",
            elderly_simple_mode=True,
            is_primary=True,
        )
        p2 = FamilyProfile(
            id="profile-demo-maa",
            owner_user_id=user.id,
            name="Kamla Devi (Maa)",
            relation="Mother",
            age=72,
            preferred_language="hi",
            elderly_simple_mode=True,
            is_primary=False,
        )
        db.add_all([p1, p2])
        db.commit()
    ensure_demo_prototype_routine(db, user.id)
    return user


def ensure_demo_prototype_routine(db: Session, user_id: str) -> None:
    """Seed 3 demo medicines (Available, Low Stock, Almost Empty) and 1 reminder if empty."""
    profile_id = "profile-demo-self"
    existing = db.query(MedicationSchedule).filter(MedicationSchedule.profile_id == profile_id).count()
    if existing > 0:
        return

    today = datetime.now(timezone.utc).date()
    today_str = today.strftime("%Y-%m-%d")

    demo_meds = [
        {
            "medicine_id": "med-glycomet-500",
            "medicine_name": "Glycomet",
            "strength": "500 mg",
            "dosage_instruction": "1 tablet after breakfast and dinner",
            "frequency_code": "1-0-1",
            "doses_per_day": 2,
            "times": ["08:30", "20:30"],
            "time_slots": ["morning", "night"],
            "meal_relation": "after_food",
            "duration_days": 10,
            "initial_quantity": 20,
            "remaining_quantity": 16,
            "end_date": (today + timedelta(days=8)).strftime("%Y-%m-%d"),
            "dose_statuses": ["Confirmed", "Unconfirmed"],
        },
        {
            "medicine_id": "med-stamlo-5",
            "medicine_name": "Stamlo",
            "strength": "5 mg",
            "dosage_instruction": "1 tablet after lunch",
            "frequency_code": "0-1-0",
            "doses_per_day": 1,
            "times": ["13:30"],
            "time_slots": ["afternoon"],
            "meal_relation": "after_food",
            "duration_days": 10,
            "initial_quantity": 10,
            "remaining_quantity": 4,
            "end_date": (today + timedelta(days=4)).strftime("%Y-%m-%d"),
            "dose_statuses": ["Unconfirmed"],
        },
        {
            "medicine_id": "med-pan-40",
            "medicine_name": "Pan-40",
            "strength": "40 mg",
            "dosage_instruction": "1 tablet before breakfast",
            "frequency_code": "1-0-0",
            "doses_per_day": 1,
            "times": ["07:30"],
            "time_slots": ["morning"],
            "meal_relation": "before_food",
            "duration_days": 10,
            "initial_quantity": 10,
            "remaining_quantity": 1,
            "end_date": (today + timedelta(days=5)).strftime("%Y-%m-%d"),
            "dose_statuses": ["Confirmed"],
        },
    ]

    for item in demo_meds:
        sched = MedicationSchedule(
            profile_id=profile_id,
            medicine_id=item["medicine_id"],
            medicine_name=item["medicine_name"],
            strength=item["strength"],
            dosage_instruction=item["dosage_instruction"],
            frequency_code=item["frequency_code"],
            doses_per_day=item["doses_per_day"],
            times_json=json.dumps(item["times"]),
            time_slots_json=json.dumps(item["time_slots"]),
            meal_relation=item["meal_relation"],
            start_date=today_str,
            end_date=item["end_date"],
            duration_days=item["duration_days"],
            initial_quantity=item["initial_quantity"],
            remaining_quantity=item["remaining_quantity"],
            quantity_is_estimate=False,
            follow_up_date=None,
            reminders_enabled=True,
            confirmed_by_user=True,
            is_active=True,
            is_simulated_demo=True,
        )
        db.add(sched)
        db.flush()

        for tm, slot, st in zip(item["times"], item["time_slots"], item["dose_statuses"]):
            dose = ScheduledDose(
                schedule_id=sched.id,
                profile_id=profile_id,
                time_slot=slot,
                scheduled_date=today_str,
                scheduled_time=tm,
                status=st,
            )
            db.add(dose)
            db.flush()
            if st == "Confirmed":
                db.add(
                    DoseConfirmation(
                        dose_id=dose.id,
                        action="taken",
                        confirmed_by_user_id=user_id,
                    )
                )

    db.commit()


def get_current_user_optional(
    db: Session = Depends(get_db),
    token: Optional[str] = Depends(oauth2_scheme),
) -> Optional[User]:
    if not token:
        return ensure_demo_user(db)

    payload = decode_access_token(token)
    if not payload or "sub" not in payload:
        return None

    sid = payload.get("sid")
    if sid:
        sess = db.query(AuthSession).filter(AuthSession.id == sid).first()
        if not sess or sess.is_revoked:
            return None

    return db.query(User).filter(User.id == payload["sub"], User.is_active.is_(True)).first()


def get_current_user(user: Optional[User] = Depends(get_current_user_optional)) -> User:
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication session.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user
