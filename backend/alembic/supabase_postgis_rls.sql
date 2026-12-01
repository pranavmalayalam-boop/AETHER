-- Optional Supabase PostgreSQL + PostGIS + Row Level Security setup
-- Run in Supabase SQL Editor after running Alembic migrations (`alembic upgrade head`).

CREATE EXTENSION IF NOT EXISTS postgis;

-- Spatial geometry column helpers for PostGIS-enabled deployments
ALTER TABLE IF EXISTS missions
  ADD COLUMN IF NOT EXISTS geom geography(Point, 4326)
  GENERATED ALWAYS AS (
    CASE
      WHEN latitude IS NOT NULL AND longitude IS NOT NULL
      THEN ST_SetSRID(ST_MakePoint(longitude, latitude), 4326)::geography
      ELSE NULL
    END
  ) STORED;

ALTER TABLE IF EXISTS detections
  ADD COLUMN IF NOT EXISTS geom geography(Point, 4326)
  GENERATED ALWAYS AS (
    CASE
      WHEN latitude IS NOT NULL AND longitude IS NOT NULL
      THEN ST_SetSRID(ST_MakePoint(longitude, latitude), 4326)::geography
      ELSE NULL
    END
  ) STORED;

CREATE INDEX IF NOT EXISTS ix_missions_geom ON missions USING GIST (geom);
CREATE INDEX IF NOT EXISTS ix_detections_geom ON detections USING GIST (geom);

-- Enable Row Level Security (backend service-role bypasses RLS; public anon has no write access)
ALTER TABLE missions ENABLE ROW LEVEL SECURITY;
ALTER TABLE uploaded_assets ENABLE ROW LEVEL SECURITY;
ALTER TABLE detections ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_logs ENABLE ROW LEVEL SECURITY;
