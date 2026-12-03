import base64
import json
import os
import sqlite3
import urllib.parse
import urllib.request
from datetime import datetime, timedelta

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "clinic.db")

CLINIC_PRESETS = {
    "brightsmile": {
        "name": "BrightSmile Dental Studio",
        "location": "Austin, TX",
        "hours": "Mon-Sat, 8:00 AM - 6:00 PM CST",
        "phone": "+1 (512) 555-0194",
        "receptionist_name": "Clara",
        "currency": "$",
        "insurance": "Delta Dental, Cigna, Aetna, MetLife, and BlueCross BlueShield",
    },
    "austex": {
        "name": "Austex Dental",
        "location": "7318 McNeil Dr, Austin, TX",
        "hours": "Mon-Fri, 8:00 AM - 5:00 PM CST",
        "phone": "+1 (512) 900-6999",
        "receptionist_name": "Clara",
        "currency": "$",
        "insurance": "Delta Dental, Cigna, Aetna, MetLife, and in-house membership plans",
    },
    "marylebone": {
        "name": "Marylebone Smile Clinic",
        "location": "66 Harley Street, London, UK",
        "hours": "Mon-Sat, 9:00 AM - 6:00 PM GMT",
        "phone": "+44 20 7126 8526",
        "receptionist_name": "Sophie",
        "currency": "£",
        "insurance": "Bupa, AXA Health, Vitality, and 0% finance plans",
    },
    "smartdental": {
        "name": "Smart Dental Clinic",
        "location": "81 York Street, Marylebone, London",
        "hours": "Mon-Sat, 9:00 AM - 6:30 PM GMT",
        "phone": "+44 20 3576 2581",
        "receptionist_name": "Sophie",
        "currency": "£",
        "insurance": "Private plans, Bupa, AXA, and monthly Invisalign finance",
    },
}

SERVICES_CATALOG = {
    "dental cleaning": {"label": "Routine Cleaning & Exam", "value": 150, "duration": 45},
    "teeth whitening": {"label": "Zoom Teeth Whitening", "value": 399, "duration": 60},
    "root canal": {"label": "Root Canal Consultation", "value": 950, "duration": 60},
    "dental implant": {"label": "Dental Implant Consultation", "value": 2800, "duration": 60},
    "emergency": {"label": "Emergency Dental Care", "value": 250, "duration": 45},
    "invisalign": {"label": "Invisalign Consultation", "value": 3500, "duration": 45},
}

DEFAULT_SLOTS = [
    "Tomorrow 10:00 AM",
    "Tomorrow 1:30 PM",
    "Tomorrow 4:00 PM",
    "Day After 9:30 AM",
    "Day After 2:00 PM",
    "Day After 4:30 PM",
]


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def get_clinic_config():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT * FROM clinic_settings WHERE id = 1")
    row = cur.fetchone()
    conn.close()
    if row:
        cfg = dict(row)
    else:
        cfg = dict(CLINIC_PRESETS["brightsmile"])
    cur_sym = cfg.get("currency", "$")
    cfg["services"] = {
        k: {**v, "price": f"{cur_sym}{v['value']:,}"}
        for k, v in SERVICES_CATALOG.items()
    }
    return cfg


def update_clinic_config(updates):
    current = get_clinic_config()
    allowed = ["name", "location", "hours", "phone", "receptionist_name", "currency", "insurance"]
    merged = {k: (updates.get(k) or current.get(k)) for k in allowed}
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """INSERT INTO clinic_settings (id, name, location, hours, phone, receptionist_name, currency, insurance)
           VALUES (1, ?, ?, ?, ?, ?, ?, ?)
           ON CONFLICT(id) DO UPDATE SET
               name=excluded.name,
               location=excluded.location,
               hours=excluded.hours,
               phone=excluded.phone,
               receptionist_name=excluded.receptionist_name,
               currency=excluded.currency,
               insurance=excluded.insurance""",
        tuple(merged[k] for k in allowed),
    )
    conn.commit()
    conn.close()
    return get_clinic_config()


