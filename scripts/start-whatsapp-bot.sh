#!/bin/bash
# =============================================
# Aktivasi WhatsApp AI Bot - Unified Services
# =============================================

echo "🔧 Memulai WhatsApp AI Bot Services..."

# 1. Cek & Kill proses lama di port 8001
PID_8001=$(lsof -ti:8001 2>/dev/null)
if [ -n "$PID_8001" ]; then
    echo "   ⚠️  Port 8001 (FastAPI) masih dipakai PID $PID_8001, mematikan..."
    kill -9 $PID_8001 2>/dev/null
    sleep 1
    echo "   ✅ Port 8001 dibebaskan"
fi

# 2. Cek & Kill proses lama di port 3005
PID_3005=$(lsof -ti:3005 2>/dev/null)
if [ -n "$PID_3005" ]; then
    echo "   ⚠️  Port 3005 (Webhook) masih dipakai PID $PID_3005, mematikan..."
    kill -9 $PID_3005 2>/dev/null
    sleep 1
    echo "   ✅ Port 3005 dibebaskan"
fi

# 3. Jalankan FastAPI Backend (AI Orchestrator) di background
echo ""
echo "⏳ Menjalankan FastAPI Backend (port 8001)..."
cd /home/aseps/MCP/services/ai-orchestrator
nohup /home/aseps/MCP/.venv/bin/python -m uvicorn main:app --host 0.0.0.0 --port 8001 > /tmp/fastapi-whatsapp.log 2>&1 &
FASTAPI_PID=$!
echo "   ✅ FastAPI berjalan dengan PID $FASTAPI_PID (log: /tmp/fastapi-whatsapp.log)"

sleep 2

# 4. Jalankan Node.js WhatsApp Bot di background
echo ""
echo "⏳ Menjalankan WhatsApp Bot Webhook (port 3005)..."
cd /home/aseps/MCP/services/whatsapp-bot-ai
nohup node index.js > /tmp/whatsapp-bot.log 2>&1 &
BOT_PID=$!
echo "   ✅ WhatsApp Bot berjalan dengan PID $BOT_PID (log: /tmp/whatsapp-bot.log)"

sleep 2

# 5. Verifikasi
echo ""
echo "🔍 Verifikasi Service:"
echo "---------------------"
sleep 1

# Cek FastAPI
if curl -sf http://localhost:8001/health > /dev/null 2>&1; then
    echo "   ✅ FastAPI Backend   : http://localhost:8001/health — OK"
else
    echo "   ❌ FastAPI Backend   : http://localhost:8001 — TIDAK RESPON"
fi

# Cek Webhook (cek proses dulu)
if ps -p $BOT_PID > /dev/null 2>&1; then
    echo "   ✅ WhatsApp Bot     : http://localhost:3005 — PID $BOT_PID (proses berjalan)"
else
    echo "   ❌ WhatsApp Bot     : PID $BOT_PID — TIDAK BERJALAN"
fi

echo ""
echo "=== Selesai! ==="
echo ""
echo "📋 Log files:"
echo "   FastAPI  : tail -f /tmp/fastapi-whatsapp.log"
echo "   Bot      : tail -f /tmp/whatsapp-bot.log"
echo ""
echo "⏹️  Untuk menghentikan semua service:"
echo "   kill $FASTAPI_PID $BOT_PID"