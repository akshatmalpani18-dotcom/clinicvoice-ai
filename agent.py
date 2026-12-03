import json
import os
import re
import urllib.request
from db import get_clinic_config, get_available_slots, create_appointment, save_call_log

SESSIONS = {}

SERVICE_KEYWORDS = {
    "implant": "dental implant",
    "implants": "dental implant",
    "root canal": "root canal",
    "toothache": "emergency",
    "pain": "emergency",
    "broken": "emergency",
    "emergency": "emergency",
    "whiten": "teeth whitening",
    "whitening": "teeth whitening",
    "clean": "dental cleaning",
    "cleaning": "dental cleaning",
    "checkup": "dental cleaning",
    "check-up": "dental cleaning",
    "invisalign": "invisalign",
    "braces": "invisalign",
    "aligner": "invisalign",
    "veneer": "teeth whitening",
}


def get_or_create_session(session_id, caller_phone="+1 (512) 555-0142"):
    if session_id not in SESSIONS:
        clinic = get_clinic_config()
        greeting = (
            f"Thank you for calling {clinic['name']}! "
            f"I'm {clinic['receptionist_name']}, your 24/7 AI dental receptionist. "
            "How can I help you today—would you like to book an appointment or ask about our services?"
        )
        SESSIONS[session_id] = {
            "session_id": session_id,
            "caller_phone": caller_phone,
            "service_key": None,
            "slot": None,
            "patient_name": None,
            "patient_phone": None,
            "booked": False,
            "appointment_id": None,
            "transcript": [{"role": "assistant", "text": greeting}],
        }
        save_call_log(
            session_id,
            caller_phone,
            "in_progress",
            f"Call answered by {clinic['receptionist_name']} (AI Receptionist)",
            json.dumps(SESSIONS[session_id]["transcript"]),
        )
    return SESSIONS[session_id]


def _extract_phone(text):
    digits = re.sub(r"\D", "", text)
    if len(digits) >= 10:
        d = digits[-10:]
        return f"+1 ({d[:3]}) {d[3:6]}-{d[6:]}"
    return None


def _extract_name(text):
    patterns = [
        r"(?:my name is|i am|i'm|this is|call me|name[' ]s)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)",
        r"(?:my name is|i am|i'm|this is|call me|name[' ]s)\s+([a-z]+(?:\s+[a-z]+)?)",
    ]
    for pat in patterns:
        m = re.search(pat, text, re.IGNORECASE)
        if m:
            candidate = m.group(1).strip()
            stop = {"looking", "calling", "trying", "having", "interested", "booking", "here"}
            if candidate.lower().split()[0] not in stop:
                return " ".join(w.capitalize() for w in candidate.split())
    return None


def _match_slot(text, available):
    lower = text.lower()
    # Normalize common speech-to-text patterns like "130" -> "1:30", "930" -> "9:30", "430" -> "4:30"
    normalized = re.sub(r"\b(1|2|3|4|5|6|7|8|9|10|11|12)(30|00)\b", r"\1:\2", lower)

    for slot in available:
        s_low = slot.lower()
        time_part = s_low.split()[-2]  # e.g., 10:00, 1:30, 4:00
        hour_part = time_part.split(":")[0]
        if s_low in normalized:
            return slot
        if time_part in normalized:
            if ("day after" in normalized and "day after" in s_low) or ("day after" not in normalized):
                return slot
        if ("tomorrow" in normalized and "tomorrow" in s_low) or ("day after" in normalized and "day after" in s_low):
            if f"{hour_part} " in normalized or f"{hour_part}pm" in normalized or f"{hour_part}am" in normalized or normalized.endswith(f" {hour_part}"):
                return slot

    if any(w in normalized for w in ["first", "earliest", "soonest"]):
        return available[0] if available else None
    if "morning" in normalized:
        for slot in available:
            if "AM" in slot:
                return slot
    if "afternoon" in normalized or "evening" in normalized:
        for slot in available:
            if "PM" in slot:
                return slot
    return None


def _optional_gemini_reply(clinic, session, user_text, available_slots):
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None
    try:
        system_prompt = (
            f"You are {clinic['receptionist_name']}, a warm, concise 24/7 AI voice receptionist for {clinic['name']} in {clinic['location']}. "
            f"Clinic hours: {clinic['hours']}. Accepted insurance: {clinic['insurance']}. "
            f"Available slots right now: {', '.join(available_slots)}. "
            "Keep replies under 2 short spoken sentences. Collect treatment type, preferred slot, patient name, and phone number to confirm booking."
        )
        history = "\n".join(f"{m['role']}: {m['text']}" for m in session["transcript"][-6:])
        payload = json.dumps({
            "contents": [{"parts": [{"text": f"{system_prompt}\n\nConversation:\n{history}\nuser: {user_text}\nassistant:"}]}]
        }).encode("utf-8")
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={api_key}"
        req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data["candidates"][0]["content"]["parts"][0]["text"].strip()
    except Exception:
        return None


