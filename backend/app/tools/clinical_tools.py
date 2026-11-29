from typing import Any, Dict, List, Optional
from langchain_core.tools import tool

from backend.app.services.medicine_catalog import match_medicine_candidates, retrieve_rag_context


@tool
def lookup_verified_medicine_tool(query: str) -> Dict[str, Any]:
    """Look up verified Indian medicine brands and generic compositions by name. Never matches solely by color/shape."""
    matches = match_medicine_candidates(query, limit=3)
    return {
        "query": query,
        "candidates": [
            {
                "id": m["medicine"]["id"],
                "brand_name": m["medicine"]["brand_name"],
                "generic_name": m["medicine"]["generic_name"],
                "strength": m["medicine"]["strength"],
                "score": m["score"],
            }
            for m in matches
        ],
    }


@tool
def retrieve_medical_rag_tool(
    query: str,
    medicine_id: Optional[str] = None,
    medicine_name: Optional[str] = None,
    language: str = "en",
) -> Dict[str, Any]:
    """Retrieve verified medical uses, active ingredients, precautions, and side effects from approved references."""
    return retrieve_rag_context(
        query=query,
        medicine_id=medicine_id,
        medicine_name=medicine_name,
        language=language,
    )


@tool
def validate_schedule_deterministically_tool(
    medicine_name: str,
    times: List[str],
    duration_days: Optional[int],
    confirmed_by_user: bool,
) -> Dict[str, Any]:
    """Deterministic validation for medication schedules. Blocks unconfirmed or missing timing/duration instructions."""
    issues: List[str] = []
    if not confirmed_by_user:
        issues.append("Prescription instructions must be explicitly confirmed by the user before saving a schedule.")
    if not medicine_name or not medicine_name.strip():
        issues.append("Medicine name is required.")
    if not times or len(times) == 0:
        issues.append("At least one confirmed clock timing (HH:MM) is required.")
    if duration_days is None or duration_days <= 0 or duration_days > 365:
        issues.append("Confirmed treatment duration in days (1-365) is required.")
    return {"valid": len(issues) == 0, "issues": issues}
