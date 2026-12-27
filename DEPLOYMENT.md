# VRISHABHA – Single-Service Render Deployment Guide

VRISHABHA deploys cleanly as **ONE Render Web Service** built from the **repository root**. During the Render build step, Render installs Python backend dependencies, installs React/Vite dependencies via `npm ci`, compiles `frontend/dist`, and launches FastAPI (`uvicorn`) to serve:

- The React frontend (`/`, `/login`, `/dashboard/*`, `/org-dashboard/*`, and all SPA refreshes + static assets)
- All backend APIs (`/api/*`) and interactive Swagger documentation (`/docs`)
- Persistent media uploads (`/uploads/*`)

---

## Single-Service Render Settings (Copy & Paste)

1. Go to [https://dashboard.render.com](https://dashboard.render.com) → **New +** → **Web Service** (or **New +** → **Blueprint** to auto-import `render.yaml`).
2. Connect GitHub repository **`varshaannaiah285-arch/vrishabha`**.
3. Configure these exact settings:

| Setting | Value to Copy & Paste |
| :--- | :--- |
| **Name** | `vrishabha-app` *(or any name you like)* |
| **Branch** | `main` |
| **Root Directory** | *(leave blank / repository root `.`)* |
| **Runtime** | `Python 3` |
| **Build Command** | `pip install -r backend/requirements.txt && npm --prefix frontend ci && npm --prefix frontend run build` |
| **Start Command** | `uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port $PORT` |
| **Health Check Path** | `/api/health` |

---

## Environment Variables in Render

### Core / Required Settings
- `PYTHON_VERSION` = `3.12.8`
- `VRISHABHA_ENV` = `development`
  *(Use `development` for hackathon Demo OTP when SMS keys aren't set. Set to `production` when real Twilio/Fast2SMS keys are configured.)*
- `CORS_ORIGINS` = `*`

### Recommended Persistent Storage (Database & Uploaded Photos/Audio)
On Render's free ephemeral filesystem, SQLite records and uploaded photos/audio reset whenever a container restarts or redeploys. To persist data:
1. Attach a **Render Persistent Disk** mounted at `/var/data`.
2. Add environment variable: `VRISHABHA_DATA_DIR` = `/var/data`.
   *(VRISHABHA automatically stores `floodline.db` and `uploads/reports`, `uploads/audio`, `uploads/maintenance` under `VRISHABHA_DATA_DIR`.)*

### Optional External Provider Keys
- **Server Speech-to-Text & External AI (Optional):** `OPENAI_API_KEY`, `GEMINI_API_KEY`, or `GROQ_API_KEY` *(note: browser Web Speech API works automatically in online Google Chrome over Render's `https://` URL even without these keys)*.
- **Reverse Geocoding Override (Optional):** `REVERSE_GEOCODE_URL` *(defaults to `https://nominatim.openstreetmap.org/reverse`)*.
- **Real `+91` SMS OTP (Optional):** `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_VERIFY_SERVICE_SID` (or `TWILIO_FROM_NUMBER` / `FAST2SMS_API_KEY`).

---

## Local Testing Command (From Repository Root)

```bash
uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

## Post-Deploy Verification

Once Render shows **Live**, open your single Render URL (`https://<your-app>.onrender.com`):
1. **`/`**: Confirms the built React landing page loads cleanly.
2. **`/dashboard` & refresh**: Confirms SPA routing & browser refreshes work directly from FastAPI.
3. **`/api/health`**: Confirms `"status": "ok"`, `"database_connected": true`, and `"frontend_bundle_present": true`.
4. **`/docs`**: Confirms FastAPI interactive Swagger API docs remain accessible and unblocked.
