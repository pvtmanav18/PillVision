from typing import Any, Dict
from backend.app.services.ocr_pipeline import parse_prescription_structure


class PrescriptionIntelligenceAgent:
    """Processes OCR text, assigns per-field confidence, flags handwriting, and requires user confirmation."""

    def analyze_ocr_text(
        self, raw_text: str, base_confidence: float = 0.88, is_handwritten: bool = False
    ) -> Dict[str, Any]:
        parsed = parse_prescription_structure(
            raw_text=raw_text,
            base_confidence=base_confidence,
            is_handwritten=is_handwritten,
        )
        needs_confirmation = any(
            item["name_confidence"] != "verified" if "name_confidence" in item else item["medicine_name"]["verification_status"] != "verified"
            for item in parsed["items"]
        )
        return {
            **parsed,
            "requires_human_confirmation": True if (is_handwritten or needs_confirmation or parsed["items"]) else False,
        }
