import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import relationship
from backend.app.core.database import Base


def new_id() -> str:
    return str(uuid.uuid4())


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(String, primary_key=True, default=new_id)
    email = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    full_name = Column(String, nullable=False)
    role = Column(String, default="patient")
    preferred_language = Column(String, default="en")
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)

    sessions = relationship("AuthSession", back_populates="user", cascade="all, delete-orphan")
    profiles = relationship("FamilyProfile", back_populates="owner", cascade="all, delete-orphan")
    preferences = relationship("UserPreference", back_populates="user", uselist=False, cascade="all, delete-orphan")
    conversations = relationship("Conversation", back_populates="user", cascade="all, delete-orphan")
    notifications = relationship("Notification", back_populates="user", cascade="all, delete-orphan")


class AuthSession(Base):
    __tablename__ = "auth_sessions"

    id = Column(String, primary_key=True, default=new_id)
    user_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    is_revoked = Column(Boolean, default=False)
    user_agent = Column(String, nullable=True)
    expires_at = Column(DateTime, nullable=False)
    created_at = Column(DateTime, default=utcnow)

    user = relationship("User", back_populates="sessions")


class FamilyProfile(Base):
    __tablename__ = "family_profiles"

    id = Column(String, primary_key=True, default=new_id)
    owner_user_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String, nullable=False)
    relation = Column(String, default="Self")
    age = Column(Integer, nullable=True)
    preferred_language = Column(String, default="en")
    elderly_simple_mode = Column(Boolean, default=True)
    is_primary = Column(Boolean, default=False)
    created_at = Column(DateTime, default=utcnow)

    owner = relationship("User", back_populates="profiles")
    permissions = relationship("CaregiverPermission", back_populates="profile", cascade="all, delete-orphan")
    prescriptions = relationship("Prescription", back_populates="profile", cascade="all, delete-orphan")
    schedules = relationship("MedicationSchedule", back_populates="profile", cascade="all, delete-orphan")


class CaregiverPermission(Base):
    __tablename__ = "caregiver_permissions"

    id = Column(String, primary_key=True, default=new_id)
    profile_id = Column(String, ForeignKey("family_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    caregiver_user_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    caregiver_name = Column(String, nullable=False)
    caregiver_email = Column(String, nullable=True)
    role = Column(String, default="caregiver")
    can_scan_prescriptions = Column(Boolean, default=True)
    can_manage_schedules = Column(Boolean, default=True)
    receive_missed_alerts = Column(Boolean, default=True)
    consent_granted = Column(Boolean, default=False)
    granted_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=utcnow)

    profile = relationship("FamilyProfile", back_populates="permissions")


class Prescription(Base):
    __tablename__ = "prescriptions"

    id = Column(String, primary_key=True, default=new_id)
    profile_id = Column(String, ForeignKey("family_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    uploaded_by_user_id = Column(String, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    doctor_name = Column(String, nullable=True)
    prescription_date = Column(String, nullable=True)
    follow_up_date = Column(String, nullable=True)
    is_handwritten = Column(Boolean, default=False)
    is_simulated_demo = Column(Boolean, default=False)
    verification_status = Column(String, default="needs_review")
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utcnow)

    profile = relationship("FamilyProfile", back_populates="prescriptions")
    images = relationship("PrescriptionImage", back_populates="prescription", cascade="all, delete-orphan")
    extractions = relationship("OcrExtraction", back_populates="prescription", cascade="all, delete-orphan")


class PrescriptionImage(Base):
    __tablename__ = "prescription_images"

    id = Column(String, primary_key=True, default=new_id)
    prescription_id = Column(String, ForeignKey("prescriptions.id", ondelete="CASCADE"), nullable=False, index=True)
    page_number = Column(Integer, default=1)
    file_path = Column(String, nullable=False)
    mime_type = Column(String, default="image/jpeg")
    preprocessed_path = Column(String, nullable=True)
    width = Column(Integer, nullable=True)
    height = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=utcnow)

    prescription = relationship("Prescription", back_populates="images")


class OcrExtraction(Base):
    __tablename__ = "ocr_extractions"

    id = Column(String, primary_key=True, default=new_id)
    prescription_id = Column(String, ForeignKey("prescriptions.id", ondelete="CASCADE"), nullable=False, index=True)
    provider_used = Column(String, nullable=False)
    raw_text = Column(Text, nullable=False)
    overall_confidence = Column(Float, default=0.0)
    extracted_items_json = Column(Text, nullable=False, default="[]")
    confirmed_by_user = Column(Boolean, default=False)
    confirmed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=utcnow)

    prescription = relationship("Prescription", back_populates="extractions")


