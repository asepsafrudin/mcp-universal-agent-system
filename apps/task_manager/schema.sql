-- Skema PostgreSQL untuk Agentic Task Manager (Proposal #29 Fase 1)
-- Prefix tabel tm_* agar tidak bertabrakan dengan scheduler_* atau ula_*.

CREATE TABLE IF NOT EXISTS tm_goals (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    raw_idea TEXT NOT NULL,
    source_channel TEXT NOT NULL DEFAULT 'ide',
    owner_id TEXT NOT NULL,
    namespace TEXT NOT NULL CHECK (lower(namespace) <> 'default'),
    status TEXT NOT NULL CHECK (status IN (
        'idea', 'grounding', 'planned', 'awaiting_approval',
        'running', 'suspended', 'waiting_human', 'completed', 'parked', 'cancelled'
    )),
    priority_band TEXT NOT NULL DEFAULT 'medium',
    risk_level TEXT NOT NULL DEFAULT 'low',
    grounding_summary JSONB NOT NULL DEFAULT '{}'::jsonb,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS tm_tasks (
    id TEXT PRIMARY KEY,
    goal_id TEXT NOT NULL REFERENCES tm_goals(id) ON DELETE CASCADE,
    step_order INTEGER NOT NULL DEFAULT 1,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    target_server TEXT NOT NULL DEFAULT 'core',
    suggested_tool TEXT,
    category TEXT NOT NULL DEFAULT 'general',
    status TEXT NOT NULL CHECK (status IN (
        'pending', 'blocked', 'ready', 'running',
        'suspended', 'waiting_human', 'done', 'failed', 'cancelled'
    )),
    risk_level TEXT NOT NULL DEFAULT 'low',
    requires_human_review BOOLEAN NOT NULL DEFAULT FALSE,
    payload JSONB NOT NULL DEFAULT '{}'::jsonb,
    resume_trigger JSONB,
    result JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS tm_task_dependencies (
    task_id TEXT NOT NULL REFERENCES tm_tasks(id) ON DELETE CASCADE,
    depends_on_task_id TEXT NOT NULL REFERENCES tm_tasks(id) ON DELETE CASCADE,
    PRIMARY KEY (task_id, depends_on_task_id),
    CHECK (task_id <> depends_on_task_id)
);

CREATE TABLE IF NOT EXISTS tm_approval_requests (
    id TEXT PRIMARY KEY,
    goal_id TEXT NOT NULL REFERENCES tm_goals(id) ON DELETE CASCADE,
    task_id TEXT REFERENCES tm_tasks(id) ON DELETE CASCADE,
    requested_by TEXT NOT NULL DEFAULT 'task-manager',
    reason TEXT NOT NULL,
    decision TEXT CHECK (decision IN ('approve', 'revise', 'park', 'reject')),
    decided_by TEXT,
    notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    decided_at TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS tm_task_events (
    id TEXT PRIMARY KEY,
    goal_id TEXT NOT NULL REFERENCES tm_goals(id) ON DELETE CASCADE,
    task_id TEXT REFERENCES tm_tasks(id) ON DELETE CASCADE,
    event_type TEXT NOT NULL,
    actor TEXT NOT NULL,
    detail JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_tm_goals_status_owner ON tm_goals (status, owner_id);
CREATE INDEX IF NOT EXISTS idx_tm_tasks_goal_status ON tm_tasks (goal_id, status);
CREATE INDEX IF NOT EXISTS idx_tm_approvals_pending ON tm_approval_requests (goal_id) WHERE decision IS NULL;
CREATE INDEX IF NOT EXISTS idx_tm_events_goal_created ON tm_task_events (goal_id, created_at DESC);
