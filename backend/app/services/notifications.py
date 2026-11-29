from sqlalchemy.orm import Session
from backend.app.models.entities import CaregiverPermission, FamilyProfile, Notification
from backend.app.models.repositories import create_notification


def dispatch_missed_dose_alert_if_consented(
    db: Session,
    profile_id: str,
    medicine_name: str,
    scheduled_time: str,
) -> int:
    """Sends missed-dose alerts ONLY to caregivers with explicit consent_granted and receive_missed_alerts."""
    profile = db.query(FamilyProfile).filter(FamilyProfile.id == profile_id).first()
    if not profile:
        return 0

    perms = (
        db.query(CaregiverPermission)
        .filter(
            CaregiverPermission.profile_id == profile_id,
            CaregiverPermission.consent_granted.is_(True),
            CaregiverPermission.receive_missed_alerts.is_(True),
        )
        .all()
    )
    sent = 0
    for perm in perms:
        target_user_id = perm.caregiver_user_id or profile.owner_user_id
        create_notification(
            db=db,
            user_id=target_user_id,
            profile_id=profile.id,
            category="caregiver_alert",
            title=f"Missed Dose Alert: {profile.name}",
            message=f"{medicine_name} scheduled at {scheduled_time} was marked Missed.",
        )
        sent += 1
    return sent
