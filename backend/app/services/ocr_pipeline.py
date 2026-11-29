import base64
import io
import os
import re
import uuid
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np
from PIL import Image, ImageOps
from pypdf import PdfReader

from backend.app.services.medicine_catalog import match_medicine_candidates

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".pdf"}
MAX_FILE_BYTES = 10 * 1024 * 1024


def validate_upload(filename: str, content: bytes) -> Tuple[bool, str]:
    ext = os.path.splitext(filename or "")[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        return False, f"Unsupported file type '{ext}'. Allowed: JPG, JPEG, PNG, PDF."
    if len(content) == 0:
        return False, "Uploaded file is empty."
    if len(content) > MAX_FILE_BYTES:
        return False, "File size exceeds 10 MB."
    return True, "ok"


def preprocess_image_bytes(image_bytes: bytes, rotation_degrees: int = 0) -> Tuple[bytes, int, int, float]:
    pil_img = Image.open(io.BytesIO(image_bytes))
    pil_img = ImageOps.exif_transpose(pil_img)
    if rotation_degrees % 360 != 0:
        pil_img = pil_img.rotate(-rotation_degrees, expand=True)

    rgb = pil_img.convert("RGB")
    width, height = rgb.size
    np_img = np.array(rgb)
    gray = cv2.cvtColor(np_img, cv2.COLOR_RGB2GRAY)
    lap_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())

    clahe = cv2.createCLAHE(clipLimit=2.2, tileGridSize=(8, 8))
    enhanced = clahe.apply(gray)
    denoised = cv2.bilateralFilter(enhanced, d=5, sigmaColor=50, sigmaSpace=50)

    ok, buf = cv2.imencode(".png", denoised)
    return (buf.tobytes() if ok else image_bytes), width, height, lap_var


def extract_text_from_pdf(pdf_bytes: bytes) -> Tuple[str, int]:
    reader = PdfReader(io.BytesIO(pdf_bytes))
    pages_text: List[str] = []
    for idx, page in enumerate(reader.pages):
        txt = (page.extract_text() or "").strip()
        if txt:
            pages_text.append(f"--- Page {idx + 1} ---\n{txt}")
    return "\n".join(pages_text), len(reader.pages)


class OCRProviderAdapter:
    def __init__(self, gemini_api_key: str = ""):
        self.gemini_api_key = gemini_api_key
        self._paddle_available = False
        try:
            import paddleocr  # noqa: F401
            self._paddle_available = True
        except ImportError:
            self._paddle_available = False

    def get_status(self) -> Dict[str, Any]:
        return {
            "paddleocr_installed": self._paddle_available,
            "gemini_vision_configured": bool(self.gemini_api_key),
        }

    def run_ocr(self, preprocessed_bytes: bytes) -> Dict[str, Any]:
        if self._paddle_available:
            try:
                from paddleocr import PaddleOCR
                ocr = PaddleOCR(use_angle_cls=True, lang="en", show_log=False)
                nparr = np.frombuffer(preprocessed_bytes, np.uint8)
                img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
                res = ocr.ocr(img, cls=True)
                lines, confs = [], []
                for block in res or []:
                    for line in block or []:
                        text, conf = line[1]
                        lines.append(text)
                        confs.append(float(conf))
                avg_conf = sum(confs) / len(confs) if confs else 0.0
                return {"provider": "paddleocr", "raw_text": "\n".join(lines), "confidence": round(avg_conf, 3)}
            except Exception as exc:
                return {"provider": "paddleocr_error", "raw_text": "", "confidence": 0.0, "error": str(exc)}

        if self.gemini_api_key:
            try:
                import google.generativeai as genai
                genai.configure(api_key=self.gemini_api_key)
                model = genai.GenerativeModel("gemini-2.0-flash")
                b64 = base64.b64encode(preprocessed_bytes).decode("utf-8")
                prompt = (
                    "Transcribe only clearly readable text on this prescription or medicine package. "
                    "Never guess unclear words — replace illegible parts with ???."
                )
                resp = model.generate_content([prompt, {"mime_type": "image/png", "data": b64}])
                return {"provider": "gemini_vision_aid", "raw_text": (resp.text or "").strip(), "confidence": 0.78}
            except Exception as exc:
                return {"provider": "gemini_vision_error", "raw_text": "", "confidence": 0.0, "error": str(exc)}

        return {
            "provider": "unavailable_on_host",
            "raw_text": "",
            "confidence": 0.0,
            "notice": "Server PaddleOCR not installed and GEMINI_API_KEY not set; browser Tesseract or simulated samples may be used.",
        }


def _field(value: Any, evidence: str, confidence: float, status: Optional[str] = None) -> Dict[str, Any]:
    if status is None:
        if value in (None, "", []):
            status = "unreadable"
        elif confidence >= 0.78:
            status = "verified"
        else:
            status = "needs_review"
    return {
        "value": value,
        "source_evidence": evidence,
        "confidence": round(float(confidence), 3),
        "verification_status": status,
    }


