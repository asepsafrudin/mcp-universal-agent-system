# TASK-235: Normalisasi 16 Residual Baseline Relasional UU 23/2014 (Flag `kosong`, D/3–D/4, Order-Only)

**Dibuat:** 2026-10-20
**Status:** BACKLOG
**Priority:** HIGH
**Assignee:** TBD
**Inisiatif:** Evaluasi UU 23/2014 — Integritas Baseline Relasional (Lanjutan TASK-233)
**Terkait:** [TASK-233](../02_completed/TASK-233-sinkronisasi-baseline-relasional-lampiran-uu23.md), [TASK-230](../02_completed/TASK-230-rekonstruksi-pengelolaan-hutan-08-094-baseline-bb.md), [TASK-231](../02_completed/TASK-231-rekonstruksi-matriks-ee-perindustrian-dan-catatan-dd.md), [TASK-205](../02_completed/TASK-205-audit-konformansi-atomik-lampiran-uu23.md)

**Target Komponen:**
- Baseline kanonik: `storage/reports/matriks_komparasi_lampiran_uu23.json`
- Tabel relasional: `uu23_lampiran_kewenangan`, `uu23_lampiran_kewenangan_butir`
- Loader TASK-233: `scripts/sync_uu23_relational_baseline.py`
- Loader baru (usulan): `scripts/sync_uu23_residual_baseline.py`
- Drift test: `tests/uu23_relational_parity_test.py`
- Inventaris residual: `storage/reports/task-235_inventory.json` / `.md`

---

## 1. Latar Belakang

TASK-233 menyinkronkan **9 atom target** dan menutup drift pasca-TASK-230/231. Audit independen
2026-10-20 menemukan **16 atom residual unik** di luar 9 atom tersebut:

- **8 flag `kosong` basi `True`** (DB berisi butir, tetapi flag menyatakan kosong).
- **2 flag `kosong` `False` dengan teks hilang** (D/4 provinsi & kabupaten/kota).
- **2 placeholder `---`** di JSON (D/3 pusat & provinsi) vs string kosong di DB.
- **1 penumpukan 3 kolom** di `teks_umum` pusat (D/4 pusat).
- **3 order-only** (O/1, Y/2, FF/3): multiset butir sama, hanya urutan berbeda — bukan data loss.

Dampak: audit `audit_atom_lampiran_uu23.py --phase 3` melaporkan **10 presence mismatch**;
paritas penuh 492 atom baru **484/492**. Gate paritas TASK-233 hanya mengizinkan 5 residual
representasi D/3–D/4 sebagai whitelist. TASK-235 menutup seluruh residual agar paritas 492/492
tanpa whitelist dan flag `kosong` konsisten 100%.

## 2. Inventaris 16 Atom Residual (read-only, 2026-10-20)

| # | Atom | ID DB | Kategori | Kondisi JSON | Kondisi DB | Target |
| ---: | :--- | ---: | :--- | :--- | :--- | :--- |
| 1 | `BB/sub_1/pemerintah_pusat` | 427 | flag basi | 5 butir | `kosong=True`, 5 butir | `kosong=False` |
| 2 | `BB/sub_4/daerah_provinsi` | 437 | flag basi | 2 butir | `kosong=True`, 2 butir | `kosong=False` |
| 3 | `L/sub_1/pemerintah_pusat` | 211 | flag basi | 4 butir | `kosong=True`, 4 butir | `kosong=False` |
| 4 | `L/sub_2/pemerintah_pusat` | 214 | flag basi | 2 butir | `kosong=True`, 2 butir | `kosong=False` |
| 5 | `R/sub_2/pemerintah_pusat` | 289 | flag basi | 3 butir | `kosong=True`, 3 butir | `kosong=False` |
| 6 | `U/sub_2/pemerintah_pusat` | 322 | flag basi | 1 butir | `kosong=True`, 1 butir | `kosong=False` |
| 7 | `Y/sub_5/pemerintah_pusat` | 385 | flag basi | 3 butir | `kosong=True`, 3 butir | `kosong=False` |
| 8 | `Y/sub_7/pemerintah_pusat` | 391 | flag basi | 3 butir | `kosong=True`, 3 butir | `kosong=False` |
| 9 | `D/sub_4/daerah_provinsi` | 74 | teks hilang | `Penyelenggaraan PSU permukiman.` | `''`, `kosong=False` | isi teks, `kosong=False` |
| 10 | `D/sub_4/daerah_kabupaten_kota` | 75 | teks hilang | `Penyelenggaraan PSU perumahan.` | `''`, `kosong=False` | isi teks, `kosong=False` |
| 11 | `D/sub_4/pemerintah_pusat` | 73 | kolom tertumpuk | `Penyelenggaraan PSU di lingkungan hunian dan kawasan permukiman.` | 3 kolom digabung dalam satu `teks_umum` | pisahkan per tingkat |
| 12 | `D/sub_3/pemerintah_pusat` | 70 | placeholder | `---` | `''`, `kosong=True` | sesuai D1 |
| 13 | `D/sub_3/daerah_provinsi` | 71 | placeholder | `---` | `''`, `kosong=True` | sesuai D1 |
| 14 | `O/sub_1/daerah_kabupaten_kota` | 243 | order-only | 10 butir | 10 butir, urutan beda | NO_OP |
| 15 | `Y/sub_2/daerah_kabupaten_kota` | 378 | order-only | 6 butir | 6 butir, urutan beda | NO_OP |
| 16 | `FF/sub_3/daerah_kabupaten_kota` | 492 | order-only | 9 butir | 9 butir, urutan beda | NO_OP |

