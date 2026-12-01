# AETHER — Agentic Disaster Intelligence Platform

**"From Satellite Intelligence to Coordinated Emergency Response."**

AETHER is a unified, production-ready disaster assessment and emergency response platform built for the **PromptWars × TechSpark** hackathon. It integrates multi-temporal satellite and UAV imagery, computer vision object detection, **India's NavIC (IRNSS)** positioning and image georeferencing, seven cooperating AI agents, explainable risk prioritisation, and emergency resource deployment.

---

## Architecture & Deployment Topology

AETHER separates lightweight web/API execution from compute-intensive CV/AI and raster workloads so the platform deploys cleanly to **Vercel**:

- **Frontend (`frontend/`):** React 19, TypeScript, Vite 8, Tailwind CSS v4, React Router, Recharts, Leaflet / React Leaflet, Zod, React Hook Form, Axios. Deployed as static SPA on **Vercel** (`vercel.json`).
- **Lightweight API (`backend/` + `api/index.py`):** FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, `psycopg`, Supabase Storage signed URLs, NavIC NMEA/RINEX/geodesy parsers, deterministic 7-agent orchestrator, CSV/GeoJSON/Markdown exports.
- **Database & Object Storage (Managed Production):** **Supabase PostgreSQL** (+ optional PostGIS & RLS in `backend/alembic/supabase_postgis_rls.sql`) and **Supabase Storage** signed upload/download URLs. Local development falls back cleanly to SQLite (`sqlite:///./aether_dev.db`) when `DATABASE_URL` is unset.
- **Compute Worker (`worker/`):** Isolated Python worker (Redis + RQ) running OpenCV, ONNX Runtime, CPU PyTorch, Ultralytics, Transformers, GeoPandas, Shapely, Rasterio, and PyProj outside Vercel serverless request limits.

---

## Non-Negotiable NavIC Positioning Design

- AETHER uses **ISRO's NavIC (IRNSS)** as its designated satellite navigation system ([ISRO NavIC Overview](https://www.isro.gov.in/ISRO_EN/SatelliteNavigationServices.html)).
- **Browser geolocation (`navigator.geolocation`) is never used** and is blocked via HTTP `Permissions-Policy: geolocation=()`.
- Pure GPS (`$GP...`) sentences are rejected when importing NavIC logs; only NavIC talkers (`GI`), NMEA 4.11+ NavIC system ID (`4`), NavIC RINEX (`I`), or proprietary NavIC frames are stored as NavIC-derived.
- When hardware receivers are unavailable, AETHER supports NMEA 0183 / RINEX file import, clearly labelled **MANUAL** coordinate entry, and a clearly labelled **DEMO** dataset (`DEMO FLOOD RESPONSE — INDIA`).
- Positional accuracy against the `<= 10 m` mean-error target is evaluated honestly via GeographicLib WGS84 geodesic distances against independent reference coordinates. If no reference points exist, the UI reports `"Accuracy not evaluated — reference coordinates unavailable."`

---

## Quick Start (Local Development)

### 1. Environment Templates
Copy the templates before configuring external credentials:
- `frontend/.env.example` → `frontend/.env.local` (public `VITE_*` vars only — **never** put secrets here)
- `backend/.env.example` → `backend/.env`
- `worker/.env.example` → `worker/.env`

### 2. Backend API
```powershell
cd backend
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```
On first startup with an empty database, AETHER seeds the reproducible **`DEMO FLOOD RESPONSE — INDIA`** mission (`mis_demo_flood_india`).

### 3. Frontend
```powershell
cd frontend
npm run dev
```
Open `http://127.0.0.1:5173`.

### 4. Background Worker (Optional for Async Video/AI Jobs)
Requires a running Redis server (`REDIS_URL`):
```powershell
cd worker
.\.venv\Scripts\python.exe worker.py
```

---

## Vercel & Supabase Production Deployment

1. **Database & Storage (Supabase):**
   - Create a Supabase project, set `DATABASE_URL` (`postgresql+psycopg://...`) in Vercel environment variables, and run `alembic upgrade head`.
   - Optionally apply `backend/alembic/supabase_postgis_rls.sql` in the Supabase SQL Editor for PostGIS `GIST` spatial indexes and Row Level Security.
   - Create a private Supabase Storage bucket (`aether-media`) and set `SUPABASE_URL`, `SUPABASE_ANON_KEY`, and `SUPABASE_SERVICE_ROLE_KEY` in backend/Vercel server env vars (never in `VITE_*`).
2. **Vercel Deployment:**
   - Connect this GitHub repository to Vercel (`vercel.json` builds `frontend/dist` and routes `/api/*` to `api/index.py` using root `requirements.txt` without heavy AI binaries).
   - Set `VITE_API_BASE_URL=` (empty for same-origin `/api` on Vercel, or your external FastAPI URL).
3. **External Python Worker:**
   - Deploy `worker/` to Railway, Render, Fly.io, or an edge GPU/CPU VM connected to managed Redis (`REDIS_URL`) and the same `DATABASE_URL` + `SUPABASE_*` credentials.

---

## Testing & Verification Commands

- **Frontend checks:**
  ```powershell
  cd frontend
  npm run typecheck
  npm run lint
  npm test
  npm run build
  ```
- **Backend checks:**
  ```powershell
  cd backend
  .\.venv\Scripts\python.exe -m pytest -v
  ```
- **Worker checks:**
  ```powershell
  cd worker
  .\.venv\Scripts\python.exe -m pytest -v
  ```

---

## Known Limitations & Honest Disclaimers

- **Visual Damage & Risk Scores:** Automated damage classifications are `visual_estimation` until field-verified; risk scores indicate operational urgency and are **not** verified casualty counts.
- **Routing Advisories:** Routes marked `illustrative_unverified_road` or `blocked_reroute` indicate unverified or impacted corridors and require ground confirmation before dispatch.
- **ISRO Alignment:** The System Settings Space Technology section documents complementary satellite (EO/SAR/Hyperspectral) + UAV + NavIC architecture without claiming official ISRO affiliation or direct restricted-feed access.
- **Pretrained AI Weights:** Heavy YOLO/ONNX weights are intentionally excluded from Git and Vercel bundles; the worker defaults transparently to an OpenCV contour inspector unless a local model is staged in `AETHER_MODELS_DIR`.
