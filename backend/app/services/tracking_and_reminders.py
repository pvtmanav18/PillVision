import json
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List
from sqlalchemy.orm import Session

from backend.app.models.entities import DoseConfirmation, MedicationSchedule, ScheduledDose


def compute_inventory_and_reminders(db: Session, profile_id: str) -> Dict[str, Any]:
    today = datetime.now(timezone.utc).date()
    week_ago = datetime.now(timezone.utc) - timedelta(days=7)

    schedules = (
        db.query(MedicationSchedule)
        .filter(MedicationSchedule.profile_id == profile_id, MedicationSchedule.is_active.is_(True))
        .all()
    )

    weekly_taken_count = (
        db.query(DoseConfirmation)
        .join(ScheduledDose, DoseConfirmation.dose_id == ScheduledDose.id)
        .filter(
            ScheduledDose.profile_id == profile_id,
            DoseConfirmation.action == "taken",
            DoseConfirmation.created_at >= week_ago,
        )
        .count()
    )

    inventory_items: List[Dict[str, Any]] = []
    completion_reminders: List[Dict[str, Any]] = []
    refill_reminders: List[Dict[str, Any]] = []
    followup_reminders: List[Dict[str, Any]] = []

    for s in schedules:
        confirmed_taken_total = (
            db.query(ScheduledDose)
            .filter(ScheduledDose.schedule_id == s.id, ScheduledDose.status == "Confirmed")
            .count()
        )
        doses_per_day = max(1, s.doses_per_day or len(json.loads(s.times_json or "[]")) or 1)
        init_qty = s.initial_quantity if s.initial_quantity is not None else (s.duration_days * doses_per_day)
        # Only confirmed taken doses reduce remaining_quantity
        rem_qty = s.remaining_quantity if s.remaining_quantity is not None else max(0, init_qty - confirmed_taken_total)
        est_days_left = max(0, round(rem_qty / doses_per_day))

        try:
            end_dt = datetime.strptime(s.end_date, "%Y-%m-%d").date()
            days_until_end = (end_dt - today).days
        except Exception:
            days_until_end = s.duration_days

        is_completed = days_until_end < 0 or (init_qty > 0 and rem_qty == 0)

        dosage_low = f"{s.medicine_name} {s.dosage_instruction}".lower()
        if any(w in dosage_low for w in ["syrup", "liquid", "ml", "bottle", "drops", "suspension"]):
            unit = "bottles"
        elif any(w in dosage_low for w in ["cap", "capsule"]):
            unit = "capsules"
        else:
            unit = "tablets"

        inventory_items.append({
            "schedule_id": s.id,
            "medicine_name": s.medicine_name,
            "strength": s.strength or "",
            "dosage_instruction": s.dosage_instruction,
            "unit": unit,
            "initial_quantity": init_qty,
            "confirmed_doses_taken": confirmed_taken_total,
            "estimated_remaining_quantity": rem_qty,
            "estimated_days_remaining": est_days_left,
            "expected_completion_date": s.end_date,
            "duration_days": s.duration_days,
            "is_completed": is_completed,
            "is_estimate": True,
        })

        if 0 <= days_until_end <= 1:
            when = "today" if days_until_end == 0 else "tomorrow"
            completion_reminders.append({
                "type": "completion",
                "schedule_id": s.id,
                "medicine_name": s.medicine_name,
                "message": f"Your prescribed medicine course for {s.medicine_name} is expected to finish {when}. Follow your doctor's instructions on completion and follow-up.",
            })

        if 0 < est_days_left <= 3:
            refill_reminders.append({
                "type": "refill",
                "schedule_id": s.id,
                "medicine_name": s.medicine_name,
                "estimated_days_remaining": est_days_left,
                "message": f"You may have approximately {est_days_left} days of {s.medicine_name} remaining. Would you like a reminder to arrange a refill?",
            })

        if s.follow_up_date:
            followup_reminders.append({
                "type": "followup",
                "schedule_id": s.id,
                "follow_up_date": s.follow_up_date,
                "message": f"Your prescription mentions a follow-up consultation on {s.follow_up_date}. Would you like a reminder?",
            })

    return {
        "weekly_tablets_taken": weekly_taken_count,
        "inventory": inventory_items,
        "completion_reminders": completion_reminders,
        "refill_reminders": refill_reminders,
        "followup_reminders": followup_reminders,
    }
