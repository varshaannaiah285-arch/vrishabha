# VRISHABHA – Simple Render Deployment Guide

VRISHABHA is pre-configured so a **single Render Web Service** serves **both** the FastAPI backend (`/api/*`, `/uploads/*`) and the compiled React frontend (`frontend/dist/`). You do **not** need Docker or separate servers unless you specifically want to host the frontend separately.

---

## Option A: Recommended 1-Service Render Setup (Simplest)

Because the repository includes the compiled frontend bundle inside `frontend/dist/`, Render serves your entire website and API from one URL.

### Step 1 — Push latest code to GitHub
Make sure your latest changes are pushed to `https://github.com/varshaannaiah285-arch/vrishabha.git`.

### Step 2 — Click these on Render
1. Go to [https://dashboard.render.com](https://dashboard.render.com) and sign in.
2. Click **New +** → **Web Service** (or **New +** → **Blueprint** to auto-read `render.yaml`).
3. Connect your GitHub account and select **`varshaannaiah285-arch/vrishabha`**.

### Step 3 — Copy & Paste these Exact Settings
| Setting | Value to Copy & Paste |
| :--- | :--- |
| **Name** | `vrishabha-app` *(or any name you like)* |
| **Branch** | `main` |
| **Root Directory** | `backend` |
| **Runtime** | `Python 3` |
| **Build Command** | `pip install -r requirements.txt` |
| **Start Command** | `uvicorn app.main:app --host 0.0.0.0 --port $PORT` |
| **Health Check Path** | `/api/health` |

### Step 4 — Environment Variables (Minimal Required)
Click **Environment** (or **Advanced → Add Environment Variable**):

- `PYTHON_VERSION` = `3.12.8`
- `VRISHABHA_ENV` = `development`
  *(Use `development` for hackathon demo mode so `+91` Phone OTP Demo Mode works cleanly without paid SMS keys. Set to `production` only when real Twilio/Fast2SMS credentials are added — Demo OTP is disabled automatically in `production`.)*
- `CORS_ORIGINS` = `*`

### Step 5 — Optional Persistent Storage (Recommended for Paid/Disk Plans)
- On Render Free Tier, SQLite (`backend/floodline.db`) and uploaded files (`backend/uploads/`) reset whenever Render restarts a container.
- If you attach a **Render Persistent Disk**:
  1. Set **Mount Path** to `/var/data`.
  2. Add Environment Variable: `VRISHABHA_DATA_DIR` = `/var/data`.
  - VRISHABHA automatically stores both SQLite (`floodline.db`) and uploaded photos/audio (`uploads/reports`, `uploads/audio`, `uploads/maintenance`) inside `/var/data`.

### Step 6 — Optional External API Keys (Only if You Want Real Paid Services)
Add these **only if needed**:
- **Server-side Speech-to-Text & AI (Optional):** `OPENAI_API_KEY` or `GEMINI_API_KEY` *(note: Web Speech API works in Google Chrome over Render's `https://` URL automatically for free without keys)*.
- **Real Indian SMS OTP (Optional):** `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_VERIFY_SERVICE_SID` (or `TWILIO_FROM_NUMBER` / `FAST2SMS_API_KEY`).

Click **Create Web Service**. Wait ~2–3 minutes until the status shows **Live**.

---

## Option B: Deploying Frontend Separately (Optional Static Site)

If you ever want the frontend hosted on its own Render Static Site (or Vercel/Netlify):
1. Deploy the backend first using Option A and copy its URL (e.g. `https://vrishabha-api.onrender.com`).
2. In your backend Environment Variables, set `CORS_ORIGINS` = `https://your-frontend-url.onrender.com`.
3. Create a **New + → Static Site** on Render for `varshaannaiah285-arch/vrishabha`:
   - **Root Directory:** `frontend`
   - **Build Command:** `npm install && npm run build`
   - **Publish Directory:** `dist`
   - **Environment Variable:** `VITE_API_BASE_URL` = `https://vrishabha-api.onrender.com`
   *(SPA redirects are pre-configured via `frontend/public/_redirects`.)*

---

## Post-Deploy Testing Checklist

Once Render shows **Live**, open your Render URL (`https://<your-app>.onrender.com`):
1. **Health Check:** Visit `/api/health` and confirm `"status": "ok"` and `"database_connected": true`.
2. **Landing Page:** Verify hero image, flowing river animation, `VRISHABHA` branding, and 5-language switcher (`EN`, `ಕನ್ನಡ`, `हिन्दी`, `తెలుగు`, `தமிழ்`).
3. **User Login (`/login`):** Test Demo Operator (`operator@vrishabha.city` / `Vrishabha@2026`), Demo Admin (`admin@vrishabha.city` / `Admin@2026`), and `+91` Phone OTP in Demo Mode.
4. **Full Command-Centre Dashboard (`/dashboard`):** Confirm Leaflet GPS map, Risk Overview, Rainfall & Water-Level charts, Voice Assistant microphone/transcript, Live Monitoring, Citizen Reports, Alerts, Maintenance, and Settings.
5. **Organisation Portal (`/org-login` → `/org-dashboard`):** Verify Demo Organisation login (`Green City Foundation` / `contact@greencityfoundation.demo` / `GreenCity@2026`).
