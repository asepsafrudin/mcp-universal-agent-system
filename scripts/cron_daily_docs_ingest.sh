#!/bin/bash
# Wrapper script for cron to ingest docs into pgvector
# Recommended Cron Schedule (run daily at 02:00 AM):
# 0 2 * * * /home/aseps/MCP/scripts/cron_daily_docs_ingest.sh >> /home/aseps/MCP/logs/cron_docs_ingest.log 2>&1
#
# Environment loading: since 2026-07-07 uses config/env/.env.* (hierarchical)
# Legacy fallback: /home/aseps/MCP/.env (akan dihapus 2026-10)

cd /home/aseps/MCP

# Load environment from config/env/ (hierarchical)
set -a
for f in config/env/.env*; do
    [ -f "$f" ] && . "$f"
done
set +a

# Legacy fallback
if [ -f .env ] && [ -z "$POSTGRES_HOST" ]; then
    set -a
    . .env
    set +a
fi

python3 /home/aseps/MCP/scripts/ingest_docs_pgvector.py
