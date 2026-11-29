import json
from typing import Optional
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from backend.app.models.entities import AuditLog, CaregiverPermission, FamilyProfile, User


def log_audit_event(
    db: Session,
    user_id: Optional[str],
    action: str,
    resource_type: str,
    resource_id: Optional[str] = None,
    details: Optional[dict] = None,
) -> None:
    entry = AuditLog(
        user_id=user_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        details_json=json.dumps(details or {}),
    )
    db.add(entry)
    db.commit()


def assert_profile_access(
    db: Session,
    user: User,
    profile_id: str,
    require_schedule_write: bool = False,
) -> FamilyProfile:
    """Enforce ownership or explicitly consented caregiver access on every family resource."""
    profile = db.query(FamilyProfile).filter(FamilyProfile.id == profile_id).first()
    if not profile:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Family profile not found.")

    if profile.owner_user_id == user.id or user.role == "admin":
        return profile

    perm = (
        db.query(CaregiverPermission)
        .filter(
            CaregiverPermission.profile_id == profile_id,
            CaregiverPermission.caregiver_user_id == user.id,
            CaregiverPermission.consent_granted.is_(True),
        )
        .first()
    )
    if not perm:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: caregiver consent is required to access this family profile.",
        )
    if require_schedule_write and not perm.can_manage_schedules:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: caregiver does not have schedule management permission.",
        )
    return profile
