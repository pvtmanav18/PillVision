from typing import Any, Dict, List, Optional, TypedDict
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from backend.app.agents.companion_agent import ConversationCompanionAgent
from backend.app.agents.identification_agent import MedicineIdentificationAgent
from backend.app.agents.language_agent import LanguageAgent, SUPPORTED_10_LANGUAGES, translate_companion_text
from backend.app.agents.medical_knowledge_agent import MedicalKnowledgeAgent
from backend.app.agents.safety_agent import SafetyVerificationAgent
from backend.app.agents.supervisor_agent import SupervisorAgent
from backend.app.core.settings import get_settings
from backend.app.services.llm_providers import LLMProviderAdapter


class PillVisionGraphState(TypedDict):
    user_input: str
    preferred_language: str
    detected_language: str
    explanation_style: str
    companion_persona: str
    user_name: str
    medicine_id: Optional[str]
    medicine_name: Optional[str]
    pending_followup_intent: Optional[str]
    pending_medicine_name: Optional[str]
    pending_medicine_id: Optional[str]
    schedule_context: List[Dict[str, Any]]
    today_doses_context: List[Dict[str, Any]]
    inventory_context: Dict[str, Any]
    intent: str
    is_emergency: bool
    safety_blocked: bool
    requires_confirmation: bool
    confirmation_prompt: Optional[str]
    suggested_action: Optional[str]
    new_pending_followup: Optional[str]
    new_pending_med_name: Optional[str]
    new_pending_med_id: Optional[str]
    rag_result: Dict[str, Any]
    identification_result: Dict[str, Any]
    medicine_card: Optional[Dict[str, Any]]
    routine_preview: Optional[List[Dict[str, Any]]]
    answer: str
    concise_summary: str
    sources: List[str]
    agent_trace: List[str]


_language_agent = LanguageAgent()
_supervisor = SupervisorAgent()
_identification_agent = MedicineIdentificationAgent()
_medical_agent = MedicalKnowledgeAgent()
_safety_agent = SafetyVerificationAgent()


def _get_companion() -> ConversationCompanionAgent:
    s = get_settings()
    return ConversationCompanionAgent(
        LLMProviderAdapter(
            groq_key=s.GROQ_API_KEY,
            gemini_key=s.GEMINI_API_KEY,
            serpapi_key=s.SERPAPI_API_KEY,
        )
    )


def _is_affirmative(text: str) -> bool:
    low = text.lower().strip()
    return low in {"yes", "y", "yeah", "yep", "ok", "okay", "sure", "haan", "ha", "ji", "show me", "please", "હા", "हो", "ಹೌದು"}


def _to_english_for_routing(text: str, lang: str) -> str:
    """Translate non-English text (native or Romanized) to English for accurate intent routing across all 10 languages."""
    if not text or lang == "en" or lang not in SUPPORTED_10_LANGUAGES:
        return text
    try:
        from backend.app.agents.translation_agent import get_translation_agent

        res = get_translation_agent().translate_text(text, source_language=lang, target_language="en", num_beams=1)
        return (res.get("translated_text") or text).strip()
    except Exception:
        return text


DOSE_HISTORY_KEYWORDS = [
    "took today", "taken today", "i have took", "have i took", "have i taken", "did i take",
    "which medicine did i", "which medicine i", "which medicines did i", "what medicine did i take",
    "what did i take", "already took", "already taken", "pending today", "left to take",
    "yet to take", "still to take", "missed today", "missed dose", "skipped today",
    "have i missed", "did i miss", "aaj maine", "aaj kaunsi", "aaj konsi", "dawai li", "goli li",
    "લીધી", "घेतली", "खाल्ली", "ತೆಗೆದುಕೊಂಡ", "ली है", "लिया है", "ली थी",
]

ROUTINE_KEYWORDS = [
    "after lunch", "afternoon", "morning", "tonight", "night", "should i take now",
    "what should i take", "which medicine should i take", "my routine", "medicine routine",
    "my schedule", "today's schedule", "today schedule", "today's routine", "today routine",
    "daily routine", "whole pill", "half pill", "how much should i take",
    "kab leni", "subah", "raat", "dopahar", "sham",
    "કોઈ દવા", "સવારે", "રાત્રે", "सकाळी", "रात्री", "ಬೆಳಿಗ್ಗೆ", "ರಾತ್ರಿ",
]

