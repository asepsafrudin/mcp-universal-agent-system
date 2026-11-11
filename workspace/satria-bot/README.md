# Satria Bot — Cognitive Webhook (Layer 5)

Migrasi bot WhatsApp Satria memakai pola **Strangler Fig**. Baileys (`services/whatsapp-bot-ai`) tetap jadi gateway. Logika kognitif dipindah bertahap ke FastAPI di sini.

## Struktur
| Path | Fungsi |
|---|---|
| `src/main.py` | Webhook FastAPI `:8105` (mode shadow & orkestrasi kognitif) |
| `src/intent_router.py` | Klasifikasi intent multi-modal (RAG / OCR / drafting / umum) |
| `src/memory_manager.py` | Pengelola MemForge Native LTM (`bot:satria:memory`) dengan Zero-Leakage |
| `src/handlers/rag_handler.py` | Handler pencarian semantik pgvector (60 regulasi operasional Kemendagri) |
| `src/handlers/ocr_handler.py` | Handler RunPod GPU Serverless OCR (`runpod_ocr_process`) & Storage Inbox |
| `src/sandbox_executor.py` | Executor sandbox deterministik (RFC-004), RBAC Superadmin, no-sudo, & SSE streaming |
| `src/whatsapp_client.py` | Klien HTTP outbound untuk mengirim balasan mandiri ke Baileys `:3001` |
| `scripts/` | Skrip ingest regulasi, probe semantik, dan unit test modul |
| `docs/` | PRD, TDD, SOP migrasi, RFC-004 Remote Sandbox, [audit penulisan kode](docs/05-audit-penulisan-kode.md) & [rencana perbaikannya](docs/06-rencana-pelaksanaan-rekomendasi-audit.md) ([indeks lengkap](docs/README.md)) |

## Remote Sandbox & Android Streaming API (RFC-004)
Endpoint staging aktif di port `:8105` khusus RBAC Superadmin Asep:
- `POST /api/v1/chat/completions`: Streaming SSE kompatibel OpenAI (ChatGPT-style UI) untuk Android/PWA.
- `POST /api/v1/sandbox/exec`: Eksekusi perintah shell deterministik terisolasi tanpa sudo.
- `POST /api/v1/sandbox/confirm`: Gerbang persetujuan Human-in-the-Loop (HITL) untuk perintah berisiko tinggi.

> **Perubahan perilaku (Audit Fase 0 / P0-3, 6 Okt 2026):** token literal `admin_asep` dan `superadmin` **tidak lagi diterima** sebagai kredensial admin. Klien wajib mengirim secret dari environment (`MCP_WEBHOOK_SECRET` / `WEBHOOK_SECRET`) via `Authorization: Bearer`, `X-Admin-Token`, atau `X-Webhook-Secret`. Status health `/health` kini dihitung dinamis (P0-1), bukan literal `true`.

## Mode Shadow
```
Baileys :3001 ──POST /webhook/wa──▶ Satria :8105 ──proxy──▶ ai-orchestrator :8001 ──▶ balasan WA
                                         └─(background) intent + log JSONL
```
- Pengguna tetap dilayani ai-orchestrator, jadi perilaku produksi tidak berubah.
- Event dicatat di `storage/admin_data/satria_shadow/shadow_events.jsonl`. Pratinjau pesan dibatasi 120 karakter.
- Jika ai-orchestrator mati, Satria mengembalikan 502 dan Baileys memberi tahu pengguna (sama seperti tanpa Satria).

## Menjalankan (systemd — produksi)
Unit: [`infrastructure/systemd/satria-cognitive-webhook.service`](../../infrastructure/systemd/satria-cognitive-webhook.service) (`User=aseps`, `Restart=always`, `After=mcp-ai-orchestrator.service`).
```bash
sudo bash /home/aseps/MCP/workspace/satria-bot/scripts/install_service.sh   # pasang sekali
systemctl status satria-cognitive-webhook
journalctl -u satria-cognitive-webhook -f
curl -s localhost:8105/health
```
Urutan boot: `mcp-ai-orchestrator` ➔ `satria-cognitive-webhook` ➔ `whatsapp-bot-ai` (lewat drop-in).

`scripts/run_shadow.sh` hanya untuk debugging manual. Jangan dipakai saat service aktif.

## Mengarahkan Baileys ke Satria (JANGAN jalankan `node index.js` manual)
Bot produksi berjalan sebagai service systemd `whatsapp-bot-ai` (`Restart=always`). Instance kedua akan memicu **440 Conflict**.
```bash
sudo mkdir -p /etc/systemd/system/whatsapp-bot-ai.service.d
printf '[Service]\nEnvironment=FASTAPI_URL=http://127.0.0.1:8105/webhook/wa\n' | \
  sudo tee /etc/systemd/system/whatsapp-bot-ai.service.d/10-satria-shadow.conf
sudo systemctl daemon-reload && sudo systemctl restart whatsapp-bot-ai
```
**Rollback:**
```bash
sudo rm /etc/systemd/system/whatsapp-bot-ai.service.d/10-satria-shadow.conf
sudo systemctl daemon-reload && sudo systemctl restart whatsapp-bot-ai
```
