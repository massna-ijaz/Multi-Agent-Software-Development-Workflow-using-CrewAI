-- ============================================================
-- Supabase Database Setup for CrewAI Multi-Agent System
-- Run this in your Supabase SQL Editor:
-- https://supabase.com/dashboard → SQL Editor
-- ============================================================

-- Table: crew_runs
-- Stores a log of every pipeline run

CREATE TABLE IF NOT EXISTS crew_runs (
    id              UUID DEFAULT gen_random_uuid() PRIMARY KEY,
    run_id          TEXT NOT NULL UNIQUE,
    timestamp       TIMESTAMPTZ DEFAULT NOW(),
    status          TEXT NOT NULL CHECK (status IN ('completed', 'failed', 'running')),
    requirements    TEXT,           -- First 500 chars of the requirements doc
    outputs         JSONB,          -- JSON blob of all agent output previews
    error           TEXT,           -- Error message if status = 'failed'
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

-- Index for fast lookup by run_id
CREATE INDEX IF NOT EXISTS idx_crew_runs_run_id ON crew_runs (run_id);

-- Index for filtering by status
CREATE INDEX IF NOT EXISTS idx_crew_runs_status ON crew_runs (status);

-- Index for sorting by timestamp
CREATE INDEX IF NOT EXISTS idx_crew_runs_timestamp ON crew_runs (timestamp DESC);

-- ── Row Level Security (Optional) ────────────────────────────────────────────
-- Enable RLS if you want to secure this table in production.
-- For this learning project, disable it for simplicity:

ALTER TABLE crew_runs DISABLE ROW LEVEL SECURITY;

-- ── Verification Query ───────────────────────────────────────────────────────
-- Run this to verify the table was created:
-- SELECT * FROM crew_runs ORDER BY created_at DESC LIMIT 10;
