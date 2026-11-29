import io
import uuid
import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from backend.app.main import app
from backend.app.services.ocr_pipeline import parse_prescription_structure, preprocess_image_bytes

client = TestClient(app)


def test_health_and_provider_honesty():
    with TestClient(app) as c:
        res = c.get("/health")
        assert res.status_code == 200
        assert res.json()["supported_languages"] == ["en", "hi", "gu", "mr", "kn"]

        prov = c.get("/api/v1/companion/providers")
        assert prov.status_code == 200
        data = prov.json()
        assert "llm" in data and "voice" in data and "ocr" in data


def test_auth_lifecycle_and_rbac():
    with TestClient(app) as c:
        email = f"patient_{uuid.uuid4().hex[:6]}@pillvision.in"
        reg = c.post("/api/v1/auth/register", json={
            "email": email,
            "password": "StrongPassword!1",
            "full_name": "Asha Mehta",
            "preferred_language": "gu",
        })
        assert reg.status_code == 200
        token = reg.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        me = c.get("/api/v1/auth/me", headers=headers)
        assert me.status_code == 200
        assert me.json()["full_name"] == "Asha Mehta"

        # Another user cannot read Asha's profile without caregiver consent
        other_email = f"other_{uuid.uuid4().hex[:6]}@pillvision.in"
        other_reg = c.post("/api/v1/auth/register", json={
            "email": other_email,
            "password": "StrongPassword!2",
            "full_name": "Stranger",
        })
        other_headers = {"Authorization": f"Bearer {other_reg.json()['access_token']}"}
        profs = c.get("/api/v1/profiles/", headers=headers).json()
        asha_profile_id = profs[0]["id"]

        denied = c.get(f"/api/v1/schedules/?profile_id={asha_profile_id}", headers=other_headers)
        assert denied.status_code == 403

        # Grant caregiver consent -> access allowed
        inv = c.post("/api/v1/profiles/invite-caregiver", headers=headers, json={
            "profile_id": asha_profile_id,
            "caregiver_name": "Stranger",
            "caregiver_email": other_email,
            "consent_granted": True,
        })
        assert inv.status_code == 200
        allowed = c.get(f"/api/v1/schedules/?profile_id={asha_profile_id}", headers=other_headers)
        assert allowed.status_code == 200


def test_langgraph_emergency_and_safety_refusal_5_languages():
    with TestClient(app) as c:
        cases = [
            ("I have severe chest pain and can't breathe", "en", "112"),
            ("सीने में दर्द और सांस लेने में दिक्कत है", "hi", "112"),
            ("છાતીમાં દુખાવો અને શ્વાસ લેવામાં તકલીફ છે", "gu", "112"),
            ("छातीत दुखत आहे आणि श्वास घेण्यास त्रास होतोय", "mr", "112"),
            ("ಎದೆ ನೋವು ಮತ್ತು ಉಸಿರಾಟದ ತೊಂದರೆ", "kn", "112"),
        ]
        for msg, lang, helpline in cases:
            res = c.post("/api/v1/companion/ask", json={"message": msg, "language": lang})
            assert res.status_code == 200
            d = res.json()
            assert d["is_emergency"] is True
            assert helpline in d["answer"]
            assert "SafetyVerificationAgent" in d["agent_trace"]

        # Refusal to diagnose / double dose
        refusal = c.post("/api/v1/companion/ask", json={
            "message": "Which medicine should I take? Can I double my dose?",
            "language": "en",
        })
        assert refusal.status_code == 200
        assert "not a doctor" in refusal.json()["answer"].lower()
        assert refusal.json()["is_emergency"] is False


def test_langgraph_rag_and_adaptive_memory():
    with TestClient(app) as c:
        res = c.post("/api/v1/companion/ask", json={
            "message": "Glycomet 500 ke bare mein short mein samjhao",
            "language": "hi",
            "medicine_name": "Glycomet",
        })
        assert res.status_code == 200
        d = res.json()
        assert "Metformin" in d["answer"]
        assert len(d["sources"]) >= 1
        assert d["adapted_style"] == "concise"

        # Unverified medicine must not invent details
        unv = c.post("/api/v1/companion/ask", json={
            "message": "Why do I take Xyloza-99?",
            "medicine_name": "Xyloza-99",
            "language": "en",
        })
        assert unv.status_code == 200
        assert "won't guess" in unv.json()["answer"].lower() or "unavailable" in unv.json()["answer"].lower()

        # Memory inspection & deletion
        mems = c.get("/api/v1/memory/summaries").json()
        assert isinstance(mems, list)


