# STATUS REPORT — TASK-156

## Current Status: BACKLOG (diparkir 2026-12-21)

> ℹ️ Header distandarkan oleh Supervisor Agent agar terparsing `task-manager.py`. Status deklaratif task file = BACKLOG; isi laporan menunjukkan implementasi inti selesai (menunggu review/aktivasi) — reklasifikasi diusulkan via TASK-177.

**Dilaporkan:** 2026-10-05 (Cline IDE Agent)
**Status:** IMPLEMENTASI INTI SELESAI (menunggu review/aktivasi sesi)
**Epic:** `tasks/04_backlog/TASK-156-satria-session-persistence-preferensi.md`

## Ringkasan Perubahan

### 1. `core/mcp-unified/integrations/whatsapp/session_manager.py`

- TTL default `cleanup_expired_sessions`: `3600` → `SESSION_TTL_SECONDS` (env `SATRIA_SESSION_TTL_SECONDS`, default `604800` = 7 hari). Legacy tetap bisa via env `=3600`. Pemanggil eksisting: tidak ada (aman).
- DB path dapat dioverride via `SATRIA_SESSION_DB_PATH` (isolasi test).
- Tabel baru `user_preferences (phone_number, pref_key, PK)` + indeks — `CREATE TABLE IF NOT EXISTS`, kompatibel DB lama.
- API baru: `set_user_preference` (upsert + validasi kunci alfanumerik ≤64, nilai ≤500 char),
  `get_user_preference`, `get_user_preferences`, `delete_user_preference`.
- `clear_session(phone, keep_preferences=True)`: reset turn history **tanpa** menghapus preferensi (default); `keep_preferences=False` untuk reset total.
- `forget_user_data(phone)`: hapus seluruh data pengguna (sesi + turns + preferensi) — dasar right-to-erasure TASK-163.

### 2. `core/mcp-unified/integrations/whatsapp/legal_madya_handler.py`

- `_handle_preference_command(cleaned_text, clean_phone)` (156-D): perintah natural-language
  ("ingat saya suka format tabel", "ingat gaya bahasa formal", "lupakan preferensi saya").
  Hook di `_process_message_internal` setelah record user turn, sebelum mode lampiran.
- `format_user_preferences_for_prompt(prefs)` (156-C): blok system prompt; diinjeksi di `_call_openai_engine` best-effort (try/except, non-blocking).

### 3. `tests/test_satria_session_persistence.py` (baru)

8 test, **8/8 lulus**: TTL default, persist across restart (instans baru), CRUD preferensi,
validasi, clear-keep-prefs, clear-total, forget-erasure, cleanup TTL.

## Validasi

- Syntax AST OK (kedua file).
- Smoke run natural-language: ingat/lupa/tak-dikenal/non-perintah semua benar.
- `tests/test_multi_turn_and_observability.py`: 2/3 lulus; `test_end_to_end_multi_turn_flow` **GAGAL PRE-EXISTING**
  (terbukti gagal juga pada kode tanpa perubahan via `git stash`).

## Belum Dilakukan (aktivasi sesi berikutnya)

- Verifikasi kirim pesan nyata via WhatsApp ("ingat saya suka format tabel" → jawaban berikutnya berformat tabel).
- Penambahan env `SATRIA_SESSION_TTL_SECONDS` ke `config/env/.env.example` bila diputuskan (perlu backup + verifikasi sesuai aturan kredensial — env ini non-secret).
- Sinkron `tasks/tasks_manifest.json` (ranah Supervisor Agent).
