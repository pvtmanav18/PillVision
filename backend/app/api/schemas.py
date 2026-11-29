from typing import Any, Dict, List, Optional
from pydantic import BaseModel, EmailStr, Field


class UserRegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6)
    full_name: str = Field(min_length=1)
    preferred_language: str = "en"
    role: str = "patient"


class UserLoginRequest(BaseModel):
    email: EmailStr
    password: str


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: str
    email: str
    full_name: str
    role: str
    preferred_language: str


class UserProfileOut(BaseModel):
    id: str
    email: str
    full_name: str
    role: str
    preferred_language: str


class FamilyProfileCreate(BaseModel):
    name: str
    relation: str = "Parent"
    age: Optional[int] = None
    preferred_language: str = "en"
    elderly_simple_mode: bool = True


class CaregiverInviteRequest(BaseModel):
    profile_id: str
    caregiver_name: str
    caregiver_email: Optional[EmailStr] = None
    role: str = "caregiver"
    can_scan_prescriptions: bool = True
    can_manage_schedules: bool = True
    receive_missed_alerts: bool = True
    consent_granted: bool = False


class ExtractedFieldSchema(BaseModel):
    value: Any
    source_evidence: str = ""
    confidence: float = 0.0
    verification_status: str = "needs_review"


class ScannedMedicineItemSchema(BaseModel):
    id: str
    medicine_name: ExtractedFieldSchema
    brand_name: ExtractedFieldSchema
    generic_name: ExtractedFieldSchema
    strength: ExtractedFieldSchema
    composition: ExtractedFieldSchema
    dosage_instruction: ExtractedFieldSchema
    frequency: ExtractedFieldSchema
    doses_per_day: Optional[ExtractedFieldSchema] = None
    timing: ExtractedFieldSchema
    time_slots: List[str] = []
    route: ExtractedFieldSchema
    duration_days: ExtractedFieldSchema
    quantity_prescribed: Optional[ExtractedFieldSchema] = None
    meal_relation: ExtractedFieldSchema
    doctor_additional_instructions: Optional[ExtractedFieldSchema] = None
    matched_medicine_id: Optional[str] = None
    candidate_matches: List[Dict[str, Any]] = []
    user_confirmed: bool = False


class PrescriptionConfirmRequest(BaseModel):
    items: List[ScannedMedicineItemSchema]
    doctor_name: Optional[str] = None
    prescription_date: Optional[str] = None
    follow_up_date: Optional[str] = None


class CompanionAskRequest(BaseModel):
    message: str
    language: str = "en"
    profile_id: Optional[str] = None
    conversation_id: Optional[str] = None
    medicine_id: Optional[str] = None
    medicine_name: Optional[str] = None
    companion_persona: str = "family"
    is_voice_input: bool = False
    speech_confidence: float = 0.92


class CompanionSpeakRequest(BaseModel):
    text: str
    language: str = "en"
    voice: Optional[str] = "charvi"


class CompanionAskResponse(BaseModel):
    conversation_id: str
    detected_language: str
    intent: str
    answer: str
    concise_summary: str
    sources: List[str] = []
    is_emergency: bool = False
    requires_confirmation: bool = False
    confirmation_prompt: Optional[str] = None
    suggested_action: Optional[str] = None
    medicine_card: Optional[Dict[str, Any]] = None
    routine_preview: Optional[List[Dict[str, Any]]] = None
    agent_trace: List[str] = []
    adapted_style: str = "concise"
    speaking_speed: str = "slow"
    timestamp: str


class ScheduleProposalRequest(BaseModel):
    profile_id: str
    prescription_id: Optional[str] = None
    medicine_name: str
    strength: str = ""
    dosage_instruction: str
    frequency_code: str = "1-0-1"
    doses_per_day: int = 1
    times: List[str] = []
    time_slots: List[str] = ["morning"]
    meal_relation: str = "after_food"
    duration_days: Optional[int] = None
    initial_quantity: Optional[int] = None
    follow_up_date: Optional[str] = None
    doctor_instructions: Optional[str] = None
    start_date: Optional[str] = None
    confirmed_by_user: bool = False
    is_simulated_demo: bool = False


class DoseResponseRequest(BaseModel):
    action: str  # taken | skipped | not_yet | remind_later | mark_missed
    note: Optional[str] = None


class PreferencesUpdateRequest(BaseModel):
    preferred_language: Optional[str] = None
    speaking_speed: Optional[str] = None
    explanation_style: Optional[str] = None
    elderly_simple_mode: Optional[bool] = None
    high_contrast_mode: Optional[bool] = None
    large_text_mode: Optional[bool] = None
    voice_responses_enabled: Optional[bool] = None
    memory_personalization_consent: Optional[bool] = None


class MemorySummaryUpdateRequest(BaseModel):
    summary_text: str
    is_user_approved: bool = True
