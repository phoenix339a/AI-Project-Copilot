CREATE TABLE IF NOT EXISTS project_sessions (
    session_id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL,
    latest_run_id TEXT
);

CREATE TABLE IF NOT EXISTS project_runs (
    run_id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL REFERENCES project_sessions(session_id) ON DELETE CASCADE,
    requirement TEXT NOT NULL,
    status TEXT NOT NULL,
    review_rounds INTEGER NOT NULL DEFAULT 0,
    review_approved BOOLEAN NOT NULL DEFAULT FALSE,
    events JSONB NOT NULL DEFAULT '[]'::JSONB,
    artifacts JSONB NOT NULL DEFAULT '{}'::JSONB,
    error TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS agent_audit_logs (
    id BIGSERIAL PRIMARY KEY,
    session_id TEXT NOT NULL,
    run_id TEXT NOT NULL,
    agent_name TEXT NOT NULL,
    node_name TEXT NOT NULL,
    action_type TEXT NOT NULL,
    input_summary TEXT NOT NULL,
    output_summary TEXT NOT NULL,
    status TEXT NOT NULL,
    latency_ms INTEGER NOT NULL,
    error_message TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_project_sessions_updated_at ON project_sessions(updated_at);
CREATE INDEX IF NOT EXISTS idx_project_runs_session_id ON project_runs(session_id);
CREATE INDEX IF NOT EXISTS idx_project_runs_updated_at ON project_runs(updated_at);
CREATE INDEX IF NOT EXISTS idx_agent_audit_logs_session_id ON agent_audit_logs(session_id);
CREATE INDEX IF NOT EXISTS idx_agent_audit_logs_run_id ON agent_audit_logs(run_id);
CREATE INDEX IF NOT EXISTS idx_agent_audit_logs_created_at ON agent_audit_logs(created_at);
