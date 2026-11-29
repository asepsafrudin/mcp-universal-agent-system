# Agent DB Access Notes

Dokumen ini menjelaskan cara kerja akses database untuk agent IDE, OpenHands, dan MCP tools di repo ini.

## Ringkasan

- Knowledge dan state korespondensi memakai PostgreSQL lokal.
- Koneksi yang dipakai untuk `korespondensi-server` ada di database `mcp_knowledge`.
- Konfigurasi environment harus lengkap, termasuk `PG_PASSWORD` dan `DATABASE_URL`, agar agent tidak salah fallback ke default kosong.
- OpenHands sandbox bisa berjalan terisolasi, jadi agent harus selalu memverifikasi env runtime sebelum asumsi koneksi database.

## Environment Penting

Untuk `korespondensi-server`:

- `PG_HOST=localhost`
- `PG_PORT=5433`
- `PG_DATABASE=mcp_knowledge`
- `PG_USER=mcp_user`
- `PG_PASSWORD=<db_password>`
- `DATABASE_URL=postgresql://mcp_user:<db_password>@localhost:5433/mcp_knowledge`

Catatan runtime:
- `korespondensi-server/src/server.py` sekarang memuat `.env` dari root project dan `mcp-unified/.env` sebelum fallback ke env lokal
- ini membantu agent / service yang berjalan dengan working directory berbeda tetap memakai credential yang sama

## Titik Konfigurasi

- Cursor MCP config: `.cursor/mcp.json`
- Web server DB helper: `korespondensi-server/src/database.py`
- Knowledge config: `mcp-unified/knowledge/config.py`
- OpenHands prompt rules: `mcp-unified/plugins/openhands/prompt_templates.py`

## Peran (Role) PostgreSQL — Inventaris & Aturan

| Role | Kegunaan | Atribut penting | Kredensial |
|---|---|---|---|
| `mcp_user` | **Aplikasi** (MCP servers, korespondensi, knowledge) | `LOGIN`, **`bypassrls = false`** (tunduk RLS) | `config/env/.env.core` |
| `satria_bot` | Pemilik skema `whatsapp_bot` (data bot WhatsApp) | `LOGIN`, bukan superuser | `config/env/.env.whatsapp-bot`, `.env.memory-bot` |
| `mcp_backup` | **Khusus `pg_dump`** job `mcp-db-backup` | `LOGIN`, **`bypassrls = true`** | `config/env/.env.backup` (600, gitignored) |
| `postgres` | Superuser lokal (maintenance manual) | `SUPERUSER` | tidak disimpan di repo |

**Aturan keras:**
1. **Jangan** memberi `BYPASSRLS` ke `mcp_user` — itu melumpuhkan RLS untuk seluruh aplikasi.
2. RLS `FORCE` (TASK-334/336) membuat **pemilik tabel pun** tunduk RLS, sehingga dump
   harus memakai role ber-`BYPASSRLS` (`mcp_backup`), bukan sekadar pemilik tabel.
3. `pg_dump` juga memerlukan `USAGE` pada **semua** skema yang ada; skema milik role lain
   (mis. `whatsapp_bot`) wajib diberi `GRANT USAGE/SELECT` oleh pemiliknya.
4. Grant default sudah disiapkan (`ALTER DEFAULT PRIVILEGES`) agar tabel baru pada skema
   yang di-grant otomatis terbaca role backup.
5. Perbaikan/pembuatan role backup bersifat **root-only** dan idempoten:
   `sudo bash scripts/ops/apply_backup_rls_fix.sh`
   (membuat role, grant, menulis `.env.backup`, memasang drop-in systemd, dan memverifikasi
   `pg_dump`). Bukti terakhir: 29 Nov 2026 — `pg_dump` 53,1 MB, unit `status=0/SUCCESS`.


- Jangan asumsikan `localhost` di dalam sandbox adalah host machine.
- Jika agent berada di container/sandbox terpisah, cek apakah DB bisa dijangkau dari environment itu.
- Jika perlu debugging, mulai dari:
  - `echo $DATABASE_URL`
  - `env | grep -E '^(PG|POSTGRES|DATABASE_URL)'`
  - uji koneksi DB dari proses yang sama dengan agent
