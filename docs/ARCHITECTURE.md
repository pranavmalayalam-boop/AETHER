# AETHER Architecture & Technical Reference

## 1. Optimization Priorities
1. **Code Quality:** Modular routers (`missions_assets.py`, `intelligence_ops.py`), isolated domain services (`navic/`, `georeferencing.py`, `risk_engine.py`, `resource_planner.py`, `exports.py`, `uploads.py`), strongly typed TypeScript interfaces (`frontend/src/lib/api.ts`), shared UI primitives (`DesignSystem.tsx`), and single source of truth via SQLAlchemy + `MissionContext`.
2. **Security:** Server-side MIME/extension/magic-byte/size validation, path-traversal protection (`sanitize_filename`, `build_safe_storage_key`), parameterized SQLAlchemy queries, sliding-window IP rate limiting, HTTP security headers including `Permissions-Policy: geolocation=()`, optional constant-time `X-AETHER-API-Key` enforcement, and `audit_logs`.
3. **Efficiency:** Lazy-loaded React pages (`React.lazy` + `Suspense`), paginated detection queries, composite DB indexes (`ix_detections_mission_class`, `ix_navic_mission_time`, `ix_assets_mission_type`), signed upload URLs for large video assets, and Redis/RQ worker isolation for heavy CV/raster processing.
4. **Testing:** Automated backend `pytest` coverage across NavIC NMEA/RINEX parsing, pinhole georeferencing math, upload security, risk/resource engines, and full E2E demo + CSV/GeoJSON/report exports; worker OpenCV/GeoPandas tests; frontend Vitest + React Testing Library validation & accessibility tests.
5. **Accessibility:** Skip-to-content link, semantic landmarks (`<aside>`, `<header>`, `<main>`, `<table>`), keyboard-accessible modals with `Escape` closing, visible focus rings, and icon + text severity badges (`StatusBadge`) that never rely on color alone.

## 2. Database Schema (15 Entities)
`missions`, `uploaded_assets`, `navic_receivers`, `navic_position_records`, `georeference_records`, `detections`, `damage_assessments`, `processing_jobs`, `agent_executions`, `risk_assessments`, `facilities`, `road_segments`, `emergency_resources`, `resource_assignments`, and `audit_logs` (defined in `backend/app/db/base.py` and `backend/alembic/versions/0001_initial_incident_jobs.py`).

## 3. Seven Cooperating AI Agents (`backend/app/agents/orchestrator.py`)
1. **Image Intelligence Agent** → inspects visual assets and emits structured `Detection` rows.
2. **Damage Assessment Agent** → evaluates detections and multi-temporal pairs into `DamageAssessment` rows (`visual_estimation`).
3. **NavIC Georeferencing Agent** → pairs assets with NavIC fixes via pinhole geodesic projection and evaluates reference checkpoint accuracy.
4. **Spatial Reasoning Agent** → computes proximity to operational `Facility` hubs and `RoadSegment` accessibility ratios.
5. **Risk Prioritisation Agent** → scores sectors (0–100) using explainable weighted factors (`damage_severity`, `people_evidence`, `facility_proximity`, `accessibility`, `resource_gap`, freshness).
6. **Emergency Response Planning Agent** → matches prioritized zones to available `EmergencyResource` pools and assigns honest route advisories (`recommended_verified`, `blocked_reroute`, `illustrative_unverified_road`).
7. **Coordinator Agent** → validates cross-agent completion, consolidates `ProcessingJob` status, and updates mission state.
