# Integrasi Antigravity Brain → LTM (Cline ↔ Antigravity)

> **Tier 2 — Source of Truth** | Status: ✅ Aktif (2026-08-18)
> Memungkinkan Cline (dan agent lain) mencari riwayat percakapan Antigravity untuk konteks proyek.

---

## 1. Tujuan

Menyinkronkan folder `~/.gemini/antigravity-ide/brain/` (riwayat percakapan Antigravity IDE)
ke LTM (PostgreSQL `memories` table, namespace `antigravity_brain`), sehingga Cline dapat
melakukan **semantic search** terhadap riwayat kerja Antigravity.

## 2. Komponen

| Komponen | Lokasi | Fungsi |
|----------|--------|--------|
| Script sync | `scripts/maintenance/sync_antigravity_brain_to_db.py` | Extrak ringkasan dari `brain/` → UPSERT ke DB |
| Systemd timer | `infrastructure/systemd/sync-antigravity-brain.timer` | Jalankan sync setiap jam |
| Systemd service | `infrastructure/systemd/sync-antigravity-brain.service` | ExecStart untuk script |
| Log | `storage/antigravity-brain-sync.log` | Log sinkronisasi |

## 3. Cara Akses (Cline)

Untuk mencari riwayat percakapan Antigravity di proyek:

```
memory_search(query, namespace="antigravity_brain")
```

Contoh MCP tool:
- `memory_search(query="RBAC DASHTU OTP", namespace="antigravity_brain")`
- `memory_list(namespace="antigravity_brain")`

Untuk melihat detail percakapan lengkap, baca transcript:
```
~/.gemini/antigravity-ide/brain/<conversation_id>/.system_generated/logs/transcript.jsonl
```

## 4. Trigger Manual

```bash
# Sync langsung (incremental — hanya yang berubah)
python3 /home/aseps/MCP/scripts/maintenance/sync_antigravity_brain_to_db.py

# Paksa re-sync semua
python3 /home/aseps/MCP/scripts/maintenance/sync_antigravity_brain_to_db.py --force

# Preview tanpa menulis ke DB
python3 /home/aseps/MCP/scripts/maintenance/sync_antigravity_brain_to_db.py --dry-run
```

## 5. Struktur Konten yang Disimpan

Setiap percakapan disimpan sebagai satu memory dengan konten terstruktur:

- `## TASK` — dari `task.md` (judul, status checklist)
- `## IMPLEMENTATION PLAN` — dari `implementation_plan.md` (rencana kerja)
- `## USER REQUESTS` — daftar permintaan user (dari transcript)
- `## KEY DECISIONS` — ringkasan keputusan model (dari transcript)
- `## FILES TOUCHED` — daftar file yang disentuh (dari tool_calls)

Metadata: `conversation_id`, `title`, `conversation_count`, `user_requests_count`, `files_touched_count`, `checksum`.

## 6. Keamanan & Privasi

- Namespace **terisolasi**: `antigravity_brain` (tidak tercampur dengan knowledge)
- Hanya **ringkasan terstruktur** yang disimpan — transcript mentah TIDAK masuk DB
- Embedding via Ollama lokal (tanpa cloud)
- Checksum md5 untuk deduplikasi & deteksi perubahan

## 7. Troubleshooting

| Masalah | Solusi |
|---------|--------|
| `memory_search` tidak menemukan | Pastikan timer aktif: `systemctl status sync-antigravity-brain.timer` |
| Data lama | Jalankan `--force` untuk re-sync |
| DB tidak bisa diakses | Cek `config/env/.env.core` (POSTGRES creds) |