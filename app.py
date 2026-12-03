import json
import os
import urllib.parse
import uuid
from http.server import HTTPServer, BaseHTTPRequestHandler
from xml.sax.saxutils import escape

from db import (
    CLINIC_PRESETS,
    init_db,
    get_dashboard_data,
    mark_followup_sent,
    update_clinic_config,
    cancel_appointment,
)
from agent import get_or_create_session, handle_patient_message, SESSIONS

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")


class ClinicVoiceHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        print(f"[ClinicVoice AI] {self.address_string()} - {format % args}", flush=True)

    def _send_json(self, data, status=200):
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def _send_xml(self, xml_str, status=200):
        body = xml_str.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/xml")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_body(self):
        length = int(self.headers.get("Content-Length", 0))
        return self.rfile.read(length).decode("utf-8") if length > 0 else ""

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/" or path == "/index.html":
            index_path = os.path.join(STATIC_DIR, "index.html")
            with open(index_path, "rb") as f:
                content = f.read()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)
            return

        if path == "/api/dashboard":
            self._send_json(get_dashboard_data())
            return

        if path == "/health":
            self._send_json({"status": "ok", "service": "ClinicVoice AI Receptionist"})
            return

        self._send_json({"error": "Not found"}, status=404)

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        raw = self._read_body()

        if path == "/api/clinic/settings":
            data = json.loads(raw) if raw else {}
            preset_key = data.get("preset")
            if preset_key and preset_key in CLINIC_PRESETS:
                cfg = update_clinic_config(CLINIC_PRESETS[preset_key])
            else:
                cfg = update_clinic_config(data)
            SESSIONS.clear()
            self._send_json({"ok": True, "clinic": cfg})
            return

        if path == "/api/call/start":
            data = json.loads(raw) if raw else {}
            session_id = data.get("session_id") or f"call_{uuid.uuid4().hex[:8]}"
            caller_phone = data.get("caller_phone") or "+1 (512) 555-0142"
            session = get_or_create_session(session_id, caller_phone)
            self._send_json({
                "session_id": session_id,
                "caller_phone": caller_phone,
                "greeting": session["transcript"][0]["text"],
                "transcript": session["transcript"],
            })
            return

        if path == "/api/call/message":
            data = json.loads(raw) if raw else {}
            session_id = data.get("session_id") or f"call_{uuid.uuid4().hex[:8]}"
            message = data.get("message", "")
            caller_phone = data.get("caller_phone") or "+1 (512) 555-0142"
            result = handle_patient_message(session_id, message, caller_phone)
            self._send_json(result)
            return

        if path == "/api/appointments/cancel":
            data = json.loads(raw) if raw else {}
            appt_id = data.get("id")
            if not appt_id:
                self._send_json({"error": "Missing appointment id"}, status=400)
                return
            cancel_appointment(int(appt_id))
            self._send_json({"ok": True, "id": appt_id})
            return

        if path == "/api/followups/send":
            data = json.loads(raw) if raw else {}
            followup_id = data.get("id")
            if not followup_id:
                self._send_json({"error": "Missing followup id"}, status=400)
                return
            delivery = mark_followup_sent(int(followup_id))
            self._send_json({"ok": True, "id": followup_id, "delivery": delivery})
            return

        # Production-ready Twilio Voice Webhook (connects directly to any US/UK Twilio phone number)
        if path == "/webhooks/twilio/voice":
            form = urllib.parse.parse_qs(raw)
            call_sid = form.get("CallSid", [f"twilio_{uuid.uuid4().hex[:8]}"])[0]
            caller = form.get("From", ["+1 (512) 555-0199"])[0]
            speech = form.get("SpeechResult", [""])[0]

            if not speech:
                session = get_or_create_session(call_sid, caller)
                say_text = escape(session["transcript"][0]["text"])
            else:
                result = handle_patient_message(call_sid, speech, caller)
                say_text = escape(result["reply"])

            twiml = f"""<?xml version="1.0" encoding="UTF-8"?>
<Response>
  <Gather input="speech" action="/webhooks/twilio/voice" method="POST" speechTimeout="auto" language="en-US">
    <Say voice="Polly.Joanna-Neural">{say_text}</Say>
  </Gather>
  <Say voice="Polly.Joanna-Neural">I didn't hear anything. Please call back anytime. Goodbye!</Say>
</Response>"""
            self._send_xml(twiml)
            return

        self._send_json({"error": "Not found"}, status=404)


def run(port=8080):
    init_db()
    host = os.environ.get("HOST", "0.0.0.0")
    server = HTTPServer((host, port), ClinicVoiceHandler)
    print(f"ClinicVoice AI MVP running at http://127.0.0.1:{port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8080"))
    run(port)
