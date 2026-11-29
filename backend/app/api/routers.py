import json
import os
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from backend.app.agents.identification_agent import MedicineIdentificationAgent
from backend.app.agents.prescription_agent import PrescriptionIntelligenceAgent
from backend.app.agents.reminder_agent import ReminderAgent
from backend.app.agents.schedule_agent import MedicationScheduleAgent
from backend.app.api.deps import get_current_user
from backend.app.core.settings import get_settings
from backend.app.core.logging_and_limits import rate_limit_dependency
from backend.app.core.database import get_db
from backend.app.agents.pillvision_graph import pillvision_graph
from backend.app.agents.memory import adapt_preferences_from_interaction
from backend.app.models.entities import (
    AuthSession,
    CaregiverPermission,
    ConsentRecord,
    Conversation,
    ConversationMessage,
    DoseConfirmation,
    FamilyProfile,
    MedicationSchedule,
    Medicine,
    MedicineReferenceSource,
    MemorySummary,
    Notification,
    OcrExtraction,
    Prescription,
    PrescriptionImage,
    ScheduledDose,
    User,
)
from backend.app.services.notifications import dispatch_missed_dose_alert_if_consented
from backend.app.services.medicine_catalog import match_medicine_candidates
from backend.app.models.repositories import get_or_create_preferences
from backend.app.api.schemas import (
    AuthTokenResponse,
    CaregiverInviteRequest,
    CompanionAskRequest,
    CompanionAskResponse,
    CompanionSpeakRequest,
    DoseResponseRequest,
    FamilyProfileCreate,
    MemorySummaryUpdateRequest,
    PreferencesUpdateRequest,
    PrescriptionConfirmRequest,
    ScheduleProposalRequest,
    UserLoginRequest,
    UserProfileOut,
    UserRegisterRequest,
)
from backend.app.core.auth import create_access_token, hash_password, verify_password
from backend.app.core.permissions import assert_profile_access, log_audit_event
from backend.app.services.llm_providers import LLMProviderAdapter
from backend.app.services.ocr_pipeline import (
    OCRProviderAdapter,
    extract_text_from_pdf,
    preprocess_image_bytes,
    validate_upload,
)
from backend.app.services.tracking_and_reminders import compute_inventory_and_reminders
from backend.app.services.voice_adapters import VoiceProviderAdapter
from backend.app.services.voice_engine import synthesize_speech, transcribe_audio

router = APIRouter(dependencies=[Depends(rate_limit_dependency)])


