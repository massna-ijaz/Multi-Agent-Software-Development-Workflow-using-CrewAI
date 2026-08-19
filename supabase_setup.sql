-- ============================================================
-- Supabase Database Setup — Multi-Agent AI Studio
-- Run this ENTIRE script in:
-- https://supabase.com/dashboard → SQL Editor → New Query
-- ============================================================


-- ============================================================
-- TABLE 1: profiles
-- Mirrors auth.users — stores display info for each user
-- Auto-populated when user signs in with Google
-- ============================================================

CREATE TABLE IF NOT EXISTS public.profiles (
    id              UUID REFERENCES auth.users(id) ON DELETE CASCADE PRIMARY KEY,
    email           TEXT,
    full_name       TEXT,
    avatar_url      TEXT,
    provider        TEXT DEFAULT 'google',
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    last_seen_at    TIMESTAMPTZ DEFAULT NOW()
);

-- Auto-create profile when a new user signs up via Google OAuth
CREATE OR REPLACE FUNCTION public.handle_new_user()
RETURNS TRIGGER AS $$
BEGIN
  INSERT INTO public.profiles (id, email, full_name, avatar_url)
  VALUES (
    NEW.id,
    NEW.email,
    NEW.raw_user_meta_data->>'full_name',
    NEW.raw_user_meta_data->>'avatar_url'
  )
  ON CONFLICT (id) DO UPDATE SET
    last_seen_at = NOW(),
    full_name    = EXCLUDED.full_name,
    avatar_url   = EXCLUDED.avatar_url;
  RETURN NEW;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Trigger: fires on every new Supabase Auth user
DROP TRIGGER IF EXISTS on_auth_user_created ON auth.users;
CREATE TRIGGER on_auth_user_created
  AFTER INSERT ON auth.users
  FOR EACH ROW EXECUTE FUNCTION public.handle_new_user();


-- ============================================================
-- TABLE 2: sessions
-- Each pipeline run = one session (belongs to a user)
-- ============================================================

CREATE TABLE IF NOT EXISTS public.sessions (
    id              UUID DEFAULT gen_random_uuid() PRIMARY KEY,
    user_id         UUID REFERENCES auth.users(id) ON DELETE CASCADE NOT NULL,
    title           TEXT,                       -- Auto-generated from first prompt
    prompt          TEXT NOT NULL,              -- Original user prompt
    status          TEXT DEFAULT 'running'
                    CHECK (status IN ('running', 'completed', 'failed')),
    elapsed_seconds NUMERIC(8,2),              -- Total pipeline run time
    agents_output   JSONB DEFAULT '{}',        -- All 8 agent outputs stored here
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    completed_at    TIMESTAMPTZ
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_sessions_user_id   ON public.sessions (user_id);
CREATE INDEX IF NOT EXISTS idx_sessions_created   ON public.sessions (created_at DESC);
CREATE INDEX IF NOT EXISTS idx_sessions_status    ON public.sessions (status);


-- ============================================================
-- TABLE 3: chats
-- Individual Q&A messages (the direct chat feature)
-- Each message belongs to a user and optionally a session
-- ============================================================

CREATE TABLE IF NOT EXISTS public.chats (
    id              UUID DEFAULT gen_random_uuid() PRIMARY KEY,
    user_id         UUID REFERENCES auth.users(id) ON DELETE CASCADE NOT NULL,
    session_id      UUID REFERENCES public.sessions(id) ON DELETE SET NULL,
    role            TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
    content         TEXT NOT NULL,
    agent_id        TEXT,                       -- e.g. 'orchestrator', 'developer'
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_chats_user_id     ON public.chats (user_id);
CREATE INDEX IF NOT EXISTS idx_chats_session_id  ON public.chats (session_id);
CREATE INDEX IF NOT EXISTS idx_chats_created     ON public.chats (created_at ASC);


-- ============================================================
-- TABLE 4: crew_runs (existing — keep for CLI compatibility)
-- ============================================================

CREATE TABLE IF NOT EXISTS public.crew_runs (
    id              UUID DEFAULT gen_random_uuid() PRIMARY KEY,
    run_id          TEXT NOT NULL UNIQUE,
    timestamp       TIMESTAMPTZ DEFAULT NOW(),
    status          TEXT NOT NULL CHECK (status IN ('completed', 'failed', 'running')),
    requirements    TEXT,
    outputs         JSONB,
    error           TEXT,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_crew_runs_run_id    ON public.crew_runs (run_id);
CREATE INDEX IF NOT EXISTS idx_crew_runs_status    ON public.crew_runs (status);
CREATE INDEX IF NOT EXISTS idx_crew_runs_timestamp ON public.crew_runs (timestamp DESC);


-- ============================================================
-- ROW LEVEL SECURITY (RLS)
-- Users can only see/modify their OWN rows
-- ============================================================

-- Enable RLS on all tables
ALTER TABLE public.profiles  ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.sessions  ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.chats     ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.crew_runs DISABLE ROW LEVEL SECURITY;  -- public table, no auth needed

-- profiles: user can read/update only their own profile
CREATE POLICY "profiles: own read"   ON public.profiles FOR SELECT USING (auth.uid() = id);
CREATE POLICY "profiles: own update" ON public.profiles FOR UPDATE USING (auth.uid() = id);

-- sessions: user can CRUD only their own sessions
CREATE POLICY "sessions: own all" ON public.sessions
  USING (auth.uid() = user_id)
  WITH CHECK (auth.uid() = user_id);

-- chats: user can CRUD only their own chats
CREATE POLICY "chats: own all" ON public.chats
  USING (auth.uid() = user_id)
  WITH CHECK (auth.uid() = user_id);


-- ============================================================
-- VERIFICATION — Run after setup to confirm tables exist:
-- ============================================================
-- SELECT table_name FROM information_schema.tables
-- WHERE table_schema = 'public'
-- ORDER BY table_name;
--
-- Expected: chats, crew_runs, profiles, sessions