INVENTORY_KEYWORDS = [
    "how many", "how much left", "left", "remaining", "stock", "completed", "finish",
    "buy again", "refill", "taken this week", "tablets left", "pills left", "medicines left",
    "course", "kitni bachi", "kitna bacha", "kitne din", "baki hai", "bachi hai", "ketli baki",
]


def language_detection_node(state: PillVisionGraphState) -> Dict[str, Any]:
    lang = _language_agent.detect_language(state["user_input"], state["preferred_language"])
    trace = list(state.get("agent_trace", [])) + ["LanguageAgent"]
    return {"detected_language": lang, "agent_trace": trace}


def supervisor_node(state: PillVisionGraphState) -> Dict[str, Any]:
    lang = state["detected_language"]
    text = state["user_input"]
    low = text.lower()
    pre = _safety_agent.pre_check(text, lang)
    trace = list(state.get("agent_trace", [])) + ["SupervisorAgent"]

    if pre["blocked"]:
        return {
            "intent": "safety_escalation" if pre["is_emergency"] else "safety_refusal",
            "is_emergency": pre["is_emergency"],
            "safety_blocked": True,
            "answer": pre["override_message"],
            "concise_summary": pre["override_message"][:200],
            "sources": ["PillVision Clinical Safety Guardrails"],
            "agent_trace": trace + ["SafetyVerificationAgent"],
        }

    # Resolve pending conversational follow-up ("Yes" after "Would you like me to show you which one?")
    if state.get("pending_followup_intent") == "show_scheduled_medicine" and _is_affirmative(text):
        return {
            "intent": "medicine_question",
            "medicine_name": state.get("pending_medicine_name"),
            "medicine_id": state.get("pending_medicine_id"),
            "is_emergency": False,
            "safety_blocked": False,
            "agent_trace": trace,
        }

    # Check original text AND English-routed form for non-English (native or Romanized) questions
    route_low = low
    if not any(k in low for k in DOSE_HISTORY_KEYWORDS + ROUTINE_KEYWORDS + INVENTORY_KEYWORDS) and lang != "en":
        route_low = f"{low} {_to_english_for_routing(text, lang).lower()}"

    if any(k in route_low for k in DOSE_HISTORY_KEYWORDS):
        return {
            "intent": "dose_history_query",
            "is_emergency": False,
            "safety_blocked": False,
            "agent_trace": trace,
        }

    if any(k in route_low for k in INVENTORY_KEYWORDS):
        return {
            "intent": "inventory_query",
            "is_emergency": False,
            "safety_blocked": False,
            "agent_trace": trace,
        }

    if any(k in route_low for k in ROUTINE_KEYWORDS):
        return {
            "intent": "routine_query",
            "is_emergency": False,
            "safety_blocked": False,
            "agent_trace": trace,
        }

    if _is_casual_greeting_or_thanks(text):
        return {
            "intent": "routine_query",
            "is_emergency": False,
            "safety_blocked": False,
            "agent_trace": trace,
        }

    intent = _supervisor.classify_intent(text)
    if intent == "schedule_management" and ("what" in route_low or "show" in route_low or "my " in route_low):
        intent = "routine_query"
    return {
        "intent": intent,
        "is_emergency": False,
        "safety_blocked": False,
        "agent_trace": trace,
    }


def route_after_supervisor(state: PillVisionGraphState) -> str:
    if state.get("safety_blocked"):
        return "end_blocked"
    intent = state.get("intent", "medicine_question")
    if intent in ("routine_query", "dose_history_query"):
        return "routine_query_node"
    if intent == "inventory_query":
        return "inventory_query_node"
    if intent in ("prescription_scan", "schedule_management", "reminder_response"):
        return "workflow_redirect"
    return "identify_and_rag"


def _localize(en_msg: str, lang: str) -> str:
    if lang == "en":
        return en_msg
    return translate_companion_text(en_msg, lang)


def _localize_or_groq(en_msg: str, state: PillVisionGraphState) -> str:
    lang = state["detected_language"]
    polished = _get_companion().polish_grounded_reply(
        question=state["user_input"],
        factual_summary=en_msg,
        language=lang,
        persona=state.get("companion_persona", "family"),
        user_name=state.get("user_name", "friend"),
        explanation_style=state.get("explanation_style", "concise"),
    )
    if polished:
        return polished
    return _localize(en_msg, lang)


