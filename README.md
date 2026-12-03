# ClinicVoice AI — 24/7 AI Receptionist & Follow-Up B2B SaaS MVP

A working zero-dependency MVP built for **US & UK private dental and aesthetic clinics**.

## What's Included
1. **24/7 AI Voice Receptionist (`agent.py`)** — Answers patient inquiries (services, pricing, accepted insurance, hours), checks live calendar openings, extracts patient details, and books appointments automatically. Supports both **zero-key demo mode** and live **Gemini API** (`export GEMINI_API_KEY=...`).
2. **Real-Time Clinic Dashboard & Live Call Simulator (`static/index.html`)** — Includes browser voice (Web Speech API mic + speech synthesis) so you can live-demo an incoming US patient call to clinic owners.
3. **Automated Follow-Up Engine (`db.py`)** — Every booked appointment automatically triggers an instant SMS confirmation, a 24-hour no-show prevention reminder, and a post-visit WhatsApp review follow-up.
4. **Twilio Voice Webhook Ready (`app.py`)** — `POST /webhooks/twilio/voice` returns TwiML (`<Gather input="speech">`) ready to attach to any US/UK Twilio phone number.
5. **Curated Foreign Lead List & Cold Email Script (`leads.md`)** — Real independent US (Austin, TX) and UK (London) private dental clinics to start pitching.

## Run Locally
```bash
cd /Users/akshat/.gemini/antigravity/scratch/clinic-voice-ai
python3 app.py
```
Then open `http://127.0.0.1:8080` in your browser.

## Going to Production (US / UK Clients)
1. **Phone Number & Voice:** Connect `/webhooks/twilio/voice` to a US/UK Twilio number (or upgrade to Vapi / Retell / Gemini Live API for ultra-low-latency streaming voice).
2. **Calendar & PMS Sync:** Connect Google Calendar / Cal.com first, then Open Dental or Dentrix for larger US dental practices.
3. **Compliance (US HIPAA / UK GDPR):** Sign a Business Associate Agreement (BAA) with your cloud host (GCP/AWS), Twilio, and LLM provider; enable encryption at rest and call-recording disclosure ("This call may be recorded for quality purposes").
