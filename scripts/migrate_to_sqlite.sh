#!/usr/bin/env bash
# scripts/migrate_to_sqlite.sh
# SQLite + sqlite-vec migration with WAL mode for Memory Server
# Run from project root: ./scripts/migrate_to_sqlite.sh

set -euo pipefail

DB_PATH="${1:-/home/aseps/MCP/storage/admin_data/memory_v2.db}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "=== SQLite Migration Script ==="
echo "Target database: $DB_PATH"
echo ""

# Create data directory if not exists
mkdir -p "$(dirname "$DB_PATH")"

# Check if sqlite3 is available
if ! command -v sqlite3 &> /dev/null; then
    echo "ERROR: sqlite3 not found. Install with: apt-get install sqlite3"
    exit 1
fi

# Check if sqlite-vec extension is available
if ! python3 -c "import sqlite_vec" 2>/dev/null; then
    echo "WARNING: sqlite-vec Python package not installed."
    echo "Install with: pip install sqlite-vec"
    echo "Or build from source: https://github.com/asg017/sqlite-vec"
fi

echo "Creating database with WAL mode and memories schema..."

sqlite3 "$DB_PATH" <<'SQL'
-- Enable WAL mode for better concurrency
PRAGMA journal_mode=WAL;
PRAGMA synchronous=NORMAL;
PRAGMA busy_timeout=5000;
PRAGMA cache_size=-32768;  -- 32MB cache

-- Create memories table
CREATE TABLE IF NOT EXISTS memories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    key TEXT NOT NULL,
    content TEXT NOT NULL,
    metadata TEXT,  -- JSON
    namespace TEXT NOT NULL,
    category TEXT DEFAULT 'general',
    memory_type TEXT DEFAULT 'semantic',
    validation_status TEXT DEFAULT 'pending',
    source_task_id TEXT,
    tags TEXT,  -- JSON array
    importance INTEGER DEFAULT 5,
    summary TEXT,
    project TEXT,
    source TEXT,
    expires_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    embedding BLOB  -- sqlite-vec vector
);

-- Create indexes for common queries
CREATE INDEX IF NOT EXISTS idx_memories_namespace ON memories(namespace);
CREATE INDEX IF NOT EXISTS idx_memories_category ON memories(category);
CREATE INDEX IF NOT EXISTS idx_memories_key ON memories(key);
CREATE INDEX IF NOT EXISTS idx_memories_created_at ON memories(created_at);
CREATE INDEX IF NOT EXISTS idx_memories_source_task ON memories(source_task_id);

-- Create triggers for updated_at
CREATE TRIGGER IF NOT EXISTS update_memories_timestamp
AFTER UPDATE ON memories
BEGIN
    UPDATE memories SET updated_at = CURRENT_TIMESTAMP WHERE id = NEW.id;
END;

-- Verify WAL mode
PRAGMA journal_mode;
PRAGMA page_size;
PRAGMA cache_size;
PRAGMA synchronous;

-- Show table info
.schema memories
SQL

echo ""
echo "Database created successfully with WAL mode enabled."
echo ""

# Verify the database
echo "=== Verification ==="
sqlite3 "$DB_PATH" <<'SQL'
PRAGMA journal_mode;
SELECT name FROM sqlite_master WHERE type='table';
SELECT COUNT(*) as memories_count FROM memories;
SQL

echo ""
echo "=== Migration Complete ==="
echo "Next steps:"
echo "1. Load sqlite-vec extension in Python: conn.enable_load_extension(True); conn.load_extension('sqlite_vec')"
echo "2. Create vector index: CREATE VIRTUAL TABLE memories_vec USING vec0(embedding FLOAT[384]);"
echo "3. Run embedding backfill for existing memories"