def _format_user_context(state: PillVisionGraphState) -> str:
    schedules = state.get("schedule_context", [])
    today_doses = state.get("today_doses_context", [])
    inv_items = state.get("inventory_context", {}).get("inventory", [])
    lines: List[str] = []
    if schedules:
        lines.append(
            "Schedules: "
            + "; ".join(f"{s['medicine_name']} {s.get('strength', '')} ({s['dosage_instruction']})" for s in schedules[:8])
        )
    if today_doses:
        lines.append(
            "Today's doses: "
            + "; ".join(
                f"{d['medicine_name']} at {d.get('scheduled_time', '')}: {d.get('status', '')}"
                for d in today_doses[:10]
            )
        )
    if inv_items:
        lines.append(
            "Stock: "
            + "; ".join(
                f"{it['medicine_name']}: {it['estimated_remaining_quantity']} {it.get('unit', 'units')} left"
                for it in inv_items[:8]
            )
        )
    return "\n".join(lines)


def _is_casual_greeting_or_thanks(text: str) -> bool:
    cleaned = text.lower().strip(" ?!.,")
    casual = {
        "hi", "hello", "hey", "namaste", "namaskar", "good morning", "good afternoon",
        "good evening", "how are you", "thank you", "thanks", "shukriya", "dhanyavad",
        "kaise ho", "kasa ahes", "kem cho",
    }
    return cleaned in casual


def _plural(count: int, singular: str, plural: Optional[str] = None) -> str:
    return singular if count == 1 else (plural or f"{singular}s")


def _format_time_12h(hhmm: str) -> str:
    t = (hhmm or "").strip()
    if ":" not in t:
        return t
    try:
        hh_s, mm_s = t.split(":", 1)
        hh = int(hh_s)
        mm = int(mm_s[:2])
        suffix = "AM" if hh < 12 else "PM"
        hr12 = hh % 12 or 12
        return f"{hr12}:{mm:02d} {suffix}"
    except Exception:
        return t


def _format_unit_singular_or_plural(count: int, unit: str) -> str:
    singular_map = {
        "tablets": "tablet",
        "capsules": "capsule",
        "bottles": "bottle",
        "units": "unit",
    }
    if count == 1:
        return singular_map.get(unit, unit.rstrip("s"))
    return unit


def _format_dose_entry(d: Dict[str, Any]) -> str:
    strength = f" {d['strength']}" if d.get("strength") else ""
    tm = _format_time_12h(d.get("scheduled_time") or "")
    slot = d.get("time_slot") or ""
    instr = d.get("dosage_instruction") or ""
    details: List[str] = []
    if instr:
        details.append(instr)
    if tm:
        details.append(f"at {tm}")
    if slot and slot.lower() not in instr.lower():
        details.append(f"in the {slot}")
    detail_str = f", {' '.join(details)}" if details else ""
    return f"{d['medicine_name']}{strength}{detail_str}"


