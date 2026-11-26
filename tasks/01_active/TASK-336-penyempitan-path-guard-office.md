# TASK-336: Penyempitan Path Guard Office per-Pengguna (residu S1-3)

**Dibuat:** 2026-11-26
**Status:** ACTIVE
**Priority:** MEDIUM
**Assignee:** Cline (kode & verifikasi) + OWNER (keputusan kebijakan cakupan berkas per unit)
**Terkait:** TASK-333 (residu temuan S1-3), `servers/office/tools/path_guard.py`, `servers/capability_guard.py`, `docs/02-architecture/27-rbac-dan-ltm-runbook.md` §1

---

## 1. Latar belakang

Saat menutup S1-3 (capability office) ditemukan bahwa `servers/office/tools/path_guard.py`
mengizinkan seluruh prefix berikut untuk **semua** pemanggil:

| Prefix | Cakupan |
|---|---|
| `/home/aseps/MCP` | seluruh repo (termasuk `config/env/` dan `storage/`) |
| `/mnt/c/Users/aseps/OneDrive/PUU BANGDA` | arsip naskah dinas |
| `/mnt/c/Users/aseps/Downloads`, `/mnt/c/Users/aseps/Documents` | unduhan & dokumen pribadi |
| `/tmp` | berkas sementara |

Mitigasi yang **sudah** aktif: keempat tool baca (`read_docx`, `read_xlsx`, `extract_text_pdf`,
`compress_pdf`) di-gate capability `office_arsip_internal` (PUBLIC_RETAIL → 403), dan identitas
diresolusi server-side (S1-4/S1-11). Namun `STAF_UNIT` masih dapat membaca **seluruh** prefix,
termasuk milik unit lain.

## 2. Keadaan terbukti (26 November 2026)

- `ALLOWED_PATH_PREFIXES` bersifat global (konstanta modul) — tidak menerima parameter identitas.
- `is_safe_path(path_arg)` hanya memvalidasi absolut + prefix + penolakan path sistem.
- `servers/tests/test_rbac_ltm_plan.py` menguji peran × tool, **belum** menguji cakupan path per unit.

## 3. Rencana

1. **Kontrak**: tambahkan parameter konteks (`unit_code`, `functional_role`) pada
   `is_safe_path` / `validate_extension`, dengan default perilaku lama hanya bila
   `OFFICE_PATH_SCOPE_ENFORCE=0` (fail-open eksplisit untuk masa transisi).
2. **Peta cakupan**: berkas konfigurasi `config/office-path-scope.json`
   (mis. `STAF_UNIT` → prefix unit + folder bersama; `PIMPINAN_UNIT`/`SUPERADMIN` → lebih luas).
3. **Penegakan**: `enforce_capability` mengirim konteks pengguna ke tool; tool menolak
   path di luar cakupan dengan `403`/`PathScopeDenied` (tanpa membocorkan struktur direktori).
4. **Test regresi**: minimal 6 kasus (unit sendiri lolos, unit lain ditolak, `config/env/`
   selalu ditolak, `storage/` hanya baca laporan, path traversal, symlink keluar prefix).
5. **Dokumentasi**: runbook §1 + catatan operasional penambahan unit baru.

## 4. Kriteria selesai

| # | Kriteria | Ambang |
|---|---|---|
| T336-1 | Unit lain ditolak | `read_docx` lintas unit → 403 |
| T336-2 | Unit sendiri tetap berfungsi | 200 untuk berkas contoh unit |
| T336-3 | Rahasia tidak terjangkau | `config/env/*` & `storage/backups/*` selalu 403 |
| T336-4 | Traversal & symlink | 0 lolos dari 4 varian uji |
| T336-5 | Gate | `make gate` exit 0 |

## 5. Risiko & mitigasi

| Risiko | Mitigasi |
|---|---|
| Peta unit salah → tool sah gagal (403) | uji per peran sebelum aktifkan; `OFFICE_PATH_SCOPE_ENFORCE=0` untuk rollback instan |
| Path dinamis dari chat (nama berkas saja) | resolusi dilakukan di server, bukan menerima path mentah dari pengguna |
| Folder bersama antar-unit | daftar `shared_prefixes` terpisah, ditinjau OWNER |

## 6. Log

| Tanggal | Status | Oleh | Catatan |
|---|---|---|---|
| 2026-11-26 | ACTIVE | Cline | Task dibuat dari residu temuan S1-3 saat penutupan G0 (TASK-333); belum ada perubahan kode |