class MedicineReferenceSource(Base):
    __tablename__ = "medicine_reference_sources"

    id = Column(String, primary_key=True, default=new_id)
    source_name = Column(String, nullable=False)
    source_url = Column(String, nullable=True)
    authority = Column(String, nullable=False)
    last_verified_date = Column(String, nullable=False)
    created_at = Column(DateTime, default=utcnow)

    medicines = relationship("Medicine", back_populates="source")


class Medicine(Base):
    __tablename__ = "medicines"

    id = Column(String, primary_key=True, default=new_id)
    brand_name = Column(String, index=True, nullable=False)
    generic_name = Column(String, index=True, nullable=False)
    active_ingredients = Column(String, nullable=False)
    strength = Column(String, nullable=True)
    dosage_form = Column(String, default="Tablet")
    manufacturer = Column(String, nullable=True)
    common_uses_json = Column(Text, nullable=False)
    mechanism_json = Column(Text, nullable=False)
    precautions_json = Column(Text, nullable=False)
    side_effects_json = Column(Text, nullable=False)
    storage_instructions_json = Column(Text, nullable=True)
    interactions_json = Column(Text, nullable=True)
    source_id = Column(String, ForeignKey("medicine_reference_sources.id"), nullable=True)
    is_verified = Column(Boolean, default=True)
    last_updated = Column(String, nullable=False)

    source = relationship("MedicineReferenceSource", back_populates="medicines")


