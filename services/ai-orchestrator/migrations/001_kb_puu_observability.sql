-- TASK-065: Hardening/observability Fase 4 — monitoring KB PUU
-- Tabel untuk mencatat setiap query regulasi yang masuk ke search_mcp_knowledge
-- dan hasilnya (hit/miss/fallback).

CREATE TABLE IF NOT EXISTS kb_puu_query_logs (
    id BIGSERIAL PRIMARY KEY,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    user_id TEXT,
    platform TEXT,
    query TEXT NOT NULL,
    namespace TEXT,
    keyword_detected BOOLEAN DEFAULT FALSE,
    tool_called BOOLEAN DEFAULT FALSE,
    result_count INTEGER DEFAULT 0,
    top_pasal TEXT,
    top_similarity NUMERIC(5,4),
    fallback_reason TEXT,
    response_time_ms INTEGER,
    raw_user_message TEXT
);

CREATE INDEX IF NOT EXISTS idx_kb_puu_query_logs_created_at ON kb_puu_query_logs(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_kb_puu_query_logs_user_id ON kb_puu_query_logs(user_id);
CREATE INDEX IF NOT EXISTS idx_kb_puu_query_logs_namespace ON kb_puu_query_logs(namespace);
CREATE INDEX IF NOT EXISTS idx_kb_puu_query_logs_keyword_detected ON kb_puu_query_logs(keyword_detected);
CREATE INDEX IF NOT EXISTS idx_kb_puu_query_logs_tool_called ON kb_puu_query_logs(tool_called);

-- View ringkas untuk dashboard hit rate / fallback rate per hari
CREATE OR REPLACE VIEW kb_puu_daily_stats AS
SELECT
    DATE(created_at) AS date,
    COUNT(*) AS total_queries,
    COUNT(*) FILTER (WHERE tool_called) AS tool_called_count,
    COUNT(*) FILTER (WHERE NOT tool_called) AS fallback_count,
    COUNT(*) FILTER (WHERE result_count > 0) AS hit_count,
    COUNT(*) FILTER (WHERE result_count = 0) AS miss_count,
    ROUND(100.0 * COUNT(*) FILTER (WHERE result_count > 0) / NULLIF(COUNT(*), 0), 2) AS hit_rate_pct,
    ROUND(100.0 * COUNT(*) FILTER (WHERE NOT tool_called) / NULLIF(COUNT(*), 0), 2) AS fallback_rate_pct
FROM kb_puu_query_logs
GROUP BY DATE(created_at)
ORDER BY date DESC;
