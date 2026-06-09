-- -----------------------------------------------------------------------------
-- Tabel Log Hybrid Browser Orchestration
-- Menyimpan metrik dan log penggunaan agent-browser vs Playwright
-- -----------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS browser_hybrid_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    timestamp TIMESTAMPTZ DEFAULT NOW(),
    engine VARCHAR(50) NOT NULL, -- 'agent_browser' atau 'playwright'
    tool_name VARCHAR(100) NOT NULL,
    input_summary TEXT,
    duration_ms INTEGER,
    snapshot_tokens INTEGER DEFAULT 0,
    status VARCHAR(50) NOT NULL, -- 'success', 'error', 'fallback_triggered', 'fallback_executed'
    error_code VARCHAR(100),
    error_message TEXT,
    fallback_to VARCHAR(50)
);

-- Indexing untuk query observabilitas
CREATE INDEX IF NOT EXISTS idx_browser_logs_timestamp ON browser_hybrid_logs(timestamp);
CREATE INDEX IF NOT EXISTS idx_browser_logs_engine ON browser_hybrid_logs(engine);
CREATE INDEX IF NOT EXISTS idx_browser_logs_status ON browser_hybrid_logs(status);