class MedicationSchedule(Base):
    __tablename__ = "medication_schedules"

    id = Column(String, primary_key=True, default=new_id)
    profile_id = Column(String, ForeignKey("family_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    prescription_id = Column(String, ForeignKey("prescriptions.id", ondelete="SET NULL"), nullable=True)
    medicine_id = Column(String, ForeignKey("medicines.id", ondelete="SET NULL"), nullable=True)
    medicine_name = Column(String, nullable=False)
    strength = Column(String, nullable=True)
    dosage_instruction = Column(String, nullable=False)
    frequency_code = Column(String, nullable=False)
    doses_per_day = Column(Integer, default=1)
    times_json = Column(Text, nullable=False)
    time_slots_json = Column(Text, default='["morning"]')  # morning | afternoon | evening | night
    meal_relation = Column(String, default="after_food")
    start_date = Column(String, nullable=False)
    end_date = Column(String, nullable=False)
    duration_days = Column(Integer, default=30)
    initial_quantity = Column(Integer, nullable=True)
    remaining_quantity = Column(Integer, nullable=True)
    quantity_is_estimate = Column(Boolean, default=True)
    follow_up_date = Column(String, nullable=True)
    doctor_instructions = Column(Text, nullable=True)
    reminders_enabled = Column(Boolean, default=True)
    confirmed_by_user = Column(Boolean, default=False)
    is_active = Column(Boolean, default=True)
    is_simulated_demo = Column(Boolean, default=False)
    created_at = Column(DateTime, default=utcnow)

    profile = relationship("FamilyProfile", back_populates="schedules")
    doses = relationship("ScheduledDose", back_populates="schedule", cascade="all, delete-orphan")


class ScheduledDose(Base):
    __tablename__ = "scheduled_doses"

    id = Column(String, primary_key=True, default=new_id)
    schedule_id = Column(String, ForeignKey("medication_schedules.id", ondelete="CASCADE"), nullable=False, index=True)
    profile_id = Column(String, ForeignKey("family_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    time_slot = Column(String, default="morning")  # morning | afternoon | evening | night
    scheduled_date = Column(String, nullable=False, index=True)
    scheduled_time = Column(String, nullable=False)
    status = Column(String, default="Unconfirmed", index=True)  # Confirmed | Skipped | Missed | Unconfirmed
    snoozed_until = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=utcnow)

    schedule = relationship("MedicationSchedule", back_populates="doses")
    confirmations = relationship("DoseConfirmation", back_populates="dose", cascade="all, delete-orphan")


class DoseConfirmation(Base):
    __tablename__ = "dose_confirmations"

    id = Column(String, primary_key=True, default=new_id)
    dose_id = Column(String, ForeignKey("scheduled_doses.id", ondelete="CASCADE"), nullable=False, index=True)
    action = Column(String, nullable=False)  # taken | skipped | not_yet | remind_later | mark_missed
    confirmed_by_user_id = Column(String, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    note = Column(String, nullable=True)
    created_at = Column(DateTime, default=utcnow)

    dose = relationship("ScheduledDose", back_populates="confirmations")


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(String, primary_key=True, default=new_id)
    user_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    profile_id = Column(String, nullable=True)
    category = Column(String, default="reminder")  # reminder | completion | refill | followup | caregiver_alert | safety
    title = Column(String, nullable=False)
    message = Column(Text, nullable=False)
    is_read = Column(Boolean, default=False)
    created_at = Column(DateTime, default=utcnow)

    user = relationship("User", back_populates="notifications")


class Conversation(Base):
    __tablename__ = "conversations"

    id = Column(String, primary_key=True, default=new_id)
    user_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    profile_id = Column(String, nullable=True)
    title = Column(String, default="Medicine Conversation")
    language = Column(String, default="en")
    pending_followup_intent = Column(String, nullable=True)
    pending_medicine_name = Column(String, nullable=True)
    pending_medicine_id = Column(String, nullable=True)
    created_at = Column(DateTime, default=utcnow)

    user = relationship("User", back_populates="conversations")
    messages = relationship("ConversationMessage", back_populates="conversation", cascade="all, delete-orphan")


class ConversationMessage(Base):
    __tablename__ = "conversation_messages"

    id = Column(String, primary_key=True, default=new_id)
    conversation_id = Column(String, ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False, index=True)
    role = Column(String, nullable=False)
    content = Column(Text, nullable=False)
    language = Column(String, default="en")
    agent_trace_json = Column(Text, nullable=True)
    sources_json = Column(Text, nullable=True)
    is_emergency = Column(Boolean, default=False)
    created_at = Column(DateTime, default=utcnow)

    conversation = relationship("Conversation", back_populates="messages")


class UserPreference(Base):
    __tablename__ = "user_preferences"

    id = Column(String, primary_key=True, default=new_id)
    user_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    preferred_language = Column(String, default="en")
    speaking_speed = Column(String, default="slow")
    explanation_style = Column(String, default="concise")
    elderly_simple_mode = Column(Boolean, default=True)
    high_contrast_mode = Column(Boolean, default=False)
    large_text_mode = Column(Boolean, default=False)
    voice_responses_enabled = Column(Boolean, default=True)
    memory_personalization_consent = Column(Boolean, default=True)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)

    user = relationship("User", back_populates="preferences")


class MemorySummary(Base):
    __tablename__ = "memory_summaries"

    id = Column(String, primary_key=True, default=new_id)
    user_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    category = Column(String, default="communication_preference")
    summary_text = Column(Text, nullable=False)
    is_user_approved = Column(Boolean, default=True)
    created_at = Column(DateTime, default=utcnow)


class ConsentRecord(Base):
    __tablename__ = "consent_records"

    id = Column(String, primary_key=True, default=new_id)
    user_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    consent_type = Column(String, nullable=False)
    granted = Column(Boolean, default=False)
    scope_description = Column(Text, nullable=False)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(String, primary_key=True, default=new_id)
    user_id = Column(String, nullable=True, index=True)
    action = Column(String, nullable=False)
    resource_type = Column(String, nullable=False)
    resource_id = Column(String, nullable=True)
    details_json = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utcnow)
