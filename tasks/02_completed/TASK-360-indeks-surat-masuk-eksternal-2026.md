# TASK-360: Generator Indeks Surat Masuk Eksternal Hierarki Peraturan 2026

**Dibuat:** 2026-12-19
**Status:** COMPLETED
**Priority:** MEDIUM
**Assignee:** aseps / Antigravity
**Terkait:** `scripts/ops/generate_indeks_surat_masuk_eksternal.py`, `servers/ula/tools/korespondensi_pg.py`, `servers/ula/tools/supabase_client.py`

---

## 1. Latar

Diperlukan indeks surat masuk eksternal tahun 2026 yang dikelompokkan berdasarkan
hierarki peraturan perundang-undangan (UU, PP, Perpres, Permen, SE/SEB, SK, Lainnya)
dari PostgreSQL lokal (`:5433`) maupun Supabase Cloud, dengan keluaran Markdown
terisolasi di `storage/reports/`.

## 2. Yang Dikerjakan

- [x] Skrip generator `scripts/ops/generate_indeks_surat_masuk_eksternal.py` mendukung
      `--source pg`, `--source supabase`, dan `--source all` (deduplikasi berdasarkan
      `nomor_nd` / `no_surat`).
- [x] Normalisasi skema Supabase ke format standar (`surat_dari` → `dari`,
      `no_surat` → `nomor_nd`, `gdrive_url` → `link_berkas`, dll.) serta fallback
      `kode_klasifikasi` ke level hierarki.
- [x] Perbaikan escape `%` (`'%%surat masuk%%'`) pada pola `ILIKE` di
      `servers/ula/tools/korespondensi_pg.py` agar `psycopg2` tidak mengalami
      `IndexError: tuple index out of range`.
- [x] Generasi dan verifikasi ketiga berkas keluaran di `storage/reports/`
      (`indeks_surat_masuk_eksternal_2026.md`, `_supabase.md`, `_all.md`).
- [x] Validasi `ruff check` pada `generate_indeks_surat_masuk_eksternal.py` dan
      `korespondensi_pg.py` (lolos) serta 30 tes ULA/korespondensi (lolos).

## 3. Bukti (Terukur)

- `--source pg`: 50 surat (Level 1: 1, Level 2: 2, Level 3: 3, Level 4: 3, Level 5: 1, Level 6: 0, Level 7: 40)
- `--source supabase`: 50 surat (Level 1: 1, Level 2: 4, Level 3: 2, Level 4: 3, Level 5: 1, Level 6: 0, Level 7: 39)
- `--source all`: 52 surat unik setelah deduplikasi dari 100 record
- `ruff check scripts/ops/generate_indeks_surat_masuk_eksternal.py servers/ula/tools/korespondensi_pg.py`: `All checks passed!`
- `pytest tests/ -k "ula or korespondensi" --ignore=tests/test_jdih_kemendagri_sync.py`: `30 passed`
- `make gate`:
  - `secret-scan`: OK (0 temuan baru, 4 baseline lama)
  - `ruff`: OK
  - `mypy`: OK (6 berkas sumber)
  - `pytest` hub: **TERBLOKIR** oleh bug pra-eksisting di luar cakupan tugas pada
    `apps/satria-bot/src/handlers/ocr_handler.py:401` (`SyntaxError: expected 'except' or 'finally' block`).

## 4. Tindak Lanjut Opsional

- Perbaiki indentasi `try`/`except` pada `apps/satria-bot/src/handlers/ocr_handler.py:397-416`
  agar `make gate` kembali hijau penuh.
- Pertimbangkan menambahkan tool MCP baru di `servers/ula/tools/` untuk penyajian
  indeks secara dinamis tanpa berkas statik.
- Rapikan format kolom `posisi` dari Supabase (saat ini masih tampil sebagai string list `['Bagian PUU']`).

---

## Log Perubahan

- 2026-12-19 — Commit `872ac178`: implementasi awal generator & perbaikan `korespondensi_pg.py`.
- 2026-12-19 — Dukungan multi-sumber (`pg`, `supabase`, `all`), generasi & verifikasi 3 berkas Markdown di `storage/reports/`, pencatatan hasil `make gate`, serta pembuatan task ini.
- 2026-12-19 — Commit `b1b5485b`: promosi alur verifikasi silang, penggabungan semantik idempoten, anonimisasi nama SRIKANDI, dan ekspor DOCX/PDF A4 lanskap ke CLI `scripts/ops/rekap_korespondensi_puu.py`, unit test `tests/test_rekap_korespondensi_puu.py` (`5 passed`), serta skill `.agents/skills/rekap-korespondensi-puu/SKILL.md`.
