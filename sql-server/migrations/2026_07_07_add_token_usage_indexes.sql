-- Migration 010: Add Performance Indexes to token_usage
-- Date: 2026-07-07

BEGIN;

-- 1. Composite index untuk query by task + time
CREATE INDEX IF NOT EXISTS token_usage_task_created_idx
    ON token_usage (task_id, created_at DESC);

-- 2. Composite index untuk aggregation per agent
CREATE INDEX IF NOT EXISTS token_usage_agent_created_idx
    ON token_usage (agent_id, created_at DESC);

-- 3. Simple index untuk cost tracking per model
CREATE INDEX IF NOT EXISTS token_usage_model_idx
    ON token_usage (model);

-- 4. Partial index untuk recent data (90 hari terakhir)
--    Catatan: Partial index tidak boleh pakai NOW() (non-IMMUTABLE)
--    Solusi: index semua rows dengan created_at NOT NULL, lalu filter via query
--    Atau gunakan kolom generated (lebih kompleks)
--    Untuk QW #4, kita skip partial index dan gunakan simple index saja
CREATE INDEX IF NOT EXISTS token_usage_created_idx
    ON token_usage (created_at DESC);

COMMIT;

ANALYZE token_usage;
