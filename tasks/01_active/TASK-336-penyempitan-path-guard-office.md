# TASK-336: Penyempitan Path Guard Office per-Pengguna (residu S1-3)

**Dibuat:** 2026-11-26
**Status:** ACTIVE (Observasi Log-Only 3–7 Hari — WP1 Python + Paritas Rust `mcp-rust-hub` + `config/office-path-scope.json` selesai `2026-12-30`; menunggu observasi sebelum flip `enforce: true`)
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

## 7. Usulan peta cakupan (menunggu keputusan OWNER)

Rancangan berkas `config/office-path-scope.json` (belum dibuat/diterapkan):

```json
{
  "version": 1,
  "enforce": false,
  "shared_prefixes": ["/home/aseps/MCP/docs", "/home/aseps/MCP/storage/shared"],
  "always_denied": [
    "/home/aseps/MCP/config/env",
    "/home/aseps/MCP/storage/backups",
    "/home/aseps/MCP/.git"
  ],
  "roles": {
    "STAF_UNIT": "unit:{unit_code}",
    "PIMPINAN_UNIT": "unit:*",
    "LOKET_ULA": "unit:*",
    "SUPERADMIN": "*"
  },
  "units": {
    "SETDITJEN": ["/home/aseps/MCP/workspace/setditjen"],
    "SUPD_II": ["/mnt/c/Users/aseps/OneDrive/PUU BANGDA"],
    "SUPD_III": []
  }
}
```

Rencana penerapan dua tahap (pola yang sama dengan RLS):
1. `enforce: false` → mode **log-only**: setiap path di luar cakupan dicatat
   (`office_path_scope_would_deny`) tetapi tetap dilayani, selama 3–7 hari.
2. Tinjau log → `enforce: true` → penolakan nyata (403) + test regresi 6 kasus.

**Yang saya butuhkan dari OWNER:**
- peta `units` → direktori (khususnya `SUPD_II`, `SUPD_III`, `SETDITJEN`),
- apakah `OneDrive/PUU BANGDA` dibagi semua unit atau hanya subdirektorat tertentu,
- apakah `Downloads`/`Documents` tetap diizinkan (sekarang ya) atau dicabut.

Tanpa jawaban itu, agen hanya menjalankan WP1 (fondasi log-only) dan tidak
mengaktifkan penolakan nyata agar tidak memutus tool yang sah.

### 7.1 Implementasi WP1 (26 November 2026)

| Berkas | Perubahan |
|---|---|
| `config/office-path-scope.json` | baru; `enforce: false`, `shared_prefixes: []`, `always_denied` 5 minimum, `units: {}` |
| `servers/office/path_scope.py` | baru; loader+cache mtime, `ContextVar` pemanggil, `check(path, ctx) → (allowed, reason)` |
| `servers/office/tools/path_guard.py` | delegasi ke `path_scope.check()`; signature `is_safe_path` tidak berubah |
| `servers/office/main.py` | konteks identitas dipasang per tool call (`/tools/call` dan `/messages`) lalu direset di `finally` |
| `servers/tests/test_office_path_scope.py` | baru; 26 test (unit sendiri/lintas unit, rahasia, traversal, symlink, log-only, rollback, fallback) |

Keputusan teknis WP1:

- `always_denied` bersifat wajib: `MANDATORY_DENIED` digabung di kode sehingga berkas
  konfigurasi tidak dapat melonggarkannya.
- Fail-safe: `enforce: true` **diabaikan** bila `units` masih kosong, mencegah seluruh
  tool tulis naskah terputus sebelum peta unit tersedia.
- Tanpa konteks identitas (runner stdio) perilaku legacy dipertahankan; batas luar dan
  `always_denied` tetap berlaku.
- Log hanya memuat basename, peran, unit, dan alasan — tanpa path penuh dan tanpa email.

## 8. Log

| Tanggal | Status | Oleh | Catatan |
|---|---|---|---|
| 2026-11-26 | ACTIVE | Cline | Task dibuat dari residu temuan S1-3 saat penutupan G0 (TASK-333); belum ada perubahan kode |
| 2026-11-26 | ACTIVE (WP1) | Cline | WP1 terpasang: `config/office-path-scope.json` (`enforce: false`), modul `path_scope`, delegasi `path_guard`, konteks identitas di `main.py`, 26 test baru; perilaku tool tetap (log-only). WP2 menunggu peta unit dari OWNER |
