#!/bin/bash
#
# MCP-UNIFIED Health Check Script
# Script ini WAJIB dijalankan di awal setiap tugas untuk memastikan
# MCP-UNIFIED dan service yang dibutuhkan berjalan dengan baik.
#
# Penggunaan: ./mcp_health_check.sh
# Exit code: 0 = semua OK, 1 = ada masalah
#

set -e

echo "=========================================="
echo "MCP-UNIFIED Health Check"
echo "=========================================="
echo ""

ERRORS=0

# 1. Cek PostgreSQL
echo "[1/5] Memeriksa PostgreSQL..."
if pg_isready -h localhost -p 5432 > /dev/null 2>&1; then
    echo "  ✅ PostgreSQL (port 5432) - accepting connections"
else
    echo "  ❌ PostgreSQL (port 5432) - TIDAK DAPAT DIHUBUNGI"
    ERRORS=$((ERRORS + 1))
fi

if pg_isready -h localhost -p 5433 > /dev/null 2>&1; then
    echo "  ✅ PostgreSQL (port 5433) - accepting connections"
else
    echo "  ❌ PostgreSQL (port 5433) - TIDAK DAPAT DIHUBUNGI"
    ERRORS=$((ERRORS + 1))
fi

# 2. Cek Redis
echo ""
echo "[2/5] Memeriksa Redis..."
if redis-cli ping > /dev/null 2>&1; then
    echo "  ✅ Redis - responding"
else
    echo "  ⚠️  Redis - TIDAK DAPAT DIHUBUNGI (opsional)"
fi

# 3. Cek MCP Server SSE
echo ""
echo "[3/5] Memeriksa MCP Server SSE..."
if HEALTH=$(curl -s http://localhost:8000/health 2>/dev/null); then
    echo "  ✅ MCP Server SSE - running"
    echo "  📊 Status: $HEALTH"
else
    echo "  ❌ MCP Server SSE - TIDAK BERJALAN"
    echo "  💡 Jalankan: cd /home/aseps/MCP/mcp-unified && nohup python3 mcp_server_sse.py > /tmp/mcp_server.log 2>&1 &"
    ERRORS=$((ERRORS + 1))
fi

# 4. Cek Database Connection
echo ""
echo "[4/5] Memeriksa koneksi database..."
if PGPASSWORD=REMOVED_SECRET psql -h localhost -p 5432 -U aseps -d mcp -c "SELECT 1;" > /dev/null 2>&1; then
    echo "  ✅ Database 'mcp' - connected"
else
    echo "  ❌ Database 'mcp' - GAGAL TERHUBUNG"
    ERRORS=$((ERRORS + 1))
fi

if PGPASSWORD=REMOVED_SECRET psql -h localhost -p 5433 -U mcp_user -d mcp_knowledge -c "SELECT 1;" > /dev/null 2>&1; then
    echo "  ✅ Database 'mcp_knowledge' - connected"
else
    echo "  ❌ Database 'mcp_knowledge' - GAGAL TERHUBUNG"
    ERRORS=$((ERRORS + 1))
fi

# 5. Cek MCP Tools
echo ""
echo "[5/5] Memeriksa MCP Tools..."
TOOLS_COUNT=$(echo "$HEALTH" | grep -o '"tools_available":[0-9]*' | cut -d: -f2)
if [ ! -z "$TOOLS_COUNT" ]; then
    echo "  ✅ Tools tersedia: $TOOLS_COUNT"
else
    echo "  ⚠️  Tidak dapat membaca jumlah tools"
fi

# 6. Cek Document Management System
echo ""
echo "[6/8] Memeriksa Document Management System..."
if [ -f "/home/aseps/MCP/data/document_management/unified_index.db" ]; then
    echo "  ✅ Database SQLite (unified_index.db) - tersedia"
else
    echo "  ❌ Database SQLite (unified_index.db) - TIDAK DITEMUKAN"
    ERRORS=$((ERRORS + 1))
fi

if crontab -l 2>/dev/null | grep -q "document_management.*indexer.py"; then
    echo "  ✅ Auto-Sync Cron Job - aktif"
else
    echo "  ⚠️  Auto-Sync Cron Job - TIDAK AKTIF (opsional)"
fi

# 7. Cek Memory Distillation System
echo ""
echo "[7/8] Memeriksa Memory Distillation System..."
if [ -f "/home/aseps/MCP/docs/00-meta/ontology.json" ]; then
    echo "  ✅ Ontology Base (ontology.json) - tersedia"
else
    echo "  ❌ Ontology Base (ontology.json) - TIDAK DITEMUKAN"
    ERRORS=$((ERRORS + 1))
fi

if [ -f "/home/aseps/MCP/scripts/quantize_stm_to_ltm.py" ] && [ -f "/home/aseps/MCP/scripts/abstract_ltm_to_knowledge.py" ]; then
    echo "  ✅ Distillation Scripts - tersedia"
else
    echo "  ❌ Distillation Scripts - TIDAK LENGKAP"
    ERRORS=$((ERRORS + 1))
fi

if crontab -l 2>/dev/null | grep -q "abstract_ltm_to_knowledge.py"; then
    echo "  ✅ Knowledge Abstraction Cron - aktif"
else
    echo "  ⚠️  Knowledge Abstraction Cron - TIDAK AKTIF (opsional)"
fi

# 8. Cek Workspace Hygiene (Protokol Blackbox)
echo ""
echo "[8/8] Memeriksa Workspace Hygiene..."
if python3 /home/aseps/MCP/scripts/workspace_hygiene_audit.py; then
    echo "  ✅ Workspace Hygiene - PASSED"
else
    echo "  ❌ Workspace Hygiene - FAILED (Residu atau Pelanggaran Protokol)"
    # ERRORS=$((ERRORS + 1)) # Kita buat opsional atau warning untuk sementara?
    # User ingin improve, jadi kita masukkan ke ERRORS agar terdeteksi serius.
    ERRORS=$((ERRORS + 1))
fi

# Summary
echo ""
echo "=========================================="
if [ $ERRORS -eq 0 ]; then
    echo "✅ SEMUA CHECK LULUS - Sistem siap digunakan"
    exit 0
else
    echo "❌ DITEMUKAN $ERRORS MASALAH - Periksa log di atas"
    exit 1
fi