def handle_patient_message(session_id, user_text, caller_phone="+1 (512) 555-0142"):
    clinic = get_clinic_config()
    session = get_or_create_session(session_id, caller_phone)
    user_text = (user_text or "").strip()
    if not user_text:
        return {"reply": "Sorry, I didn't catch that. How can I help you today?", "session": session}

    session["transcript"].append({"role": "user", "text": user_text})
    lower = user_text.lower()
    available = get_available_slots()

    # 1. Extract structured fields from patient speech
    if not session["service_key"]:
        for kw, svc_key in SERVICE_KEYWORDS.items():
            if kw in lower:
                session["service_key"] = svc_key
                break

    if not session["slot"] and available:
        matched = _match_slot(user_text, available)
        if matched:
            session["slot"] = matched

    extracted_phone = _extract_phone(user_text)
    if extracted_phone:
        session["patient_phone"] = extracted_phone

    if not session["patient_name"]:
        extracted_name = _extract_name(user_text)
        if extracted_name:
            session["patient_name"] = extracted_name
        elif session["service_key"] and session["slot"] and len(user_text.split()) <= 3 and not extracted_phone:
            cleaned = re.sub(r"[^a-zA-Z\s]", "", user_text).strip()
            if cleaned and cleaned.lower() not in {"yes", "yeah", "sure", "ok", "okay", "no", "thanks", "thank you"}:
                session["patient_name"] = " ".join(w.capitalize() for w in cleaned.split())

    # 2. Check FAQs
    faq_prefix = ""
    if "insurance" in lower or "bupa" in lower or "delta" in lower or "finance" in lower:
        faq_prefix = f"Yes, we accept {clinic['insurance']}. "
    elif any(w in lower for w in ["hour", "open", "timing", "location", "where", "address"]):
        faq_prefix = f"We're located at {clinic['location']} and open {clinic['hours']}. "
    elif any(w in lower for w in ["price", "cost", "much", "fee"]):
        if session["service_key"]:
            svc = clinic["services"][session["service_key"]]
            faq_prefix = f"Our {svc['label']} starts around {svc['price']}, and we also offer insurance billing and payment plans. "
        else:
            sym = clinic["currency"]
            faq_prefix = f"Cleanings start at {sym}150, whitening is {sym}399, and consultations for implants or Invisalign include a full scan. "

    # 3. Book automatically as soon as service + slot + name are collected
    reply = None
    if not session["booked"] and session["service_key"] and session["slot"] and session["patient_name"]:
        phone = session["patient_phone"] or session["caller_phone"]
        svc = clinic["services"][session["service_key"]]
        appt_id = create_appointment(
            patient_name=session["patient_name"],
            patient_phone=phone,
            service_label=svc["label"],
            est_value=svc["value"],
            slot=session["slot"],
            notes=f"Booked automatically by {clinic['receptionist_name']} 24/7 AI Voice Agent",
        )
        session["booked"] = True
        session["appointment_id"] = appt_id
        reply = (
            f"You're all confirmed, {session['patient_name']}! "
            f"I've booked your {svc['label']} for {session['slot']} at {clinic['name']}. "
            f"I just sent an instant SMS confirmation to {phone} and scheduled a 24-hour reminder so you don't miss it. Anything else I can help with?"
        )
        outcome = "booked"
        summary = f"Booked {svc['label']} ({svc['price']}) for {session['patient_name']} — {session['slot']}"
    elif session["booked"]:
        if any(w in lower for w in ["bye", "thanks", "thank", "no", "that's all", "nothing"]):
            reply = f"You're very welcome, {session['patient_name']}! We look forward to seeing you on {session['slot']}. Have a great day!"
        else:
            reply = _optional_gemini_reply(clinic, session, user_text, available) or (
                f"{faq_prefix}Your {clinic['services'][session['service_key']]['label']} is all set for {session['slot']}. "
                "Let me know if you need directions or anything else!"
            )
        outcome = "booked"
        svc = clinic["services"][session["service_key"]]
        summary = f"Booked {svc['label']} ({svc['price']}) for {session['patient_name']} — {session['slot']}"
    else:
        gemini_resp = _optional_gemini_reply(clinic, session, user_text, available)
        if gemini_resp:
            reply = gemini_resp
        elif not session["service_key"]:
            slot_note = f"I've noted {session['slot']} as your preferred time! " if session["slot"] else ""
            reply = (
                f"{faq_prefix}{slot_note}I'd be happy to get you scheduled! "
                "What treatment are you looking for—a routine cleaning, teeth whitening, dental implants, Invisalign, or an emergency visit?"
            )
        elif not session["slot"]:
            svc = clinic["services"][session["service_key"]]
            top_slots = ", ".join(available[:3]) if available else "next Monday at 10:00 AM"
            reply = (
                f"{faq_prefix}Great, I can book a {svc['label']} for you. "
                f"We have openings for {top_slots}. Which time works best for you?"
            )
        elif not session["patient_name"]:
            reply = (
                f"{faq_prefix}Perfect, I'll hold {session['slot']} for you. "
                "May I have your full name and the best mobile number for your SMS confirmation?"
            )
        outcome = "in_progress"
        summary = f"In progress — service: {session['service_key'] or 'TBD'}, slot: {session['slot'] or 'TBD'}"

    session["transcript"].append({"role": "assistant", "text": reply})
    save_call_log(
        session_id,
        session["patient_phone"] or session["caller_phone"],
        outcome,
        summary,
        json.dumps(session["transcript"]),
    )
    return {
        "reply": reply,
        "booked": session["booked"],
        "appointment_id": session["appointment_id"],
        "extracted": {
            "service": session["service_key"],
            "slot": session["slot"],
            "patient_name": session["patient_name"],
            "patient_phone": session["patient_phone"],
        },
        "transcript": session["transcript"],
    }