def routine_query_node(state: PillVisionGraphState) -> Dict[str, Any]:
    trace = list(state.get("agent_trace", [])) + ["RoutineLookup"]
    low = state["user_input"].lower()
    lang = state["detected_language"]
    intent = state.get("intent", "routine_query")
    schedules = state.get("schedule_context", [])
    today_doses = state.get("today_doses_context", [])

    if lang != "en":
        low = f"{low} {_to_english_for_routing(state['user_input'], lang).lower()}"

    if _is_casual_greeting_or_thanks(state["user_input"]):
        taken_n = sum(1 for d in today_doses if d.get("status") == "Confirmed")
        pend_n = sum(1 for d in today_doses if d.get("status") == "Unconfirmed")
        en_hello = (
            f"Hello {state.get('user_name', 'friend')}! I'm doing well and right here to help you. "
            f"Today you have taken {taken_n} {_plural(taken_n, 'dose')} and have {pend_n} {_plural(pend_n, 'dose')} pending. "
            f"Feel free to ask me anything about your medicines, daily schedule, or remaining stock."
        )
        msg = _localize_or_groq(en_hello, state)
        return {"answer": msg, "concise_summary": msg[:260], "sources": ["PillVision Companion"], "agent_trace": trace}

    if not schedules and not today_doses:
        en_empty = "You do not have a confirmed medicine routine saved yet. Tap the Camera button to show me your prescription, and I can help organize it."
        msg = _localize_or_groq(en_empty, state)
        return {"answer": msg, "concise_summary": msg, "sources": [], "suggested_action": "open_scanner", "agent_trace": trace}

    # Detailed Today's Dose Status ("Which medicine did I take today?" / "What is pending today?")
    if intent == "dose_history_query" or any(w in low for w in ["took today", "taken today", "did i take", "have i taken", "pending", "missed", "skipped", "aaj"]):
        dedup_doses: List[Dict[str, Any]] = []
        seen_dose_keys = set()
        for d in today_doses:
            k = (
                (d.get("medicine_name") or "").lower(),
                (d.get("strength") or "").lower(),
                d.get("scheduled_time") or "",
                d.get("status") or "",
            )
            if k not in seen_dose_keys:
                seen_dose_keys.add(k)
                dedup_doses.append(d)

        taken = [d for d in dedup_doses if d.get("status") == "Confirmed"]
        pending = [d for d in dedup_doses if d.get("status") == "Unconfirmed"]
        skipped = [d for d in dedup_doses if d.get("status") == "Skipped"]
        missed = [d for d in dedup_doses if d.get("status") == "Missed"]

        if any(w in low for w in ["skip", "skipped"]):
            if skipped:
                en_msg = f"Today you skipped {len(skipped)} {_plural(len(skipped), 'dose')}: {', '.join(_format_dose_entry(d) for d in skipped)}."
            else:
                en_msg = "You have not skipped any doses today."
        elif any(w in low for w in ["miss", "missed"]):
            if missed:
                en_msg = f"You have {len(missed)} missed {_plural(len(missed), 'dose')} today: {', '.join(_format_dose_entry(d) for d in missed)}."
            else:
                en_msg = "Great news, you have no missed doses recorded today."
        elif any(w in low for w in ["pending", "left to take", "yet to take", "still to take"]):
            if pending:
                en_msg = f"You still have {len(pending)} {_plural(len(pending), 'dose')} scheduled later today: {', '.join(_format_dose_entry(d) for d in pending)}."
            elif dedup_doses:
                en_msg = f"You have finished all {len(dedup_doses)} scheduled {_plural(len(dedup_doses), 'dose')} for today, with {len(taken)} marked taken."
            else:
                en_msg = f"Your active routine includes {', '.join(s['medicine_name'] for s in schedules)}, with no pending doses queued right now."
        else:
            # Default: "Which medicine have I taken today?"
            parts: List[str] = []
            if taken:
                parts.append(
                    f"You have already taken {len(taken)} {_plural(len(taken), 'dose')} today: {', '.join(_format_dose_entry(d) for d in taken)}."
                )
            else:
                parts.append("You have not marked any medicine as taken yet today.")
            if pending:
                parts.append(
                    f"You still have {len(pending)} {_plural(len(pending), 'dose')} coming up today: {', '.join(_format_dose_entry(d) for d in pending)}."
                )
            elif taken:
                parts.append("All of your scheduled doses for today are complete.")
            if skipped:
                parts.append(f"You skipped {len(skipped)} {_plural(len(skipped), 'dose')} today: {', '.join(d['medicine_name'] for d in skipped)}.")
            if missed:
                parts.append(f"You have {len(missed)} missed {_plural(len(missed), 'dose')} today: {', '.join(d['medicine_name'] for d in missed)}.")
            if not dedup_doses and schedules:
                parts.append(
                    f"Your active routine has {len(schedules)} {_plural(len(schedules), 'medicine')}: "
                    + ", ".join(f"{s['medicine_name']}, {s['dosage_instruction']}" for s in schedules)
                    + "."
                )
            en_msg = " ".join(parts)

        msg = _localize_or_groq(en_msg, state)
        first_ref = (taken or pending or schedules)[0]
        return {
            "answer": msg,
            "concise_summary": msg[:260],
            "sources": ["Today's Scheduled Doses"],
            "routine_preview": today_doses or schedules,
            "new_pending_followup": "show_scheduled_medicine",
            "new_pending_med_name": first_ref.get("medicine_name"),
            "new_pending_med_id": first_ref.get("medicine_id"),
            "agent_trace": trace,
        }

    slot_filter = None
    slot_label = "today"
    if any(w in low for w in ["lunch", "afternoon", "dopahar"]):
        slot_filter = "afternoon"
        slot_label = "after lunch"
    elif any(w in low for w in ["night", "tonight", "dinner", "raat", "bedtime"]):
        slot_filter = "night"
        slot_label = "tonight"
    elif any(w in low for w in ["morning", "breakfast", "subah"]):
        slot_filter = "morning"
        slot_label = "in the morning"
    elif any(w in low for w in ["evening", "sham"]):
        slot_filter = "evening"
        slot_label = "in the evening"

    matched = []
    for s in schedules:
        slots = [sl.lower() for sl in s.get("time_slots", [])]
        if not slot_filter or slot_filter in slots:
            matched.append(s)

    if not matched:
        en_msg = f"According to your confirmed medicine schedule, you have no medicines scheduled {slot_label}."
        msg = _localize_or_groq(en_msg, state)
        return {"answer": msg, "concise_summary": msg, "sources": ["Confirmed Medication Schedule"], "agent_trace": trace}

    unique_keys = []
    deduped: list[dict] = []
    for item in matched:
        key = (item.get("medicine_name", "").lower(), item.get("dosage_instruction", "").lower())
        if key not in unique_keys:
            unique_keys.append(key)
            deduped.append(item)

    first_med = deduped[0]
    if len(deduped) == 1 and slot_filter:
        strength_str = f" {first_med['strength']}" if first_med.get("strength") else ""
        en_msg = (
            f"On your confirmed medicine schedule {slot_label}, you have one medicine: "
            f"{first_med['medicine_name']}{strength_str}, {first_med['dosage_instruction']}. "
            f"Would you like me to explain what this medicine is for?"
        )
    else:
        status_by_sched: Dict[str, List[str]] = {}
        for d in today_doses:
            if not slot_filter or (d.get("time_slot") or "").lower() == slot_filter:
                lbl = "already taken" if d.get("status") == "Confirmed" else ("still pending" if d.get("status") == "Unconfirmed" else d.get("status", "").lower())
                tm_lbl = _format_time_12h(d.get("scheduled_time", ""))
                status_by_sched.setdefault(d["schedule_id"], []).append(f"at {tm_lbl} {lbl}".strip() if tm_lbl else lbl)
        formatted_items = []
        for m in deduped:
            st_notes = status_by_sched.get(m.get("id", ""))
            suffix = f", {', '.join(st_notes)}" if st_notes else ""
            formatted_items.append(f"{m['medicine_name']}, {m['dosage_instruction']}{suffix}")
        names = ", and ".join(formatted_items) if len(formatted_items) == 2 else ", ".join(formatted_items)
        en_msg = (
            f"On your confirmed medicine schedule {slot_label}, you have {len(deduped)} {_plural(len(deduped), 'medicine')}: {names}. "
            f"Would you like me to explain what {first_med['medicine_name']} is for?"
        )

    msg = _localize_or_groq(en_msg, state)
    return {
        "answer": msg,
        "concise_summary": msg[:260],
        "sources": ["Confirmed Medication Schedule"],
        "routine_preview": deduped,
        "new_pending_followup": "show_scheduled_medicine",
        "new_pending_med_name": first_med["medicine_name"],
        "new_pending_med_id": first_med.get("medicine_id"),
        "agent_trace": trace,
    }