**Teks D/4 pusat saat ini di DB:**
`Penyelenggaraan PSU di lingkungan hunian dan kawasan permukiman. Penyelenggaraan PSU permukiman. Penyelenggaraan PSU perumahan.`

Target pemisahan:
- pusat → `Penyelenggaraan PSU di lingkungan hunian dan kawasan permukiman.`
- provinsi → `Penyelenggaraan PSU permukiman.`
- kab/kota → `Penyelenggaraan PSU perumahan.`

## 3. Tujuan

1. Menormalkan 10 flag `kosong` agar konsisten dengan isi (`kosong == teks_umum kosong AND n_butir == 0`).
2. Memisahkan teks D/4 ke tingkat yang benar dan mengisi D/4 provinsi/kabupaten.
3. Menyelesaikan representasi placeholder `---` D/3 sesuai keputusan owner.
4. Membuktikan 3 atom order-only aman (NO_OP) dan menghapus whitelist residual dari test.
5. Menjadikan paritas penuh **492/492** dan audit presence mismatch **0**.

## 4. Ruang Lingkup

**Termasuk:**
- 16 atom pada tabel §2; 10 flag, 5 konten/representasi, 3 NO_OP.
- Loader/patcher baru `scripts/sync_uu23_residual_baseline.py` (dry-run default, backup, `--apply`, idempoten).
- Update `tests/uu23_relational_parity_test.py`: hapus whitelist, tambah uji konsistensi `kosong` 492 atom.
- Audit ulang `audit_atom_lampiran_uu23.py --phase 3` dan `audit_uu23_lampiran.py`.
- Dokumentasi pipeline + status report + gate repo.

**Di luar lingkup:**
- 9 atom TASK-233 (sudah selesai; jangan diubah).
- Perubahan master sarmak, vector store, atau skema tabel.
- Normalisasi teks/butir di luar 16 atom.
- Re-ingest penuh 492 atom bila patch bertarget cukup.

## 5. Gate 0 — Keputusan Owner

| Kode | Keputusan | Opsi | Rekomendasi |
| :--- | :--- | :--- | :--- |
| D1 | Placeholder `---` D/3 | A) Normalisasi JSON `---` → `''` (placeholder = kosong); B) salin `---` ke DB; C) whitelist di test | **A** |
| D2 | D/4 pusat kolom tertumpuk | A) Pisahkan DB per tingkat sesuai JSON; B) kolaps JSON ke DB | **A** |
| D3 | Flag `kosong` | A) Hitung ulang untuk 492 atom, tulis hanya 10 mismatch; B) perbaiki hanya 8 `True` | **A** |
| D4 | Order-only O/Y/FF | A) NO_OP, tanpa mutasi; B) paksa urutan DB mengikuti JSON | **A** |
| D5 | Token | `SETUJU TASK-235 <token>`; catat token + sha256 di apply manifest, status, laporan | — |

Jika token belum ada: **BERHENTI setelah Fase 0**, jangan menulis DB/JSON.

## 6. Rencana Kerja Bertahap

### Fase 0 — Verifikasi & manifest (read-only)
- [ ] 0.1 Reproduksi 16 atom dari `task-235_inventory.json`; cocokkan ID, kategori, nilai JSON/DB.
- [ ] 0.2 Susun manifest per-record: `atom`, `field`, `nilai lama → baru`, `alasan`, `kategori`.
- [ ] 0.3 Tetapkan disposisi setiap atom: `APPLY`, `NO_OP`, atau `PERLU_DECISION_OWNER`.
- [ ] 0.4 Konfirmasi formula `kosong = (teks_umum kosong AND n_butir == 0)`.
- **Gate 0:** 16/16 berdisposisi; manifest lengkap; D1–D5 + token; nol mutasi.

### Fase 1 — Loader residual (dry-run)
- [ ] 1.1 Buat `scripts/sync_uu23_residual_baseline.py` (dry-run default, `--apply`, `--backup`).
- [ ] 1.2 Dry-run: 10 flag, 5 konten/representasi, 3 NO_OP; 0 atom lain.
- [ ] 1.3 Backup baris terdampak + manifest sha256.
- [ ] 1.4 Uji jalur negatif: atom tidak ketemu, ID ganda, target di luar 16, nilai tak terduga → gagal sebelum tulis.
- **Gate 1:** diff terbatas 16 atom; 0 tulis; backup terbaca.

