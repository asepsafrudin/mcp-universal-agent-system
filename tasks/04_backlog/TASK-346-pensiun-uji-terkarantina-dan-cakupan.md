# TASK-346: Pensiun Uji Terkarantina & Penutupan Cakupan Modul Keamanan

**Dibuat:** 2026-12-03
**Status:** BACKLOG — menunggu go-ahead pemilik
**Priority:** MEDIUM (kesehatan test estate + integritas gate)
**Assignee:** TBD
**Terkait:** TASK-345 (Fase 5a/5b — sumber karantina & target gate baru), TASK-148 (perluasan typecheck), TASK-153 (CI self-validation)

---

## 1. Latar

TASK-345 Fase 5a menghentikan 40 modul uji yang gagal koleksi dengan **karantina eksplisit**
(`tests/legacy_quarantine.json` + `tests/conftest.py:collect_ignore`). Ini benar sebagai
tindakan darurat: `pytest --collect-only` turun dari 40 error → **0 error**, dan tiap
pengecualian punya alasan tertulis yang dijaga `servers/tests/test_legacy_quarantine.py`.

Namun karantina **bukan penyelesaian**. Tiga konsekuensi yang masih terbuka:

1. `make test` **belum** menjalankan `tests/` sama sekali; 40 modul itu hanya dieksekusi
   lewat `make test-legacy` yang **selalu exit 0** (non-blokir) → kegagalan tidak pernah
   memblokir apa pun.
2. Grup `namespace_collision` (8 berkas) sebenarnya **lulus** bila dijalankan sendiri dan
   sudah dipanggil `make sikerja-check`; masalahnya murni tabrakan nama paket top-level
   `core` dengan `core/` repo saat dikoleksi bersama.
3. `servers/capability_guard.py` adalah modul penjaga otorisasi, tetapi cakupannya baru
   **60%** (10 dari 25 statement tak tersentuh) — terendah di antara 4 modul yang diukur
   `make coverage` (dev_tasks 85%, security_primitives 78%, identity_rbac 74%).

## 2. Baseline terukur (3 Des 2026, verifikasi independen)

```
tests/legacy_quarantine.json
  monolith_retired      31 berkas  → `make test-legacy`: 0/31 lulus
  namespace_collision    8 berkas  → 8/8 lulus saat dijalankan sendiri
  optional_dependency    1 berkas  → test_paddle_ocr.py (paddleocr tidak terpasang)

make coverage (ambang 75%)  → total 80,32%
  servers/capability_guard.py    60%   ← target task ini
  servers/identity_rbac.py       74%
  servers/core/tools/dev_tasks.py 85%
  servers/security_primitives.py  78%
```

## 3. Rencana fase (TDD, diff < 300 baris per fase)

### Fase A — Bebaskan `namespace_collision` (8 berkas, paling murah & berdampak)
- **Masalah:** paket top-level `core` (dipakai tes sikerja) bertabrakan dengan direktori
  `core/` repo saat koleksi gabungan.
- **Opsi (pilih setelah investigasi):** (a) jadikan `tests/sikerja/` paket dengan
  `__init__.py` + import relatif; (b) isolasi `sys.path`/`rootdir` lewat `conftest.py`
  khusus; (c) pindahkan berkas ke `workspace/sikerja_kemendagri/tests/`.
- **Exit criteria:** 8 berkas keluar dari `legacy_quarantine.json`, ikut `make test`
  (atau `make sikerja-check` yang **blokir**), dan lulus dalam koleksi gabungan.

### Fase B — Pensiun `monolith_retired` (31 berkas)
- **Aturan per berkas (wajib, no bulk-delete):** klasifikasikan menjadi
  **Migrasi** (perilaku masih relevan → tulis ulang terhadap `servers.*`/`shared.*`)
  atau **Hapus** (fitur sudah tidak ada → hapus + catat alasan di tabel keputusan task).
- **Fokus prioritas:** `test_task166–171` (development tools: run_tests, dependency_install,
  build_lint, git_write, edit_file_patch) — perilakunya **kini sudah ada** di
  `servers/core/tools/dev_tasks.py` + `servers/tests/test_dev_tools.py`, jadi kandidat kuat
  "Hapus karena sudah tercakup", bukan migrasi buta.
- **Exit criteria:** grup `monolith_retired` **kosong**; tidak ada penurunan jumlah assertion
  di area yang sama (bandingkan dengan `servers/tests/test_dev_tools.py` 27→N tes).

### Fase C — Selesaikan `optional_dependency` (1 berkas)
- Putuskan: pasang `paddleocr` di `requirements-ci.txt` **atau** nyatakan
  `pytest.importorskip("paddleocr")` resmi di dalam berkas lalu keluarkan dari karantina.
- **Exit criteria:** tidak ada entri karantina untuk alasan "dependensi opsional".

### Fase D — Cakupan `capability_guard.py` 60% → ≥ 75%
- Tambah tes cabang **fail-closed** yang belum tersentuh: email kosong, literal template
  `{{...}}`, `resolve_unified_profile` melempar exception, profil `resolved_from != postgres`,
  role tanpa capability, dan fallback allowlist operator.