def inventory_query_node(state: PillVisionGraphState) -> Dict[str, Any]:
    trace = list(state.get("agent_trace", [])) + ["InventoryTracker"]
    low = state["user_input"].lower()
    lang = state["detected_language"]
    inv_ctx = state.get("inventory_context", {})
    items = inv_ctx.get("inventory", [])
    weekly_taken = inv_ctx.get("weekly_tablets_taken", 0)
    today_doses = state.get("today_doses_context", [])
    taken_today = sum(1 for d in today_doses if d.get("status") == "Confirmed")

    if lang != "en":
        low = f"{low} {_to_english_for_routing(state['user_input'], lang).lower()}"

    if "this week" in low or "how many tablets have i taken" in low:
        en_msg = (
            f"From your confirmed dose history, you have taken {weekly_taken} scheduled {_plural(weekly_taken, 'dose')} "
            f"over the past 7 days, including {taken_today} {_plural(taken_today, 'dose')} today."
        )
        msg = _localize_or_groq(en_msg, state)
        return {"answer": msg, "concise_summary": msg, "sources": ["Confirmed Dose History"], "agent_trace": trace}

    if not items:
        en_empty = "You do not have any confirmed medicine routines with tracked quantities yet. Show me a prescription to get started."
        msg = _localize_or_groq(en_empty, state)
        return {"answer": msg, "concise_summary": msg, "sources": [], "agent_trace": trace}

    # Deduplicate identical active schedule entries so answers stay crisp and fast to translate/speak
    dedup_items: List[Dict[str, Any]] = []
    seen_inv = set()
    for it in items:
        inv_key = (
            it["medicine_name"].lower(),
            (it.get("strength") or "").lower(),
            (it.get("dosage_instruction") or "").lower(),
        )
        if inv_key not in seen_inv:
            seen_inv.add(inv_key)
            dedup_items.append(it)

    # Check if user asked about one specific medicine in their inventory
    focused = [it for it in dedup_items if it["medicine_name"].lower() in low]
    target_items = focused if focused else dedup_items

    if any(w in low for w in ["buy again", "refill", "low"]):
        low_items = [it for it in target_items if it["estimated_days_remaining"] <= 3]
        if not low_items:
            en_msg = "All of your confirmed medicines still have more than 3 days of supply remaining."
        else:
            desc = ", ".join(
                f"{it['medicine_name']} with about {it['estimated_remaining_quantity']} "
                f"{_format_unit_singular_or_plural(it['estimated_remaining_quantity'], it.get('unit', 'units'))} "
                f"and {it['estimated_days_remaining']} {_plural(it['estimated_days_remaining'], 'day')} left"
                for it in low_items
            )
            en_msg = f"Supply check: You may need a refill soon for {desc}."
        msg = _localize_or_groq(en_msg, state)
        return {"answer": msg, "concise_summary": msg[:260], "sources": ["Estimated Inventory Tracking"], "agent_trace": trace}

    if any(w in low for w in ["completed", "finish", "course"]):
        lines = []
        for it in target_items:
            if it["is_completed"]:
                lines.append(f"{it['medicine_name']} is completed")
            else:
                lines.append(
                    f"{it['medicine_name']} is expected to finish on {it['expected_completion_date']} with about "
                    f"{it['estimated_days_remaining']} {_plural(it['estimated_days_remaining'], 'day')} left"
                )
        en_msg = "Here is your course status: " + ", and ".join(lines) + ". Always follow your doctor's guidance before stopping or refilling."
        msg = _localize_or_groq(en_msg, state)
        return {"answer": msg, "concise_summary": msg[:260], "sources": ["Confirmed Schedule Duration"], "agent_trace": trace}

    lines = []
    for it in target_items:
        strength = f" {it['strength']}" if it.get("strength") else ""
        rem_q = it["estimated_remaining_quantity"]
        days_rem = it["estimated_days_remaining"]
        taken_q = it["confirmed_doses_taken"]
        unit_word = _format_unit_singular_or_plural(rem_q, it.get("unit", "units"))
        lines.append(
            f"{it['medicine_name']}{strength} has {rem_q} {unit_word} left out of {it['initial_quantity']}, "
            f"which should last about {days_rem} {_plural(days_rem, 'day')}, and you have taken {taken_q} {_plural(taken_q, 'dose')}"
        )
    en_msg = f"You currently have {len(target_items)} tracked {_plural(len(target_items), 'medicine')}: " + "; ".join(lines) + "."
    msg = _localize_or_groq(en_msg, state)
    return {"answer": msg, "concise_summary": msg[:260], "sources": ["Estimated Inventory Tracking"], "agent_trace": trace}