def init_db():
    conn = get_conn()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS clinic_settings (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            name TEXT NOT NULL,
            location TEXT NOT NULL,
            hours TEXT NOT NULL,
            phone TEXT NOT NULL,
            receptionist_name TEXT NOT NULL,
            currency TEXT NOT NULL DEFAULT '$',
            insurance TEXT NOT NULL
        )
    """)

    cur.execute("SELECT COUNT(*) FROM clinic_settings")
    if cur.fetchone()[0] == 0:
        p = CLINIC_PRESETS["brightsmile"]
        cur.execute(
            """INSERT INTO clinic_settings (id, name, location, hours, phone, receptionist_name, currency, insurance)
               VALUES (1, ?, ?, ?, ?, ?, ?, ?)""",
            (p["name"], p["location"], p["hours"], p["phone"], p["receptionist_name"], p["currency"], p["insurance"]),
        )

    cur.execute("""
        CREATE TABLE IF NOT EXISTS appointments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_name TEXT NOT NULL,
            patient_phone TEXT NOT NULL,
            service TEXT NOT NULL,
            est_value INTEGER DEFAULT 250,
            slot TEXT NOT NULL,
            status TEXT DEFAULT 'confirmed',
            notes TEXT DEFAULT '',
            created_at TEXT NOT NULL
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS follow_ups (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            appointment_id INTEGER,
            patient_name TEXT NOT NULL,
            patient_phone TEXT NOT NULL,
            channel TEXT DEFAULT 'SMS',
            trigger_type TEXT NOT NULL,
            message TEXT NOT NULL,
            status TEXT DEFAULT 'scheduled',
            scheduled_for TEXT NOT NULL,
            sent_at TEXT,
            FOREIGN KEY (appointment_id) REFERENCES appointments(id)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS call_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT UNIQUE NOT NULL,
            caller_phone TEXT DEFAULT '+1 (512) 555-0142',
            outcome TEXT DEFAULT 'in_progress',
            summary TEXT DEFAULT '',
            transcript TEXT DEFAULT '[]',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
    """)

    cur.execute("SELECT COUNT(*) FROM appointments")
    if cur.fetchone()[0] == 0:
        now = datetime.utcnow().isoformat()
        seed_appts = [
            ("Sarah Jenkins", "+1 (512) 555-0181", "Dental Implant Consultation", 2800, "Tomorrow 11:30 AM", "confirmed", "Booked via 24/7 AI Voice Agent after hours (9:42 PM)", now),
            ("Marcus Vance", "+1 (512) 555-0167", "Zoom Teeth Whitening", 399, "Day After 11:00 AM", "confirmed", "Asked about Delta Dental coverage; booked slot", now),
        ]
        for row in seed_appts:
            cur.execute(
                """INSERT INTO appointments (patient_name, patient_phone, service, est_value, slot, status, notes, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                row,
            )
            appt_id = cur.lastrowid
            cur.execute(
                """INSERT INTO follow_ups (appointment_id, patient_name, patient_phone, channel, trigger_type, message, status, scheduled_for)
                   VALUES (?, ?, ?, 'SMS', '24h No-Show Reminder', ?, 'scheduled', ?)""",
                (
                    appt_id,
                    row[0],
                    row[1],
                    f"Hi {row[0]}! Reminder from BrightSmile Dental Studio: your {row[2]} is confirmed for {row[4]}. Reply C to confirm or R to reschedule.",
                    (datetime.utcnow() + timedelta(hours=12)).strftime("%Y-%m-%d %H:%M UTC"),
                ),
            )

    conn.commit()
    conn.close()


def send_real_twilio_sms(to_phone, body_text):
    """Sends a real SMS via Twilio REST API when env vars are configured; otherwise returns demo mode."""
    sid = os.environ.get("TWILIO_ACCOUNT_SID", "").strip()
    token = os.environ.get("TWILIO_AUTH_TOKEN", "").strip()
    from_num = os.environ.get("TWILIO_FROM_NUMBER", "").strip()
    if not (sid and token and from_num):
        return {"mode": "demo", "delivered": True}

    url = f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json"
    data = urllib.parse.urlencode({"To": to_phone, "From": from_num, "Body": body_text}).encode("utf-8")
    auth = base64.b64encode(f"{sid}:{token}".encode("utf-8")).decode("ascii")
    req = urllib.request.Request(url, data=data, headers={"Authorization": f"Basic {auth}"})
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            return {"mode": "live_twilio", "delivered": True, "status": resp.status}
    except Exception as exc:
        return {"mode": "live_twilio_error", "delivered": False, "error": str(exc)}


def get_available_slots():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT slot FROM appointments WHERE status != 'cancelled'")
    booked = {r["slot"] for r in cur.fetchall()}
    conn.close()
    return [s for s in DEFAULT_SLOTS if s not in booked]


def create_appointment(patient_name, patient_phone, service_label, est_value, slot, notes=""):
    clinic = get_clinic_config()
    conn = get_conn()
    cur = conn.cursor()
    now = datetime.utcnow().isoformat()
    cur.execute(
        """INSERT INTO appointments (patient_name, patient_phone, service, est_value, slot, status, notes, created_at)
           VALUES (?, ?, ?, ?, ?, 'confirmed', ?, ?)""",
        (patient_name, patient_phone, service_label, est_value, slot, notes, now),
    )
    appt_id = cur.lastrowid

    confirm_msg = (
        f"Hi {patient_name}, you're confirmed at {clinic['name']} for {service_label} on {slot}. "
        f"Location: {clinic['location']}."
    )
    send_real_twilio_sms(patient_phone, confirm_msg)

    follow_ups = [
        (
            appt_id,
            patient_name,
            patient_phone,
            "SMS",
            "Instant Confirmation",
            confirm_msg,
            "sent",
            now[:16].replace("T", " ") + " UTC",
            now[:16].replace("T", " ") + " UTC",
        ),
        (
            appt_id,
            patient_name,
            patient_phone,
            "SMS",
            "24h No-Show Reminder",
            f"Hi {patient_name}, friendly reminder for your {service_label} on {slot} at {clinic['name']}. Reply C to confirm or R to reschedule.",
            "scheduled",
            (datetime.utcnow() + timedelta(hours=18)).strftime("%Y-%m-%d %H:%M UTC"),
            None,
        ),
        (
            appt_id,
            patient_name,
            patient_phone,
            "WhatsApp",
            "Post-Visit Care & Review",
            f"Hi {patient_name}, hope your {service_label} at {clinic['name']} went great! Reply here anytime or leave us a quick Google review.",
            "scheduled",
            (datetime.utcnow() + timedelta(days=2)).strftime("%Y-%m-%d %H:%M UTC"),
            None,
        ),
    ]
    cur.executemany(
        """INSERT INTO follow_ups (appointment_id, patient_name, patient_phone, channel, trigger_type, message, status, scheduled_for, sent_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        follow_ups,
    )

    conn.commit()
    conn.close()
    return appt_id


def cancel_appointment(appt_id):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("UPDATE appointments SET status = 'cancelled' WHERE id = ?", (appt_id,))
    conn.commit()
    conn.close()


def save_call_log(session_id, caller_phone, outcome, summary, transcript_json):
    conn = get_conn()
    cur = conn.cursor()
    now = datetime.utcnow().isoformat()
    cur.execute(
        """INSERT INTO call_logs (session_id, caller_phone, outcome, summary, transcript, created_at, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, ?)
           ON CONFLICT(session_id) DO UPDATE SET
               caller_phone=excluded.caller_phone,
               outcome=excluded.outcome,
               summary=excluded.summary,
               transcript=excluded.transcript,
               updated_at=excluded.updated_at""",
        (session_id, caller_phone, outcome, summary, transcript_json, now, now),
    )
    conn.commit()
    conn.close()


def get_dashboard_data():
    clinic = get_clinic_config()
    conn = get_conn()
    cur = conn.cursor()

    cur.execute("SELECT * FROM appointments ORDER BY id DESC")
    appointments = [dict(r) for r in cur.fetchall()]

    cur.execute("SELECT * FROM follow_ups ORDER BY id DESC")
    follow_ups = [dict(r) for r in cur.fetchall()]

    cur.execute("SELECT * FROM call_logs ORDER BY id DESC LIMIT 25")
    calls = []
    for r in cur.fetchall():
        d = dict(r)
        try:
            d["transcript_items"] = json.loads(d.get("transcript") or "[]")
        except Exception:
            d["transcript_items"] = []
        calls.append(d)

    conn.close()

    active_appts = [a for a in appointments if a["status"] != "cancelled"]
    total_value = sum(a["est_value"] for a in active_appts)
    scheduled_followups = sum(1 for f in follow_ups if f["status"] == "scheduled")
    sent_followups = sum(1 for f in follow_ups if f["status"] == "sent")

    integrations = {
        "gemini_live": bool(os.environ.get("GEMINI_API_KEY", "").strip()),
        "twilio_sms_live": bool(
            os.environ.get("TWILIO_ACCOUNT_SID", "").strip()
            and os.environ.get("TWILIO_AUTH_TOKEN", "").strip()
            and os.environ.get("TWILIO_FROM_NUMBER", "").strip()
        ),
    }

    return {
        "clinic": clinic,
        "presets": CLINIC_PRESETS,
        "integrations": integrations,
        "available_slots": get_available_slots(),
        "metrics": {
            "total_appointments": len(active_appts),
            "est_revenue_captured": total_value,
            "calls_handled": len(calls),
            "followups_scheduled": scheduled_followups,
            "followups_sent": sent_followups,
        },
        "appointments": appointments,
        "follow_ups": follow_ups,
        "calls": calls,
    }


def mark_followup_sent(followup_id):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT patient_phone, message FROM follow_ups WHERE id = ?", (followup_id,))
    row = cur.fetchone()
    delivery = {"mode": "demo", "delivered": True}
    if row:
        delivery = send_real_twilio_sms(row["patient_phone"], row["message"])
    now = datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")
    cur.execute(
        "UPDATE follow_ups SET status = 'sent', sent_at = ? WHERE id = ?",
        (now, followup_id),
    )
    conn.commit()
    conn.close()
    return delivery
