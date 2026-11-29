from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from backend.app.tools.clinical_tools import validate_schedule_deterministically_tool


class MedicationScheduleAgent:
    """Deterministic schedule builder & conflict detector. Never lets an LLM invent or alter dosages."""

    def propose_and_validate(
        self,
        medicine_name: str,
        times: List[str],
        duration_days: Optional[int],
        confirmed_by_user: bool,
        existing_schedules: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        validation = validate_schedule_deterministically_tool.invoke({
            "medicine_name": medicine_name,
            "times": times,
            "duration_days": duration_days,
            "confirmed_by_user": confirmed_by_user,
        })

        conflicts: List[str] = []
        for ex in existing_schedules or []:
            if ex.get("medicine_name", "").lower() == medicine_name.lower() and ex.get("is_active"):
                conflicts.append(
                    f"An active schedule already exists for {medicine_name}. Confirm whether this updates or replaces it."
                )

        start = datetime.now(timezone.utc).date()
        end = start + timedelta(days=(duration_days or 30))

        return {
            "valid": validation["valid"] and len(conflicts) == 0,
            "issues": validation["issues"],
            "conflicts": conflicts,
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
            "requires_approval": True,
        }
