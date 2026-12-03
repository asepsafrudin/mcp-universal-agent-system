#!/bin/bash
# =============================================================================
# DEPRECATED — JANGAN DIPAKAI (dinonaktifkan 3 Desember 2026)
# =============================================================================
# Alasan penonaktifan (temuan audit 3 Des 2026):
#   1. Skrip ini melakukan `kill -9` pada port 8001 — port itu kini dipakai
#      `mcp-unified-gateway`, sehingga menjalankannya akan mematikan gateway API.
#   2. Skrip mengasumsikan webhook WhatsApp di port 3005, padahal gateway memakai
#      port 3001; port 3005 kini ditempati `korespondensi-frontend`.
#   3. Gateway dijalankan via `nohup` tanpa systemd, sehingga tidak ada
#      Restart=always dan kegagalan bind port tidak terdeteksi.
#
# Jalur resmi (unit sudah tersedia di repo):
#   sudo systemctl start whatsapp-bot-ai
#   sudo systemctl status whatsapp-bot-ai --no-pager
#   curl -s http://127.0.0.1:3001/health
#
# Doktrin & tahapan aktivasi:
#   docs/04-operations/11-aktivasi-gateway-whatsapp-post-blokir.md (§4, §12)
# =============================================================================
set -euo pipefail

cat >&2 <<'EOF'
❌ start-whatsapp-bot.sh DINONAKTIFKAN (deprecated 2026-12-03).

Skrip lama ini mematikan port 8001 (mcp-unified-gateway) dan mengira webhook
berada di port 3005. Gunakan jalur resmi:

  sudo systemctl start whatsapp-bot-ai
  sudo systemctl status whatsapp-bot-ai --no-pager
  curl -s http://127.0.0.1:3001/health

Rujukan: docs/04-operations/11-aktivasi-gateway-whatsapp-post-blokir.md (§4, §12)
EOF
exit 1
