#!/usr/bin/env bash
# Pasang service systemd Satria + perbarui drop-in whatsapp-bot-ai.
# Jalankan: sudo bash /home/aseps/MCP/workspace/satria-bot/scripts/install_service.sh
# (sudo hanya menyentuh /etc/systemd; tidak ada perubahan file di workspace.)
set -euo pipefail

if [[ $EUID -ne 0 ]]; then
  echo "Jalankan dengan sudo." >&2; exit 1
fi

SRC="/home/aseps/MCP/infrastructure/systemd"
UNIT="satria-cognitive-webhook.service"

install -m 0644 "${SRC}/${UNIT}" "/etc/systemd/system/${UNIT}"
install -d -m 0755 /etc/systemd/system/whatsapp-bot-ai.service.d
install -m 0644 "${SRC}/whatsapp-bot-ai.service.d/10-satria-shadow.conf" \
  /etc/systemd/system/whatsapp-bot-ai.service.d/10-satria-shadow.conf

systemctl daemon-reload

# Hentikan instance manual (nohup) milik aseps agar port 8105 bebas.
pkill -u aseps -f "satria-bot/src/main.py" || true
for _ in $(seq 1 10); do ss -tln | grep -q "127.0.0.1:8105 " || break; sleep 0.5; done

systemctl enable --now "${UNIT}"
sleep 3
systemctl --no-pager --lines=5 status "${UNIT}"
curl -fsS http://127.0.0.1:8105/health && echo
echo "OK: ${UNIT} aktif. Drop-in whatsapp-bot-ai diperbarui (berlaku saat restart bot berikutnya)."