- **Exit criteria:** `make coverage` melaporkan `capability_guard.py ≥ 75%`; total tetap
  ≥ 75% (ambang tidak diturunkan).

### Fase E — Tutup lingkaran: `tests/` masuk gate
- Setelah A–C bersih: tambahkan `tests/` ke target `test` (bukan hanya `test-legacy`),
  dan turunkan `tests/legacy_quarantine.json` menjadi **kosong**; penjaga
  `test_legacy_quarantine.py` ditegakkan agar grup kosong wajib dihapus dari manifest.
- **Exit criteria:** `make test` mencakup `tests/`; `make gate` hijau; `collect_ignore`
  tidak lagi menyembunyikan berkas apa pun.

## 4. Acceptance Criteria

- [ ] (Wajib) Setiap berkas karantina punya keputusan tertulis: **Migrasi** atau **Hapus** (tabel di §6), bukan bulk-delete.
- [ ] (Wajib) `pytest shared/tests servers tests --collect-only` tetap **0 error** di setiap fase.
- [ ] (Wajib) Penghapusan berkas uji hanya setelah perilakunya terbukti tercakup tes modular lain (bukti: nama tes pengganti).
- [ ] (Wajib) `tests/legacy_quarantine.json` mengecil monoton; setiap entri yang dihapus disertai alasan di Log Perubahan.
- [ ] (Wajib) `make coverage` tidak menurunkan ambang; `capability_guard.py ≥ 75%`.
- [ ] (Wajib) `make lint`, `make test`, `make contract-check`, `make tasks-check` hijau; bukti ditempel di Log Perubahan.
- [ ] (Wajib) Tidak ada `sudo`, tidak ada operasi Git destruktif, laporan ke `storage/reports/`.

## 5. Subtasks

- [ ] 346-A: Investigasi & bebaskan 8 berkas `namespace_collision` (Fase A)
- [ ] 346-B: Klasifikasi 31 berkas `monolith_retired` → tabel keputusan (Fase B, langkah 1)
- [ ] 346-C: Eksekusi keputusan Migrasi/Hapus 31 berkas (Fase B, langkah 2)
- [ ] 346-D: Selesaikan `test_paddle_ocr.py` via `importorskip` atau dependensi CI (Fase C)
- [ ] 346-E: Tes cabang fail-closed `capability_guard` → ≥ 75% (Fase D)
- [ ] 346-F: Masukkan `tests/` ke `make test` + kosongkan manifest karantina (Fase E)

## 6. Tabel keputusan (diisi saat eksekusi Fase B)

| Berkas | Kelompok | Keputusan | Pengganti / Alasan |
|---|---|---|---|
| `test_task166_development_tools.py` | monolith_retired | _TBD_ | kandidat **Hapus** (tercakup `test_dev_tools.py`) |
| `test_task167_run_tests.py` | monolith_retired | _TBD_ | kandidat **Hapus** (`run_tests` modular) |
| `test_task168_dependency_install.py` | monolith_retired | _TBD_ | tidak ada padanan modular → **Hapus** |
| `test_task169_build_lint.py` | monolith_retired | _TBD_ | kandidat **Hapus** (`run_lint` modular) |
| `test_task170_git_write.py` | monolith_retired | _TBD_ | kandidat **Hapus** (`git_commit` modular) |
| `test_task171_edit_file_patch.py` | monolith_retired | _TBD_ | kandidat **Hapus** (`apply_patch` modular) |
| … 25 berkas lain | monolith_retired | _TBD_ | klasifikasi per berkas |

## 7. Dependensi

- Depends on: **TASK-345** (karantina, target `test-legacy`/`coverage` sudah tersedia).
- Blocks: rencana memasukkan `tests/` ke gate utama.
- Terkait: **TASK-148** (perluasan `TYPECHECK_FILES` — modul yang sama-sama menyentuh `servers/`), **TASK-153** (CI belum pernah dieksekusi).

## 8. Risiko & mitigasi

| Risiko | Mitigasi |
|---|---|
| Menghapus tes yang ternyata satu-satunya penjaga regresi | Wajib tunjuk tes pengganti per berkas; jalankan tes pengganti sebelum menghapus |
| Tabrakan `core` diselesaikan dengan menambah `sys.path` hack baru | Utamakan struktur paket (`__init__.py` + import relatif) atau pindah ke `workspace/` |
| Coverage dinaikkan dengan tes dangkal (assert trivial) | Fokus cabang fail-closed yang benar-benar mengubah keputusan otorisasi |
| Kebocoran state lintas tes (pelajaran TASK-345 §8c) | Fixture wajib memulihkan global; tambah tes anti-snapshot bila mem-patch konstanta modul |

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-12-03 | BACKLOG | Cline | Task dibuat dari sisa utang TASK-345 §8b; baseline 40 berkas terkarantina + capability_guard 60% terukur |

