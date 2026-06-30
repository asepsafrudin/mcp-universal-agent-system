#!/bin/bash
# Wrapper script for cron to ingest docs into pgvector
# Recommended Cron Schedule (run daily at 02:00 AM):
# 0 2 * * * /home/aseps/MCP/scripts/cron_daily_docs_ingest.sh >> /home/aseps/MCP/logs/cron_docs_ingest.log 2>&1

cd /home/aseps/MCP
source .env
python3 /home/aseps/MCP/scripts/ingest_docs_pgvector.py
