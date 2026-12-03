# ClinicVoice AI — Step-by-Step Foreign Launch Guide (From India)

Everything in your codebase is ready to demo and deploy. Here is the exact 4-step playbook for what YOU need to do next:

## Step 1: Get a Live Public Link (Free, ~5 Minutes)
1. Push `/Users/akshat/.gemini/antigravity/scratch/clinic-voice-ai` to a GitHub repo.
2. Sign up free at **https://render.com** (or **https://railway.app**).
3. Click **New Web Service → Connect your GitHub repo** (it automatically detects `Dockerfile` / `render.yaml`).
4. Within 2 minutes you get a public HTTPS URL like `https://clinicvoice-ai.onrender.com` that US/UK clinic owners can open on their phone or laptop.

## Step 2: Get a Real US/UK Phone Number From India (~$1.15/month)
You do **not** need to live in the US or UK to buy a US/UK business phone number!
1. **Option A — Twilio (Best for full control, connects directly to `/webhooks/twilio/voice`):**
   - Sign up at **https://www.twilio.com** using your Indian email/phone & international debit/credit card.
   - Go to **Phone Numbers → Manage → Buy a number**, select **United States (+1)** or **United Kingdom (+44)** (costs ~$1.15/month).
   - Under that number's **Voice Configuration → A Call Comes In**, paste:
     `https://YOUR-RENDER-URL.onrender.com/webhooks/twilio/voice` (HTTP POST).
   - Add `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_FROM_NUMBER`, and `GEMINI_API_KEY` (free from https://aistudio.google.com) in Render's Environment Variables.
   - Now ANY US/UK doctor can dial your real US/UK number, talk to Clara 24/7, book an appointment, receive a real SMS, and see their Caller ID & Transcript pop up live on your dashboard!
2. **Option B — Vapi.ai or Retell AI (Fastest ultra-realistic human voice):**
   - Sign up at **https://vapi.ai** or **https://www.retellai.com** — they let you buy a US number inside the dashboard in 1 click and give ultra-low-latency human voices (pay-as-you-go ~$0.07–$0.12/min).

## Step 3: Pitch Your First 7 US/UK Dental Clinics (Zero Paid Ads Needed)
1. Open `leads.md` — you already have 7 real independent US (Austin, TX) and UK (London) private dental clinics.
2. In your live ClinicVoice AI dashboard, use the **top-right "Switch Pitch Clinic Preset"** dropdown (or **1-Click White-Label Customizer**) to set that clinic's exact name (e.g., *Austex Dental* or *Marylebone Smile Clinic*).
3. Send the cold email from `leads.md` (or message the clinic owner on LinkedIn) with your live demo link + US/UK demo phone number so they can test it in 60 seconds.
4. Offer a **7-day free trial** on after-hours / missed calls → convert to **$299–$599/month** once it books its first 1–2 implant/Invisalign patients.

## Step 4: Collect Foreign Payments Legally From India
- Use **Stripe**, **Wise Business**, **Payoneer**, or **Razorpay International** to send USD/GBP subscription invoices directly to your Indian bank account.
- Once your first paying US clinic signs on, sign Twilio + Cloud **HIPAA BAA** (Business Associate Agreement) and enable call-recording disclosure ("This call may be recorded for quality purposes").
