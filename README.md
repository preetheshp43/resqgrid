# RESQGRID — Disaster Response Intelligence & Incident Command System

**RESQGRID** is an Emergency Operations Center (EOC) platform built with **React + TypeScript + FastAPI + SQLAlchemy + Alembic**, designed for disaster incident lifecycle tracking, combinatorial emergency resource allocation, hazard-aware routing, hydrological monitoring, and UAV telemetry/imagery workflows.

> **Legacy Prototype Notice:** The temporary Streamlit prototype ([app.py](app.py)) deployed at `https://resqgrid.streamlit.app/` remains available until the React + FastAPI platform has completed full staging validation.

---

## Architecture Overview

```
React + TypeScript + Vite + Tailwind + Leaflet (src/)
   │  REST (JWT Bearer Auth) + WebSockets (/ws/live)
   ▼
FastAPI API Gateway & RBAC Layer (backend/main.py, backend/api/*)
   │
   ├── Triage Engine (backend/algorithms/triage.py)         — Deterministic weighted risk & urgency formulas
   ├── Hungarian Optimizer (backend/algorithms/optimization.py) — scipy linear_sum_assignment + compatibility checks
   ├── GIS Graph Router (backend/algorithms/routing.py)      — NetworkX Dijkstra hazard-avoiding corridor solver
   ├── Image Analyzer (backend/algorithms/vision.py)         — OpenCV HSV spectral & Canny edge feature extraction
   └── Flood Analyzer (backend/algorithms/flood.py)          — Damped OLS trend extrapolation + threshold monitoring
   │
   ▼
SQLAlchemy ORM + Alembic Migrations (backend/models/*, backend/database/*)
   │
   ▼
PostgreSQL (Production) / SQLite (Local Development)
```

### Key Architectural Guarantees
- **Single Source of Truth:** All operational incidents, fleet inventory, assignments, hazards, flood readings, UAV missions, and SHA-256 audit logs persist in one relational database served by FastAPI.
- **Database-Enforced Double-Allocation Prevention:** `ResourceAssignment` enforces a partial unique index (`ix_unique_active_resource_assignment`) on `(resource_id)` where `status IN ('APPROVED', 'ACTIVE')`, backed by transactional row checks.
- **Selective Resource Release:** Resolving or closing an incident releases **only** the resources assigned to that incident (`current_incident_id == incident.id`), never resetting unrelated active units.
- **Role-Based Access Control (RBAC):** Supports `SYSTEM_ADMIN`, `INCIDENT_COMMANDER`, `OPERATIONS_OFFICER`, `FIELD_RESPONDER`, `MEDICAL_OFFICER`, and `OBSERVER`. Final dispatch approvals require `INCIDENT_COMMANDER` or `SYSTEM_ADMIN` and generate deterministic `hashlib.sha256` chained audit signatures.

---

## Feature Transparency (Real vs. Simulated vs. Experimental)

| Capability | Current Implementation Status | Honest Notes |
|---|---|---|
| Incident Lifecycle & History | **Real (Persistent DB)** | 9-state ICS state machine (`REPORTED` → `CLOSED`) with timestamped transition history. |
| Resource Optimization | **Real (SciPy Hungarian)** | `linear_sum_assignment` over compatibility, readiness, fuel, flood restrictions, capacity, and travel ETA. Explicitly reports unassigned incidents. |
| Disaster Triage Scoring | **Deterministic Formula** | Weighted multi-factor risk & urgency equations with full explanation breakdown. **Not** a trained neural network; does not fabricate ML confidence scores. |
| Image Feature Extraction | **Real OpenCV Heuristics** | Measures Laplacian sharpness, Canny edge density, warm flame pixel ratio, and water-hue coverage on uploaded images. **Not** a trained YOLO/CNN detector. |
| Tactical GIS & Route Analysis | **NetworkX over Demo Graph** | Dijkstra shortest path avoiding impassable road hazards & flooded edges on the Mangaluru road graph. Route safety flags explicitly state whether inputs are simulated/manual vs. live sensors. |
| Flood Intelligence | **Separated Provenance + OLS Trend** | Strictly separates `HISTORICAL`, `LIVE_SENSOR`, `SIMULATED`, and `MODEL_PREDICTION` (damped linear trend demonstration, not calibrated HEC-RAS/SWMM). |
| UAV Reconnaissance | **Simulated Adapter + Real Upload** | `SimulatedUAVAdapter` streams clearly tagged `SIMULATED` telemetry; supports real image upload for OpenCV inspection. Live MAVLink/FLIR hardware stream is planned via adapter interface. |
| Authentication & Audit Log | **Real (JWT + bcrypt + SHA-256)** | Production deployments must set a strong `SECRET_KEY` and disable `SEED_DEMO_DATA=false`. |

---

## Local Setup & Installation

### 1. Environment Configuration
Copy `.env.example` to `.env` and review values (never commit `.env`):
```bash
cp .env.example .env
```

### 2. Backend Setup (FastAPI + Alembic + SQLite/PostgreSQL)
```bash
pip install -r backend/requirements.txt

# Run database migrations
alembic upgrade head

# Start FastAPI server (auto-seeds demonstration data when SEED_DEMO_DATA=true)
uvicorn backend.main:app --reload --port 8000
```
Interactive OpenAPI docs: `http://localhost:8000/docs`  
Health endpoint: `http://localhost:8000/health`

### 3. Frontend Setup (React + TypeScript + Vite)
```bash
npm install
npm run dev
```
Open `http://localhost:5173`.  
On the sign-in screen, development demo accounts for all 6 RBAC roles are selectable (e.g., `commander` / `Cmdr@ResQ2026`, `ops` / `Ops@ResQ2026`, `observer` / `Obs@ResQ2026`). **Remove or rotate all demo accounts in production.**

---

## Running Automated Tests & Checks

### Backend (`pytest`)
```bash
python -m pytest backend/tests -v
```
Tests verify RBAC permissions, incident validation & lifecycle enforcement, Hungarian compatibility & unassigned handling, double-allocation prevention (API + DB unique index), selective resource release on resolution, NetworkX bypass routing, flood provenance separation, and OpenCV image uploads.

### Frontend (`TypeScript` + `Vite` Production Build)
```bash
npm run build
```

---

## Production Deployment Architecture

1. **Database (Managed PostgreSQL):** Provision PostgreSQL and copy the connection string into `DATABASE_URL`.
2. **Backend (Render / Railway):** Use [`render.yaml`](render.yaml) — runs `alembic upgrade head` on pre-deploy and starts `uvicorn backend.main:app --host 0.0.0.0 --port $PORT`. Set `ENVIRONMENT=production`, `SEED_DEMO_DATA=false`, a random `SECRET_KEY`, and your frontend domain in `CORS_ORIGINS`.
3. **Frontend (Vercel):** Set `VITE_API_BASE_URL` to your deployed FastAPI URL. [`vercel.json`](vercel.json) handles SPA client-side routing rewrites.

---

## Known Limitations
- Road network geometry in `backend/algorithms/routing.py` uses a curated regional intersection graph for Mangaluru rather than live OpenStreetMap Overpass/OSRM routing feeds.
- No live municipal river-gauge or physical UAV MAVLink hardware feed is connected; those interfaces use clearly tagged `SIMULATED` records until hardware endpoints are wired.
- Uploaded imagery analysis uses deterministic OpenCV color/edge heuristics rather than an empirically validated deep-learning object detector.