def parse_prescription_structure(
    raw_text: str,
    base_confidence: float = 0.9,
    is_handwritten: bool = False,
) -> Dict[str, Any]:
    """
    Extracts structured fields:
    medicine_name, generic_name, strength, dosage_instruction, doses_per_day,
    timing (morning/afternoon/evening/night + HH:MM), meal_relation, duration_days,
    quantity_prescribed, doctor_additional_instructions, follow_up_date.
    """
    lines = [ln.strip() for ln in (raw_text or "").splitlines() if ln.strip()]
    handwriting_factor = 0.72 if is_handwritten else 1.0
    effective_base = base_confidence * handwriting_factor

    doctor_name = None
    prescription_date = None
    follow_up_date = None
    for ln in lines:
        if not doctor_name and re.search(r"\bDr\.?\s+[A-Z]", ln):
            doctor_name = ln
        if not prescription_date:
            dm = re.search(r"(?:Date\s*:)?\s*(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})", ln, re.I)
            if dm and not re.search(r"follow[\s-]*up|review|next visit", ln, re.I):
                prescription_date = dm.group(1)
        if re.search(r"follow[\s-]*up|next visit|review on", ln, re.I):
            fm = re.search(r"(\d{1,2}\s+[A-Za-z]{3,9}(?:\s+\d{4})?|\d{1,2}[/-]\d{1,2}[/-]\d{2,4})", ln)
            if fm:
                follow_up_date = fm.group(1)

    items: List[Dict[str, Any]] = []
    for idx, ln in enumerate(lines):
        is_med = bool(
            re.match(r"^(?:\d+[\.\)]\s*)?(?:tab\.?|tablet|cap\.?|capsule|syp\.?|syrup|inj\.?)\b", ln, re.I)
            or re.search(r"tablets?\s+ip|dolo[\s-]*650", ln, re.I)
        )
        if not is_med:
            continue

        block = [ln]
        for j in range(idx + 1, min(len(lines), idx + 3)):
            if re.match(r"^(?:\d+[\.\)]\s*)?(?:tab\.?|tablet|cap\.?|capsule|syp\.?)", lines[j], re.I) or re.search(r"follow[\s-]*up|review on", lines[j], re.I):
                break
            block.append(lines[j])
        evidence = " | ".join(block)

        has_illegible = bool(re.search(r"\?{2,}|\[illegible\]|\[blurry\]", evidence, re.I))
        clean_name = re.sub(r"^\s*[\d\.\)\-]+\s*", "", ln)
        clean_name = re.sub(r"\b(?:tab|tablet|tablets|cap|capsule|syp|syrup|inj|ip)\.?\s*", "", clean_name, flags=re.I)
        clean_name = re.sub(r"\[.*?\]|\(.*?\)", "", clean_name)
        clean_name = re.sub(r"\b\d+(?:\.\d+)?\s*(?:mg|mcg|ml|g)\b", "", clean_name, flags=re.I)
        clean_name = clean_name.strip(" .,:-–")
        if re.search(r"dolo[\s-]*650", ln, re.I):
            clean_name = "Dolo-650"

        candidates = [] if has_illegible else match_medicine_candidates(clean_name, limit=3)
        top_match = candidates[0]["medicine"] if candidates and candidates[0]["score"] >= 0.72 else None

        name_conf = effective_base * (0.45 if has_illegible else (0.98 if top_match else 0.55))
        name_status = "needs_review" if (is_handwritten or has_illegible or not top_match) else "verified"

        # Strength
        str_m = re.search(r"(\d+(?:\.\d+)?\s*(?:mg|mcg|ml|g)|\?{2,}\s*mg)", evidence, re.I)
        raw_str = str_m.group(1).strip() if str_m else ""
        str_unclear = not raw_str or "?" in raw_str
        strength_field = _field(
            "" if str_unclear else raw_str,
            evidence,
            0.2 if str_unclear else effective_base * 0.94,
            "unreadable" if str_unclear else ("needs_review" if is_handwritten else "verified"),
        )

        # Frequency, Doses per day & Time slots
        freq_val, timing_val, slots_val, doses_per_day, freq_conf = "", [], [], None, effective_base
        if re.search(r"\d-\?-\d|\?-\d", evidence):
            freq_val, timing_val, slots_val, doses_per_day, freq_conf = "", [], [], None, 0.3
        elif re.search(r"\b1-0-1\b|\bbd\b|twice daily", evidence, re.I):
            freq_val, timing_val, slots_val, doses_per_day, freq_conf = "1-0-1 (Twice daily)", ["08:30", "20:30"], ["morning", "night"], 2, effective_base * 0.95
        elif re.search(r"\b1-1-1\b|\btds\b|thrice daily", evidence, re.I):
            freq_val, timing_val, slots_val, doses_per_day, freq_conf = "1-1-1 (Thrice daily)", ["08:30", "13:30", "20:30"], ["morning", "afternoon", "night"], 3, effective_base * 0.95
        elif re.search(r"\b0-1-0\b|after lunch|afternoon", evidence, re.I):
            freq_val, timing_val, slots_val, doses_per_day, freq_conf = "0-1-0 (Afternoon)", ["13:30"], ["afternoon"], 1, effective_base * 0.92
        elif re.search(r"\b1-0-0\b|morning", evidence, re.I):
            freq_val, timing_val, slots_val, doses_per_day, freq_conf = "1-0-0 (Morning)", ["08:30"], ["morning"], 1, effective_base * 0.92
        elif re.search(r"\b0-0-1\b|\bhs\b|night|bedtime", evidence, re.I):
            freq_val, timing_val, slots_val, doses_per_day, freq_conf = "0-0-1 (Night)", ["21:00"], ["night"], 1, effective_base * 0.9
        elif re.search(r"\bod\b|once daily", evidence, re.I):
            freq_val, timing_val, slots_val, doses_per_day, freq_conf = "OD (Once daily — confirm time)", [], [], 1, 0.55

        route_val = "Oral (By mouth)" if re.search(r"\b(?:tab|cap|syp)\b", ln, re.I) else "Unspecified"

        # Meal relation
        meal_val, meal_conf = "unclear", 0.35
        if re.search(r"\?\?\?\s*food", evidence, re.I):
            meal_val, meal_conf = "unclear", 0.25
        elif re.search(r"before\s*(?:food|meal|breakfast)|empty stomach", evidence, re.I):
            meal_val, meal_conf = "before_food", effective_base * 0.92
        elif re.search(r"after\s*(?:food|meal|breakfast|lunch|dinner)", evidence, re.I):
            meal_val, meal_conf = "after_food", effective_base * 0.92
        elif re.search(r"with\s*(?:food|meal)", evidence, re.I):
            meal_val, meal_conf = "with_food", effective_base * 0.9

        # Duration
        dur_m = re.search(r"(?:x|for)?\s*(\d{1,3})\s*days?", evidence, re.I)
        dur_val = int(dur_m.group(1)) if dur_m else None
        dur_conf = effective_base * 0.92 if dur_val else 0.15

        # Quantity prescribed (explicitly printed or calculable ONLY if both doses_per_day and duration_days are verified)
        qty_m = re.search(r"(?:qty|quantity|total)\s*[:\-]?\s*(\d{1,3})\s*(?:tabs?|tablets?|caps?)?", evidence, re.I)
        qty_val = int(qty_m.group(1)) if qty_m else (doses_per_day * dur_val if (doses_per_day and dur_val and not is_handwritten) else None)
        qty_conf = effective_base * 0.9 if qty_m else (0.72 if qty_val else 0.15)

        items.append({
            "id": f"ocr-item-{uuid.uuid4().hex[:8]}",
            "medicine_name": _field(clean_name or "Unreadable", evidence, name_conf, name_status),
            "brand_name": _field(top_match["brand_name"] if top_match else "", evidence, name_conf, name_status if top_match else "needs_review"),
            "generic_name": _field(top_match["generic_name"] if top_match else "", evidence, name_conf, "verified" if top_match and not is_handwritten else "needs_review"),
            "strength": strength_field,
            "composition": _field(top_match["active_ingredients"] if top_match else "", evidence, name_conf, "verified" if top_match and not is_handwritten else "unreadable"),
            "dosage_instruction": _field(evidence, evidence, freq_conf, "needs_review" if (is_handwritten or freq_conf < 0.78) else "verified"),
            "frequency": _field(freq_val, evidence, freq_conf, "unreadable" if not freq_val else ("needs_review" if is_handwritten or freq_conf < 0.78 else "verified")),
            "doses_per_day": _field(doses_per_day, evidence, freq_conf, "unreadable" if doses_per_day is None else ("needs_review" if is_handwritten else "verified")),
            "timing": _field(timing_val, evidence, freq_conf, "needs_review" if not timing_val or is_handwritten else "verified"),
            "time_slots": slots_val,
            "route": _field(route_val, ln, effective_base * 0.9, "verified" if route_val != "Unspecified" and not is_handwritten else "needs_review"),
            "duration_days": _field(dur_val, evidence, dur_conf, "unreadable" if dur_val is None else ("needs_review" if is_handwritten else "verified")),
            "quantity_prescribed": _field(qty_val, evidence, qty_conf, "verified" if qty_m else ("needs_review" if qty_val else "unreadable")),
            "meal_relation": _field(meal_val, evidence, meal_conf, "needs_review" if meal_val == "unclear" or is_handwritten else "verified"),
            "doctor_additional_instructions": _field(
                "Swallow whole with water" if "pan" in clean_name.lower() else "",
                evidence,
                0.7,
                "needs_review",
            ),
            "matched_medicine_id": top_match["id"] if top_match else None,
            "candidate_matches": [
                {
                    "id": c["medicine"]["id"],
                    "brand_name": c["medicine"]["brand_name"],
                    "generic_name": c["medicine"]["generic_name"],
                    "strength": c["medicine"]["strength"],
                    "score": c["score"],
                }
                for c in candidates
            ],
            "user_confirmed": False,
        })

    return {
        "doctor_name": doctor_name,
        "prescription_date": prescription_date,
        "follow_up_date": follow_up_date,
        "is_handwritten": is_handwritten,
        "overall_confidence": round(effective_base, 3),
        "items": items,
    }
