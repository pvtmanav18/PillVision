from typing import Any, Dict, List
from backend.app.services.medicine_catalog import match_medicine_candidates


class MedicineIdentificationAgent:
    """Matches medicine names against verified reference catalog. Never identifies by tablet appearance alone."""

    def identify(self, query: str) -> Dict[str, Any]:
        candidates = match_medicine_candidates(query, limit=3)
        if not candidates:
            return {
                "identified": False,
                "requires_confirmation": True,
                "candidates": [],
                "message": "No verified match found. Confirm the printed brand/generic name on the strip or prescription.",
            }
        top_score = candidates[0]["score"]
        ambiguous = len(candidates) > 1 and (top_score - candidates[1]["score"]) < 0.12
        return {
            "identified": top_score >= 0.72 and not ambiguous,
            "requires_confirmation": top_score < 0.85 or ambiguous,
            "candidates": [
                {
                    "id": c["medicine"]["id"],
                    "brand_name": c["medicine"]["brand_name"],
                    "generic_name": c["medicine"]["generic_name"],
                    "active_ingredients": c["medicine"]["active_ingredients"],
                    "strength": c["medicine"]["strength"],
                    "dosage_form": c["medicine"]["dosage_form"],
                    "score": c["score"],
                }
                for c in candidates
            ],
        }