### Fase 2 — Apply & rekonsiliasi
- [ ] 2.1 `--apply` setelah token owner.
- [ ] 2.2 Verifikasi 10/10 flag konsisten; D/4 terpisah benar; D/3 sesuai D1; 3 NO_OP tidak berubah.
- [ ] 2.3 Verifikasi count **32/164/492/579** tetap; 0 butir berubah; 0 atom lain berubah (hash before/after).
- [ ] 2.4 Jalankan ulang dry-run → **0 pending** (idempoten).
- [ ] 2.5 Audit presence mismatch → **0**; gate fase 2 audit LULUS.
- **Gate 2:** 16/16 sesuai disposisi; paritas 492/492; idempoten; audit presence 0.

### Fase 3 — Gate drift & dokumentasi
- [ ] 3.1 Hapus `SECONDARY_RESIDUALS` dari test; paritas 492 atom harus 0 diff (order-insensitive).
- [ ] 3.2 Tambah test konsistensi `kosong` untuk seluruh 492 atom.
- [ ] 3.3 Perbarui dokumentasi pipeline + residual (hapus/tutup daftar residual).
- [ ] 3.4 Laporan + status report + manifest task.
- **Gate 3:** test menggigit saat drift/flag disimpangkan; `make gate` hijau; dokumentasi tertaut.

## 7. Acceptance Criteria

- [ ] 16/16 atom berdisposisi: 8 flag `True→False`, 2 teks D/4 diisi, 1 D/4 dipisah, 2 D/3 sesuai D1, 3 NO_OP.
- [ ] `kosong` konsisten untuk **492/492** atom (`kosong == (teks_umum kosong AND n_butir == 0)`).
- [ ] Paritas isi **492/492** atom (order-insensitive), tanpa whitelist residual.
- [ ] Audit presence mismatch **0** (dari 10).
- [ ] Count tetap **32/164/492/579**; **0 butir** berubah; 0 atom lain berubah (hash before/after).
- [ ] Dry-run kedua = **0 perubahan**.
- [ ] Backup + manifest sha256 + token owner tercatat.
- [ ] `make test-uu23-parity` dan `make gate` hijau.

## 8. Subtasks

- [ ] TASK-235-A: Reproduksi inventaris + manifest per-record + D1–D5.
- [ ] TASK-235-B: Loader residual dry-run + backup + uji jalur negatif.
- [ ] TASK-235-C: Apply + rekonsiliasi 16 atom + idempotensi.
- [ ] TASK-235-D: Hapus whitelist + test `kosong` 492 atom.
- [ ] TASK-235-E: Dokumentasi + status + gate repo.

## 9. Dependensi

- Depends on: TASK-233 (selesai — 9 atom target tersinkron, residual terinventaris).
- Terkait: TASK-230/231 (sumber teks D/4/BB), TASK-205/207 (audit & metrik).
- Blocks: paritas baseline 492/492 tanpa pengecualian.

## 10. Risiko & Mitigasi

| Risiko | Mitigasi |
| :--- | :--- |
| Mutasi JSON untuk placeholder D/3 | Backup JSON + D1 eksplisit; default read-only |
| Salah atribusi teks D/4 | Bandingkan dengan JSON kanonik + sumber; manifest per-record |
| Flag `kosong` salah formula | Definisikan formula di Fase 0; uji 492 atom |
| Order-only dianggap drift | Bandingkan multiset, bukan urutan; NO_OP |
| Loader menyentuh atom lain | Target whitelist 16; hash before/after; dry-run diff |
| Gate lama masih punya whitelist | Hapus whitelist di Fase 3; test harus gagal pada drift baru |
| Mutasi tanpa persetujuan | Fase 0–1 read-only; Fase 2 hanya dengan token |

## 11. Catatan

- Gunakan `/home/aseps/MCP/.venv/bin/python`; tanpa `sudo`.
- JSON kanonik `storage/reports/matriks_komparasi_lampiran_uu23.json` hanya boleh diubah bila D1 memilih A.
- Backup wajib: JSON (bila diubah), baris kewenangan/butir 16 atom.
- Jangan mengulang TASK-233; 9 atom target harus tetap identik.
- Inventaris read-only: `storage/reports/task-235_inventory.json` / `.md`.
- Prompt sesi: `workspace/evaluasi-uu23-2014/docs/prompt-sesi-235-normalisasi-residual-relasional.md`.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-20 | BACKLOG | Command Code Agent | Task dibuat dari verifikasi independen TASK-233: 16 atom residual (10 flag, 5 konten/representasi, 3 order-only). Belum ada mutasi. |