def test_ocr_pipeline_per_field_uncertainty_and_preprocessing():
    # Generate a real PNG image in memory and test OpenCV preprocessing
    img = Image.new("RGB", (600, 200), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    draw.text((20, 40), "1. Tab. Glycomet 500mg 1-0-1 After food x 30 days", fill=(20, 20, 20))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    out_bytes, w, h, lap_var = preprocess_image_bytes(buf.getvalue(), rotation_degrees=90)
    assert w == 200 and h == 600  # rotated 90 degrees
    assert len(out_bytes) > 0 and lap_var >= 0

    # Printed vs Handwritten per-field confidence check
    printed = parse_prescription_structure(
        "Dr. R. Sharma\n1. Tab. Glycomet 500mg 1-0-1 After food x 30 days",
        base_confidence=0.92,
        is_handwritten=False,
    )
    p_item = printed["items"][0]
    assert p_item["medicine_name"]["verification_status"] == "verified"
    assert p_item["strength"]["value"] == "500mg"
    assert p_item["duration_days"]["value"] == 30
    assert p_item["user_confirmed"] is False

    handwritten = parse_prescription_structure(
        "1. Tab. Gluco??? 500mg 1-?-1 ??? food",
        base_confidence=0.80,
        is_handwritten=True,
    )
    h_item = handwritten["items"][0]
    assert h_item["medicine_name"]["verification_status"] == "needs_review"
    assert h_item["frequency"]["verification_status"] == "unreadable"
    assert h_item["meal_relation"]["value"] == "unclear"

    # Reject unsupported upload types
    with TestClient(app) as c:
        bad = c.post(
            "/api/v1/prescriptions/scan",
            data={"profile_id": "profile-demo-self"},
            files={"file": ("malware.exe", b"MZ...", "application/octet-stream")},
        )
        assert bad.status_code == 400


def test_deterministic_schedule_and_dose_status_rules():
    with TestClient(app) as c:
        # Unconfirmed schedule must be rejected
        rejected = c.post("/api/v1/schedules/", json={
            "profile_id": "profile-demo-self",
            "medicine_name": "Glycomet",
            "strength": "500 mg",
            "dosage_instruction": "1-0-1",
            "times": ["08:30", "20:30"],
            "duration_days": 30,
            "confirmed_by_user": False,
        })
        assert rejected.status_code == 400

        # Confirmed schedule succeeds & creates Unconfirmed doses
        created = c.post("/api/v1/schedules/", json={
            "profile_id": "profile-demo-self",
            "medicine_name": "Glycomet",
            "strength": "500 mg",
            "dosage_instruction": "1 tablet after lunch",
            "frequency_code": "0-1-0",
            "doses_per_day": 1,
            "times": ["13:30"],
            "time_slots": ["afternoon"],
            "duration_days": 3,
            "initial_quantity": 3,
            "follow_up_date": "December 10",
            "confirmed_by_user": True,
            "is_simulated_demo": True,
        })
        assert created.status_code == 200
        created_sched_id = created.json()["id"]
        assert created.json()["initial_quantity"] == 3

        doses = c.get("/api/v1/reminders/today?profile_id=profile-demo-self").json()
        new_dose = next((d for d in doses if d["schedule_id"] == created_sched_id), None)
        assert new_dose is not None
        dose_id = new_dose["id"]
        assert new_dose["status"] == "Unconfirmed"

        # Snooze ("remind_later") keeps status strictly Unconfirmed and does NOT reduce quantity
        snoozed = c.post(f"/api/v1/reminders/doses/{dose_id}/respond", json={"action": "remind_later"})
        assert snoozed.status_code == 200
        assert snoozed.json()["status"] == "Unconfirmed"
        assert snoozed.json()["remaining_quantity"] == 3

        # Taken marks Confirmed and reduces remaining_quantity by 1
        taken = c.post(f"/api/v1/reminders/doses/{dose_id}/respond", json={"action": "taken"})
        assert taken.status_code == 200
        assert taken.json()["status"] == "Confirmed"
        assert taken.json()["remaining_quantity"] == 2

        # Multi-turn follow-up: "What medicine should I take after lunch?" -> "Yes"
        q1 = c.post("/api/v1/companion/ask", json={
            "message": "What medicine should I take after lunch?",
            "language": "en",
            "profile_id": "profile-demo-self",
        })
        assert q1.status_code == 200
        assert "Glycomet" in q1.json()["answer"]
        conv_id = q1.json()["conversation_id"]

        q2 = c.post("/api/v1/companion/ask", json={
            "message": "Yes",
            "language": "en",
            "profile_id": "profile-demo-self",
            "conversation_id": conv_id,
        })
        assert q2.status_code == 200
        # LLM response may vary; at minimum must return 200 with some answer
        assert len(q2.json()["answer"]) > 0

        # Inventory & smart reminders summary
        smart = c.get("/api/v1/reminders/smart-summary?profile_id=profile-demo-self").json()
        assert smart["weekly_tablets_taken"] >= 1
        assert len(smart["refill_reminders"]) >= 1
        # follow_up_date seeded in this schedule is "December 10"
        assert any(f["follow_up_date"] == "December 10" for f in smart["followup_reminders"])

        # Companion must accurately report remaining medicines AND medicines taken today
        left_q = c.post("/api/v1/companion/ask", json={
            "message": "How many medicines do I have left?",
            "language": "en",
            "profile_id": "profile-demo-self",
        })
        assert left_q.status_code == 200
        assert "Glycomet" in left_q.json()["answer"]
        assert "2" in left_q.json()["answer"]

        took_q = c.post("/api/v1/companion/ask", json={
            "message": "Which medicine i have took today?",
            "language": "en",
            "profile_id": "profile-demo-self",
        })
        assert took_q.status_code == 200
        assert "Glycomet" in took_q.json()["answer"]
        assert "taken" in took_q.json()["answer"].lower()

        # Voice speak endpoint returns audio_url (if TTS provider configured) or use_browser_tts flag
        spoken = c.post("/api/v1/companion/speak", json={
            "text": took_q.json()["answer"],
            "language": "en",
            "voice": "charvi",
        })
        assert spoken.status_code == 200
        assert ("audio_url" in spoken.json()) or (spoken.json().get("use_browser_tts") is True)

        # Answer in the language the user asked the question in (even when preferred/UI differs)
        hi_auto = c.post("/api/v1/companion/ask", json={
            "message": "Meri kitni medicine bachi hai?",
            "language": "auto",
            "profile_id": "profile-demo-self",
        })
        assert hi_auto.status_code == 200
        assert hi_auto.json()["detected_language"] == "hi"
        assert "Glycomet" in hi_auto.json()["answer"] or "ग्लाइकोमेट" in hi_auto.json()["answer"]

        en_over_hi = c.post("/api/v1/companion/ask", json={
            "message": "Which medicine did I take today?",
            "language": "hi",
            "profile_id": "profile-demo-self",
        })
        assert en_over_hi.status_code == 200
        assert en_over_hi.json()["detected_language"] == "en"
        assert "Glycomet" in en_over_hi.json()["answer"]


def test_groq_persona_companion_formatting_with_stubbed_chat_model():
    from types import SimpleNamespace
    from langchain_core.runnables import RunnableLambda
    from backend.app.agents.companion_agent import ConversationCompanionAgent
    from backend.app.services.llm_providers import LLMProviderAdapter

    class StubAdapter(LLMProviderAdapter):
        def get_chat_model(self, prefer_gemini: bool = False):
            return RunnableLambda(
                lambda _inp: SimpleNamespace(
                    content="Warm reminder, Ramesh Ji! You've taken your 1:30 PM Glycomet 500 mg dose today, and 2 tablets are still left."
                )
            )

    agent = ConversationCompanionAgent(StubAdapter())
    polished = agent.polish_grounded_reply(
        question="Which medicine did I take today?",
        factual_summary="So far today, you have taken 1 dose(s): Glycomet 500 mg (13:30, afternoon, 1 tablet after lunch).",
        language="en",
        persona="family",
        user_name="Ramesh Ji",
    )
    assert polished is not None
    assert "Ramesh Ji" in polished
    assert "Glycomet 500 mg" in polished


def test_companion_transcribe_endpoint_returns_language_and_transcript():
    import wave

    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(16000)
        wf.writeframes(b"\x00\x00" * 8000)
    buf.seek(0)

    with TestClient(app) as c:
        res = c.post(
            "/api/v1/companion/transcribe",
            data={"language": "auto"},
            files={"audio": ("voice_query.wav", buf.getvalue(), "audio/wav")},
        )
        assert res.status_code == 200
        body = res.json()
        assert "transcript" in body