def identify_and_rag_node(state: PillVisionGraphState) -> Dict[str, Any]:
    trace = list(state.get("agent_trace", []))
    lang = state["detected_language"]

    med_id = state.get("medicine_id")
    med_name = state.get("medicine_name")
    ident_res: Dict[str, Any] = {"identified": bool(med_id), "requires_confirmation": False, "candidates": []}

    if not med_id:
        ident_res = _identification_agent.identify(med_name or state["user_input"])
        trace.append("MedicineIdentificationAgent")
        if ident_res["candidates"] and ident_res["identified"]:
            med_id = ident_res["candidates"][0]["id"]
            med_name = ident_res["candidates"][0]["brand_name"]

    rag_res = _medical_agent.retrieve(
        query=state["user_input"],
        medicine_id=med_id,
        medicine_name=med_name,
        language=lang,
    )
    trace.append("MedicalKnowledgeAgent")

    med_card = None
    if rag_res.get("found") and rag_res.get("medicine"):
        m = rag_res["medicine"]
        med_card = {
            "id": m["id"],
            "brand_name": m["brand_name"],
            "generic_name": m["generic_name"],
            "strength": m["strength"],
            "dosage_form": m["dosage_form"],
            "common_uses": m["common_uses"].get(lang, m["common_uses"]["en"]),
            "precautions": m["precautions"].get(lang, m["precautions"]["en"]),
            "source": rag_res["sources"][0] if rag_res.get("sources") else "",
        }

    return {
        "identification_result": ident_res,
        "rag_result": rag_res,
        "medicine_card": med_card,
        "requires_confirmation": False,
        "confirmation_prompt": None,
        "agent_trace": trace,
    }