@router.post("/auth/register", response_model=AuthTokenResponse, tags=["Authentication"])
def register_user(req: UserRegisterRequest, db: Session = Depends(get_db)):
    if db.query(User).filter(User.email == req.email).first():
        raise HTTPException(status_code=400, detail="Email is already registered.")
    user = User(
        email=req.email,
        hashed_password=hash_password(req.password),
        full_name=req.full_name,
        preferred_language=req.preferred_language,
        role=req.role if req.role in ("patient", "caregiver") else "patient",
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    get_or_create_preferences(db, user.id, req.preferred_language)
    profile = FamilyProfile(
        owner_user_id=user.id,
        name=f"{user.full_name} (Self)",
        relation="Self",
        preferred_language=req.preferred_language,
        is_primary=True,
    )
    db.add(profile)
    sess = AuthSession(user_id=user.id, expires_at=datetime.now(timezone.utc) + timedelta(days=7))
    db.add(sess)
    db.commit()
    db.refresh(sess)

    log_audit_event(db, user.id, "USER_REGISTERED", "user", user.id)
    token = create_access_token(subject=user.id, session_id=sess.id)
    return AuthTokenResponse(
        access_token=token,
        user_id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        preferred_language=user.preferred_language,
    )


@router.post("/auth/login", response_model=AuthTokenResponse, tags=["Authentication"])
def login_user(req: UserLoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == req.email, User.is_active.is_(True)).first()
    if not user or not verify_password(req.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    sess = AuthSession(user_id=user.id, expires_at=datetime.now(timezone.utc) + timedelta(days=7))
    db.add(sess)
    db.commit()
    db.refresh(sess)
    token = create_access_token(subject=user.id, session_id=sess.id)
    return AuthTokenResponse(
        access_token=token,
        user_id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        preferred_language=user.preferred_language,
    )


@router.get("/auth/me", response_model=UserProfileOut, tags=["Authentication"])
def get_me(user: User = Depends(get_current_user)):
    return UserProfileOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        preferred_language=user.preferred_language,
    )


@router.delete("/auth/account", tags=["Authentication"])
def delete_my_account(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    user_id = user.id
    log_audit_event(db, user_id, "ACCOUNT_DELETED", "user", user_id)
    db.delete(user)
    db.commit()
    return {"status": "deleted", "user_id": user_id}


@router.get("/profiles/", tags=["Family & Caregivers"])
def list_profiles(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    own = db.query(FamilyProfile).filter(FamilyProfile.owner_user_id == user.id).all()
    shared_ids = [
        p.profile_id
        for p in db.query(CaregiverPermission)
        .filter(
            CaregiverPermission.caregiver_user_id == user.id,
            CaregiverPermission.consent_granted.is_(True),
        )
        .all()
    ]
    shared = db.query(FamilyProfile).filter(FamilyProfile.id.in_(shared_ids)).all() if shared_ids else []
    combined = {p.id: p for p in (own + shared)}.values()
    result = []
    for p in combined:
        perms = db.query(CaregiverPermission).filter(CaregiverPermission.profile_id == p.id).all()
        result.append({
            "id": p.id,
            "name": p.name,
            "relation": p.relation,
            "age": p.age,
            "preferred_language": p.preferred_language,
            "elderly_simple_mode": p.elderly_simple_mode,
            "is_primary": p.is_primary,
            "caregivers": [
                {
                    "id": c.id,
                    "caregiver_name": c.caregiver_name,
                    "role": c.role,
                    "consent_granted": c.consent_granted,
                    "receive_missed_alerts": c.receive_missed_alerts,
                }
                for c in perms
            ],
        })
    return result


@router.post("/profiles/", tags=["Family & Caregivers"])
def create_family_profile(req: FamilyProfileCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    profile = FamilyProfile(
        owner_user_id=user.id,
        name=req.name,
        relation=req.relation,
        age=req.age,
        preferred_language=req.preferred_language,
        elderly_simple_mode=req.elderly_simple_mode,
        is_primary=False,
    )
    db.add(profile)
    db.commit()
    db.refresh(profile)
    log_audit_event(db, user.id, "PROFILE_CREATED", "family_profile", profile.id)
    return {"id": profile.id, "name": profile.name, "relation": profile.relation}


@router.post("/profiles/invite-caregiver", tags=["Family & Caregivers"])
def invite_caregiver(req: CaregiverInviteRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    profile = assert_profile_access(db, user, req.profile_id)
    if profile.owner_user_id != user.id:
        raise HTTPException(status_code=403, detail="Only the profile owner can authorize caregivers.")
    if not req.consent_granted:
        raise HTTPException(status_code=400, detail="Explicit consent must be granted before authorizing a caregiver.")

    caregiver_user = db.query(User).filter(User.email == req.caregiver_email).first() if req.caregiver_email else None
    perm = CaregiverPermission(
        profile_id=profile.id,
        caregiver_user_id=caregiver_user.id if caregiver_user else None,
        caregiver_name=req.caregiver_name,
        caregiver_email=req.caregiver_email,
        role=req.role,
        can_scan_prescriptions=req.can_scan_prescriptions,
        can_manage_schedules=req.can_manage_schedules,
        receive_missed_alerts=req.receive_missed_alerts,
        consent_granted=True,
        granted_at=datetime.now(timezone.utc),
    )
    db.add(perm)
    db.add(
        ConsentRecord(
            user_id=user.id,
            consent_type="caregiver_sharing",
            granted=True,
            scope_description=f"Authorized {req.caregiver_name} for profile {profile.name}",
        )
    )
    db.commit()
    db.refresh(perm)
    log_audit_event(db, user.id, "CAREGIVER_CONSENT_GRANTED", "caregiver_permission", perm.id)
    return {"id": perm.id, "caregiver_name": perm.caregiver_name, "consent_granted": True}


@router.post("/prescriptions/scan", tags=["Prescriptions & OCR"])
async def scan_prescription(
    profile_id: str = Form(...),
    is_handwritten: bool = Form(False),
    is_simulated_demo: bool = Form(False),
    rotation_degrees: int = Form(0),
    sample_text: Optional[str] = Form(None),
    browser_ocr_text: Optional[str] = Form(None),
    file: Optional[UploadFile] = File(None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_profile_access(db, user, profile_id)
    settings = get_settings()
    ocr_adapter = OCRProviderAdapter(gemini_api_key=settings.GEMINI_API_KEY)
    rx_agent = PrescriptionIntelligenceAgent()

    raw_text = ""
    provider_used = "sample_text" if is_simulated_demo else "browser_tesseract"
    base_conf = 0.90
    saved_path = None
    mime_type = "text/plain"

    if sample_text:
        raw_text = sample_text
        provider_used = "simulated_demo_sample" if is_simulated_demo else "manual_text"
    elif browser_ocr_text and not file:
        raw_text = browser_ocr_text
        provider_used = "browser_tesseract_ocr"
        base_conf = 0.82
    elif file:
        content = await file.read()
        ok, err = validate_upload(file.filename or "", content)
        if not ok:
            raise HTTPException(status_code=400, detail=err)

        ext = os.path.splitext(file.filename or "")[1].lower()
        saved_name = f"{uuid.uuid4().hex}{ext}"
        saved_path = os.path.join(settings.UPLOAD_DIR, saved_name)
        with open(saved_path, "wb") as f:
            f.write(content)

        if ext == ".pdf":
            mime_type = "application/pdf"
            raw_text, _pages = extract_text_from_pdf(content)
            provider_used = "pypdf_text_extractor"
            base_conf = 0.88 if raw_text else 0.0
        else:
            mime_type = file.content_type or "image/jpeg"
            pre_bytes, _w, _h, lap_var = preprocess_image_bytes(content, rotation_degrees)
            ocr_res = ocr_adapter.run_ocr(pre_bytes)
            provider_used = ocr_res.get("provider", "unavailable")
            raw_text = ocr_res.get("raw_text") or (browser_ocr_text or "")
            base_conf = float(ocr_res.get("confidence", 0.0))
            if not raw_text and browser_ocr_text:
                raw_text = browser_ocr_text
                provider_used = "opencv_preprocessed+browser_ocr"
                base_conf = 0.78 if lap_var > 40 else 0.58

    parsed = rx_agent.analyze_ocr_text(
        raw_text=raw_text,
        base_confidence=base_conf,
        is_handwritten=is_handwritten,
    )

    rx = Prescription(
        profile_id=profile_id,
        uploaded_by_user_id=user.id,
        doctor_name=parsed.get("doctor_name"),
        prescription_date=parsed.get("prescription_date"),
        follow_up_date=parsed.get("follow_up_date"),
        is_handwritten=is_handwritten,
        is_simulated_demo=is_simulated_demo,
        verification_status="needs_review",
    )
    db.add(rx)
    db.commit()
    db.refresh(rx)

    if saved_path:
        db.add(PrescriptionImage(prescription_id=rx.id, file_path=saved_path, mime_type=mime_type))

    extraction = OcrExtraction(
        prescription_id=rx.id,
        provider_used=provider_used,
        raw_text=raw_text,
        overall_confidence=parsed["overall_confidence"],
        extracted_items_json=json.dumps(parsed["items"]),
        confirmed_by_user=False,
    )
    db.add(extraction)
    db.commit()
    log_audit_event(db, user.id, "PRESCRIPTION_SCANNED", "prescription", rx.id, {"provider": provider_used})

    return {
        "prescription_id": rx.id,
        "provider_used": provider_used,
        "ocr_status": ocr_adapter.get_status(),
        "is_handwritten": is_handwritten,
        "is_simulated_demo": is_simulated_demo,
        "verification_status": rx.verification_status,
        "doctor_name": rx.doctor_name,
        "prescription_date": rx.prescription_date,
        "follow_up_date": rx.follow_up_date,
        "overall_confidence": parsed["overall_confidence"],
        "raw_text": raw_text,
        "items": parsed["items"],
    }


@router.get("/prescriptions/", tags=["Prescriptions & OCR"])
def list_prescriptions(profile_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    assert_profile_access(db, user, profile_id)
    rxs = db.query(Prescription).filter(Prescription.profile_id == profile_id).order_by(Prescription.created_at.desc()).all()
    out = []
    for rx in rxs:
        ext = db.query(OcrExtraction).filter(OcrExtraction.prescription_id == rx.id).first()
        out.append({
            "id": rx.id,
            "doctor_name": rx.doctor_name,
            "prescription_date": rx.prescription_date,
            "follow_up_date": rx.follow_up_date,
            "is_handwritten": rx.is_handwritten,
            "is_simulated_demo": rx.is_simulated_demo,
            "verification_status": rx.verification_status,
            "created_at": rx.created_at.isoformat(),
            "overall_confidence": ext.overall_confidence if ext else 0.0,
            "provider_used": ext.provider_used if ext else "unknown",
            "items": json.loads(ext.extracted_items_json) if ext else [],
        })
    return out


@router.post("/prescriptions/{prescription_id}/confirm", tags=["Prescriptions & OCR"])
def confirm_prescription_extraction(
    prescription_id: str,
    req: PrescriptionConfirmRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rx = db.query(Prescription).filter(Prescription.id == prescription_id).first()
    if not rx:
        raise HTTPException(status_code=404, detail="Prescription not found.")
    assert_profile_access(db, user, rx.profile_id)

    ext = db.query(OcrExtraction).filter(OcrExtraction.prescription_id == rx.id).first()
    if ext:
        confirmed_items = [item.model_dump() for item in req.items]
        for item in confirmed_items:
            item["user_confirmed"] = True
        ext.extracted_items_json = json.dumps(confirmed_items)
        ext.confirmed_by_user = True
        ext.confirmed_at = datetime.now(timezone.utc)

    rx.doctor_name = req.doctor_name or rx.doctor_name
    rx.prescription_date = req.prescription_date or rx.prescription_date
    rx.follow_up_date = req.follow_up_date or rx.follow_up_date
    rx.verification_status = "verified"
    db.commit()
    log_audit_event(db, user.id, "PRESCRIPTION_CONFIRMED", "prescription", rx.id)
    return {
        "prescription_id": rx.id,
        "verification_status": "verified",
        "routine_offer_prompt": "I've understood your prescription. Would you like me to create a daily medicine routine so you don't forget your medicines?",
    }


@router.get("/medicines/", tags=["Medicines & RAG"])
def search_medicine_catalog(q: Optional[str] = None, db: Session = Depends(get_db)):
    if q:
        matches = match_medicine_candidates(q, limit=5)
        return [m["medicine"] for m in matches]

    db_meds = db.query(Medicine).all()
    out = []
    for m in db_meds:
        src = db.query(MedicineReferenceSource).filter(MedicineReferenceSource.id == m.source_id).first()
        out.append({
            "id": m.id,
            "brand_name": m.brand_name,
            "generic_name": m.generic_name,
            "active_ingredients": m.active_ingredients,
            "strength": m.strength,
            "dosage_form": m.dosage_form,
            "manufacturer": m.manufacturer,
            "common_uses": json.loads(m.common_uses_json),
            "mechanism": json.loads(m.mechanism_json),
            "precautions": json.loads(m.precautions_json),
            "side_effects": json.loads(m.side_effects_json),
            "storage_instructions": json.loads(m.storage_instructions_json or "{}"),
            "interactions": json.loads(m.interactions_json or "{}"),
            "source_name": src.source_name if src else "Standard Reference",
            "authority": src.authority if src else "Verified Formulary",
            "last_verified_date": m.last_updated,
            "is_verified": m.is_verified,
        })
    return out


@router.get("/medicines/identify", tags=["Medicines & RAG"])
def identify_medicine(query: str):
    return MedicineIdentificationAgent().identify(query)


@router.get("/companion/providers", tags=["AI Companion & Voice"])
def get_provider_capabilities():
    s = get_settings()
    llm = LLMProviderAdapter(s.GROQ_API_KEY, s.GEMINI_API_KEY, s.SERPAPI_API_KEY)
    voice = VoiceProviderAdapter(s.SARVAM_API_KEY, s.BHASHINI_API_KEY, s.BHASHINI_USER_ID)
    ocr = OCRProviderAdapter(s.GEMINI_API_KEY)
    return {"llm": llm.provider_status(), "voice": voice.get_capabilities(), "ocr": ocr.get_status()}


@router.post("/companion/transcribe", tags=["AI Companion & Voice"])
async def transcribe_companion_voice(
    audio: UploadFile = File(...),
    language: str = Form("en"),
):
    """
    Transcribe uploaded audio to text.
    - With SARVAM_API_KEY: uses Sarvam Saarika ASR
    - Without key: returns use_browser=True so frontend falls back to Web Speech API
    """
    raw_bytes = await audio.read()
    if not raw_bytes or len(raw_bytes) <= 44:
        return {"transcript": "", "language": language, "provider": "empty", "use_browser": False}

    settings = get_settings()
    result = transcribe_audio(raw_bytes, language=language, filename=audio.filename or "voice_query.wav")
    return result


@router.post("/companion/speak", tags=["AI Companion & Voice"])
def speak_companion_voice(req: CompanionSpeakRequest):
    """
    Text-to-Speech synthesis.
    - With SARVAM_API_KEY: uses Sarvam Bulbul TTS → returns audio_url
    - Without key: returns use_browser_tts=True so frontend uses browser SpeechSynthesis
    """
    import re
    clean_text = re.sub(r"[•*`#]+", " ", (req.text or "")).strip()
    clean_text = re.sub(r"\s+", " ", clean_text)
    if not clean_text or not any(ch.isalnum() for ch in clean_text):
        raise HTTPException(status_code=422, detail="Text must contain speakable words.")

    settings = get_settings()
    result = synthesize_speech(
        text=clean_text,
        language=req.language or "en",
        voice=req.voice or "charvi",
        upload_dir=settings.UPLOAD_DIR,
    )
    return result


@router.post("/companion/ask", response_model=CompanionAskResponse, tags=["AI Companion & Voice"])
def ask_companion(
    req: CompanionAskRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prefs = adapt_preferences_from_interaction(db, user.id, req.message, req.language)
    profile_id = req.profile_id or "profile-demo-self"

    if req.is_voice_input and req.speech_confidence < 0.35:
        conv_id = req.conversation_id or uuid.uuid4().hex
        noise_msg = "I couldn't hear that clearly due to background noise. Could you please repeat, or type your question?"
        return CompanionAskResponse(
            conversation_id=conv_id,
            detected_language=req.language,
            intent="unclear_speech",
            answer=noise_msg,
            concise_summary=noise_msg,
            requires_confirmation=True,
            confirmation_prompt=noise_msg,
            agent_trace=["VoiceNoiseCheck"],
            adapted_style=prefs.explanation_style,
            speaking_speed=prefs.speaking_speed,
            timestamp=datetime.now(timezone.utc).isoformat(),
        )

    conv: Optional[Conversation] = None
    if req.conversation_id:
        conv = db.query(Conversation).filter(Conversation.id == req.conversation_id, Conversation.user_id == user.id).first()
    if not conv:
        conv = Conversation(user_id=user.id, profile_id=profile_id, language=req.language, title=req.message[:60])
        db.add(conv)
        db.commit()
        db.refresh(conv)

    def _safe_json_list(raw: Optional[str], fallback: list[str]) -> list[str]:
        if not raw:
            return fallback
        try:
            parsed = json.loads(raw)
            return parsed if isinstance(parsed, list) else fallback
        except Exception:
            return fallback

    # Load active confirmed schedules, today's doses, & inventory context for accurate tracking answers
    scheds = db.query(MedicationSchedule).filter(
        MedicationSchedule.profile_id == profile_id,
        MedicationSchedule.is_active.is_(True),
    ).all()
    sched_by_id = {s.id: s for s in scheds}
    sched_ctx = [
        {
            "id": s.id,
            "medicine_id": s.medicine_id,
            "medicine_name": s.medicine_name,
            "strength": s.strength or "",
            "dosage_instruction": s.dosage_instruction,
            "frequency_code": s.frequency_code,
            "doses_per_day": s.doses_per_day,
            "times": _safe_json_list(s.times_json, []),
            "time_slots": _safe_json_list(s.time_slots_json, ["morning"]),
            "meal_relation": s.meal_relation,
            "initial_quantity": s.initial_quantity,
            "remaining_quantity": s.remaining_quantity,
            "end_date": s.end_date,
        }
        for s in scheds
    ]
    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    today_doses = (
        db.query(ScheduledDose)
        .filter(ScheduledDose.profile_id == profile_id, ScheduledDose.scheduled_date == today_str)
        .order_by(ScheduledDose.scheduled_time.asc())
        .all()
    )
    today_doses_ctx = [
        {
            "id": d.id,
            "schedule_id": d.schedule_id,
            "medicine_id": sched_by_id[d.schedule_id].medicine_id if d.schedule_id in sched_by_id else None,
            "medicine_name": sched_by_id[d.schedule_id].medicine_name if d.schedule_id in sched_by_id else "Medicine",
            "strength": sched_by_id[d.schedule_id].strength if d.schedule_id in sched_by_id else "",
            "dosage_instruction": sched_by_id[d.schedule_id].dosage_instruction if d.schedule_id in sched_by_id else "",
            "frequency_code": sched_by_id[d.schedule_id].frequency_code if d.schedule_id in sched_by_id else "",
            "meal_relation": sched_by_id[d.schedule_id].meal_relation if d.schedule_id in sched_by_id else "after_food",
            "time_slot": d.time_slot,
            "scheduled_time": d.scheduled_time,
            "scheduled_date": d.scheduled_date,
            "status": d.status,
        }
        for d in today_doses
    ]
    inv_ctx = compute_inventory_and_reminders(db, profile_id)

    result = pillvision_graph.invoke(
        {
            "user_input": req.message,
            "preferred_language": req.language,
            "detected_language": req.language,
            "explanation_style": prefs.explanation_style,
            "companion_persona": req.companion_persona or "family",
            "user_name": user.full_name or "friend",
            "medicine_id": req.medicine_id,
            "medicine_name": req.medicine_name,
            "pending_followup_intent": conv.pending_followup_intent,
            "pending_medicine_name": conv.pending_medicine_name,
            "pending_medicine_id": conv.pending_medicine_id,
            "schedule_context": sched_ctx,
            "today_doses_context": today_doses_ctx,
            "inventory_context": inv_ctx,
            "intent": "medicine_question",
            "is_emergency": False,
            "safety_blocked": False,
            "requires_confirmation": False,
            "confirmation_prompt": None,
            "suggested_action": None,
            "new_pending_followup": None,
            "new_pending_med_name": None,
            "new_pending_med_id": None,
            "rag_result": {},
            "identification_result": {},
            "medicine_card": None,
            "routine_preview": None,
            "answer": "",
            "concise_summary": "",
            "sources": [],
            "agent_trace": [],
        },
        config={"configurable": {"thread_id": conv.id}},
    )

    conv.pending_followup_intent = result.get("new_pending_followup")
    conv.pending_medicine_name = result.get("new_pending_med_name")
    conv.pending_medicine_id = result.get("new_pending_med_id")

    db.add(ConversationMessage(conversation_id=conv.id, role="user", content=req.message, language=result["detected_language"]))
    db.add(
        ConversationMessage(
            conversation_id=conv.id,
            role="assistant",
            content=result["answer"],
            language=result["detected_language"],
            agent_trace_json=json.dumps(result["agent_trace"]),
            sources_json=json.dumps(result["sources"]),
            is_emergency=result["is_emergency"],
        )
    )
    db.commit()

    return CompanionAskResponse(
        conversation_id=conv.id,
        detected_language=result["detected_language"],
        intent=result["intent"],
        answer=result["answer"],
        concise_summary=result["concise_summary"],
        sources=result["sources"],
        is_emergency=result["is_emergency"],
        requires_confirmation=result["requires_confirmation"],
        confirmation_prompt=result.get("confirmation_prompt"),
        suggested_action=result.get("suggested_action"),
        medicine_card=result.get("medicine_card"),
        routine_preview=result.get("routine_preview"),
        agent_trace=result["agent_trace"],
        adapted_style=prefs.explanation_style,
        speaking_speed=prefs.speaking_speed,
        timestamp=datetime.now(timezone.utc).isoformat(),
    )


@router.get("/companion/conversations", tags=["AI Companion & Voice"])
def list_conversations(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    convs = db.query(Conversation).filter(Conversation.user_id == user.id).order_by(Conversation.created_at.desc()).limit(15).all()
    out = []
    for c in convs:
        msgs = db.query(ConversationMessage).filter(ConversationMessage.conversation_id == c.id).order_by(ConversationMessage.created_at.asc()).all()
        out.append({
            "id": c.id,
            "title": c.title,
            "language": c.language,
            "created_at": c.created_at.isoformat(),
            "messages": [
                {
                    "id": m.id,
                    "role": m.role,
                    "content": m.content,
                    "is_emergency": m.is_emergency,
                    "sources": json.loads(m.sources_json or "[]"),
                    "agent_trace": json.loads(m.agent_trace_json or "[]"),
                }
                for m in msgs
            ],
        })
    return out


@router.post("/schedules/", tags=["Schedules & Reminders"])
def create_schedule(req: ScheduleProposalRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    assert_profile_access(db, user, req.profile_id, require_schedule_write=True)
    sched_agent = MedicationScheduleAgent()
    existing = [
        {"medicine_name": s.medicine_name, "is_active": s.is_active}
        for s in db.query(MedicationSchedule).filter(MedicationSchedule.profile_id == req.profile_id).all()
    ]
    check = sched_agent.propose_and_validate(
        medicine_name=req.medicine_name,
        times=req.times,
        duration_days=req.duration_days,
        confirmed_by_user=req.confirmed_by_user,
        existing_schedules=existing,
    )
    if check["issues"]:
        raise HTTPException(status_code=400, detail="; ".join(check["issues"]))

    start_date = req.start_date or check["start_date"]
    doses_per_day = max(1, req.doses_per_day or len(req.times))
    dur_days = req.duration_days or 30
    init_qty = req.initial_quantity if req.initial_quantity is not None else (dur_days * doses_per_day)

    slots = req.time_slots if req.time_slots else ["morning" if t < "12:00" else ("afternoon" if t < "17:00" else ("evening" if t < "20:00" else "night")) for t in req.times]

    sched = MedicationSchedule(
        profile_id=req.profile_id,
        prescription_id=req.prescription_id,
        medicine_name=req.medicine_name,
        strength=req.strength,
        dosage_instruction=req.dosage_instruction,
        frequency_code=req.frequency_code,
        doses_per_day=doses_per_day,
        times_json=json.dumps(req.times),
        time_slots_json=json.dumps(slots),
        meal_relation=req.meal_relation,
        start_date=start_date,
        end_date=check["end_date"],
        duration_days=dur_days,
        initial_quantity=init_qty,
        remaining_quantity=init_qty,
        quantity_is_estimate=(req.initial_quantity is None),
        follow_up_date=req.follow_up_date,
        doctor_instructions=req.doctor_instructions,
        reminders_enabled=True,
        confirmed_by_user=True,
        is_active=True,
        is_simulated_demo=req.is_simulated_demo,
    )
    db.add(sched)
    db.commit()
    db.refresh(sched)

    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    for idx, tm in enumerate(req.times):
        slot = slots[idx] if idx < len(slots) else ("morning" if tm < "12:00" else ("afternoon" if tm < "17:00" else ("evening" if tm < "20:00" else "night")))
        db.add(
            ScheduledDose(
                schedule_id=sched.id,
                profile_id=req.profile_id,
                time_slot=slot,
                scheduled_date=today_str,
                scheduled_time=tm,
                status="Unconfirmed",
            )
        )
    db.commit()
    log_audit_event(db, user.id, "SCHEDULE_CREATED", "medication_schedule", sched.id)
    return {
        "id": sched.id,
        "medicine_name": sched.medicine_name,
        "times": req.times,
        "time_slots": slots,
        "initial_quantity": init_qty,
        "remaining_quantity": init_qty,
        "conflicts": check["conflicts"],
    }


@router.get("/schedules/", tags=["Schedules & Reminders"])
def list_schedules(profile_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    assert_profile_access(db, user, profile_id)
    rows = db.query(MedicationSchedule).filter(MedicationSchedule.profile_id == profile_id).order_by(MedicationSchedule.created_at.desc()).all()
    return [
        {
            "id": s.id,
            "profile_id": s.profile_id,
            "medicine_name": s.medicine_name,
            "strength": s.strength,
            "dosage_instruction": s.dosage_instruction,
            "frequency_code": s.frequency_code,
            "doses_per_day": s.doses_per_day,
            "times": json.loads(s.times_json),
            "time_slots": json.loads(s.time_slots_json or '["morning"]'),
            "meal_relation": s.meal_relation,
            "duration_days": s.duration_days,
            "start_date": s.start_date,
            "end_date": s.end_date,
            "initial_quantity": s.initial_quantity,
            "remaining_quantity": s.remaining_quantity,
            "quantity_is_estimate": s.quantity_is_estimate,
            "follow_up_date": s.follow_up_date,
            "reminders_enabled": s.reminders_enabled,
            "confirmed_by_user": s.confirmed_by_user,
            "is_active": s.is_active,
            "is_simulated_demo": s.is_simulated_demo,
        }
        for s in rows
    ]


@router.get("/reminders/today", tags=["Schedules & Reminders"])
def get_today_doses(profile_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    assert_profile_access(db, user, profile_id)
    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    doses = db.query(ScheduledDose).filter(ScheduledDose.profile_id == profile_id, ScheduledDose.scheduled_date == today_str).order_by(ScheduledDose.scheduled_time.asc()).all()
    out = []
    for d in doses:
        sched = db.query(MedicationSchedule).filter(MedicationSchedule.id == d.schedule_id).first()
        out.append({
            "id": d.id,
            "schedule_id": d.schedule_id,
            "profile_id": d.profile_id,
            "time_slot": d.time_slot,
            "medicine_name": sched.medicine_name if sched else "Medicine",
            "strength": sched.strength if sched else "",
            "dosage_instruction": sched.dosage_instruction if sched else "",
            "frequency_code": sched.frequency_code if sched else "",
            "meal_relation": sched.meal_relation if sched else "after_food",
            "remaining_quantity": sched.remaining_quantity if sched else None,
            "scheduled_date": d.scheduled_date,
            "scheduled_time": d.scheduled_time,
            "status": d.status,
            "snoozed_until": d.snoozed_until.isoformat() if d.snoozed_until else None,
        })
    return out


@router.get("/reminders/smart-summary", tags=["Schedules & Reminders"])
def get_smart_reminders_summary(profile_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    assert_profile_access(db, user, profile_id)
    return compute_inventory_and_reminders(db, profile_id)


@router.post("/reminders/doses/{dose_id}/respond", tags=["Schedules & Reminders"])
def respond_to_dose(dose_id: str, req: DoseResponseRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    dose = db.query(ScheduledDose).filter(ScheduledDose.id == dose_id).first()
    if not dose:
        raise HTTPException(status_code=404, detail="Scheduled dose not found.")
    assert_profile_access(db, user, dose.profile_id)

    prev_status = dose.status
    rem_agent = ReminderAgent()
    if req.action == "skipped":
        dose.status = "Skipped"
        dose.snoozed_until = None
    else:
        transition = rem_agent.compute_dose_transition(req.action)
        dose.status = transition["status"]
        dose.snoozed_until = transition.get("snoozed_until")

    sched = db.query(MedicationSchedule).filter(MedicationSchedule.id == dose.schedule_id).first()
    # ONLY reduce remaining_quantity when explicitly confirmed as Taken (Confirmed) for the first time
    if sched and dose.status == "Confirmed" and prev_status != "Confirmed":
        if sched.remaining_quantity is not None and sched.remaining_quantity > 0:
            sched.remaining_quantity -= 1

    db.add(DoseConfirmation(dose_id=dose.id, action=req.action, confirmed_by_user_id=user.id, note=req.note))
    db.commit()

    if dose.status in ("Missed", "Skipped") and sched:
        dispatch_missed_dose_alert_if_consented(db, dose.profile_id, sched.medicine_name, dose.scheduled_time)

    log_audit_event(db, user.id, "DOSE_RESPONDED", "scheduled_dose", dose.id, {"status": dose.status})
    return {
        "id": dose.id,
        "status": dose.status,
        "remaining_quantity": sched.remaining_quantity if sched else None,
        "snoozed_until": dose.snoozed_until.isoformat() if dose.snoozed_until else None,
    }


@router.get("/memory/preferences", tags=["Memory & Settings"])
def get_preferences(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    prefs = get_or_create_preferences(db, user.id, user.preferred_language)
    return {
        "preferred_language": prefs.preferred_language,
        "speaking_speed": prefs.speaking_speed,
        "explanation_style": prefs.explanation_style,
        "elderly_simple_mode": prefs.elderly_simple_mode,
        "high_contrast_mode": prefs.high_contrast_mode,
        "large_text_mode": prefs.large_text_mode,
        "voice_responses_enabled": prefs.voice_responses_enabled,
        "memory_personalization_consent": prefs.memory_personalization_consent,
    }


@router.patch("/memory/preferences", tags=["Memory & Settings"])
def update_preferences(req: PreferencesUpdateRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    prefs = get_or_create_preferences(db, user.id, user.preferred_language)
    for field, val in req.model_dump(exclude_none=True).items():
        setattr(prefs, field, val)
    if req.preferred_language:
        user.preferred_language = req.preferred_language
    db.commit()
    db.refresh(prefs)
    return get_preferences(user, db)


@router.get("/memory/summaries", tags=["Memory & Settings"])
def list_memories(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.query(MemorySummary).filter(MemorySummary.user_id == user.id).order_by(MemorySummary.created_at.desc()).all()
    return [
        {"id": r.id, "category": r.category, "summary_text": r.summary_text, "is_user_approved": r.is_user_approved, "created_at": r.created_at.isoformat()}
        for r in rows
    ]


@router.patch("/memory/summaries/{memory_id}", tags=["Memory & Settings"])
def update_memory(memory_id: str, req: MemorySummaryUpdateRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    mem = db.query(MemorySummary).filter(MemorySummary.id == memory_id, MemorySummary.user_id == user.id).first()
    if not mem:
        raise HTTPException(status_code=404, detail="Memory entry not found.")
    mem.summary_text = req.summary_text
    mem.is_user_approved = req.is_user_approved
    db.commit()
    return {"id": mem.id, "summary_text": mem.summary_text, "is_user_approved": mem.is_user_approved}


@router.delete("/memory/summaries/{memory_id}", tags=["Memory & Settings"])
def delete_memory(memory_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    mem = db.query(MemorySummary).filter(MemorySummary.id == memory_id, MemorySummary.user_id == user.id).first()
    if not mem:
        raise HTTPException(status_code=404, detail="Memory entry not found.")
    db.delete(mem)
    db.commit()
    return {"status": "deleted", "id": memory_id}


@router.get("/notifications/", tags=["Notifications"])
def list_notifications(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.query(Notification).filter(Notification.user_id == user.id).order_by(Notification.created_at.desc()).limit(40).all()
    return [{"id": n.id, "category": n.category, "title": n.title, "message": n.message, "is_read": n.is_read, "created_at": n.created_at.isoformat()} for n in rows]


@router.patch("/notifications/{notif_id}/read", tags=["Notifications"])
def mark_notification_read(notif_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    n = db.query(Notification).filter(Notification.id == notif_id, Notification.user_id == user.id).first()
    if not n:
        raise HTTPException(status_code=404, detail="Notification not found.")
    n.is_read = True
    db.commit()
    return {"id": n.id, "is_read": True}