def safety_and_companion_node(state: PillVisionGraphState) -> Dict[str, Any]:
    trace = list(state.get("agent_trace", []))
    lang = state["detected_language"]
    rag_res = state.get("rag_result", {"found": False, "sources": []})

    companion = _get_companion()
    composed = companion.compose_response(
        question=state["user_input"],
        language=lang,
        rag_result=rag_res,
        explanation_style=state.get("explanation_style", "concise"),
        persona=state.get("companion_persona", "family"),
        user_name=state.get("user_name", "friend"),
        user_context=_format_user_context(state),
    )
    trace.append("ConversationCompanionAgent")

    verified = _safety_agent.verify_output(
        draft_answer=composed["answer"],
        rag_found=bool(rag_res.get("found")),
        sources=rag_res.get("sources", []),
        language=lang,
    )
    trace.append("SafetyVerificationAgent")

    return {
        "answer": verified["final_answer"],
        "concise_summary": composed["concise_summary"],
        "sources": rag_res.get("sources", []),
        "agent_trace": trace,
    }


def workflow_redirect_node(state: PillVisionGraphState) -> Dict[str, Any]:
    intent = state.get("intent")
    lang = state["detected_language"]
    trace = list(state.get("agent_trace", [])) + ["WorkflowRouter"]
    msgs = {
        "prescription_scan": "Please tap the Camera button ('Show AI') so I can examine your prescription or medicine package.",
        "schedule_management": "Let's review your confirmed medicines in your daily routine.",
        "reminder_response": "You can mark your dose as Taken, Skipped, or Remind later right on your home screen.",
    }
    en_text = msgs.get(intent, msgs["prescription_scan"])
    text = _localize_or_groq(en_text, state)
    action = "open_scanner" if intent == "prescription_scan" else ("open_routine" if intent == "schedule_management" else None)
    return {
        "answer": text,
        "concise_summary": text,
        "sources": [],
        "suggested_action": action,
        "agent_trace": trace,
    }


def build_pillvision_graph():
    builder = StateGraph(PillVisionGraphState)
    builder.add_node("language_node", language_detection_node)
    builder.add_node("supervisor_node", supervisor_node)
    builder.add_node("routine_query_node", routine_query_node)
    builder.add_node("inventory_query_node", inventory_query_node)
    builder.add_node("identify_and_rag", identify_and_rag_node)
    builder.add_node("safety_and_companion", safety_and_companion_node)
    builder.add_node("workflow_redirect", workflow_redirect_node)

    builder.add_edge(START, "language_node")
    builder.add_edge("language_node", "supervisor_node")
    builder.add_conditional_edges(
        "supervisor_node",
        route_after_supervisor,
        {
            "end_blocked": END,
            "routine_query_node": "routine_query_node",
            "inventory_query_node": "inventory_query_node",
            "workflow_redirect": "workflow_redirect",
            "identify_and_rag": "identify_and_rag",
        },
    )
    builder.add_edge("routine_query_node", END)
    builder.add_edge("inventory_query_node", END)
    builder.add_edge("identify_and_rag", "safety_and_companion")
    builder.add_edge("safety_and_companion", END)
    builder.add_edge("workflow_redirect", END)

    return builder.compile(checkpointer=MemorySaver())


pillvision_graph = build_pillvision_graph()
