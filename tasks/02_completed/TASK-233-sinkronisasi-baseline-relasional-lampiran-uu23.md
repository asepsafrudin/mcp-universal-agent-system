# TASK-233: Sinkronisasi Baseline Relasional 9 Atom Lampiran UU 23/2014 (BB_sub_2, EE_sub_1..3)

**Dibuat:** 2026-10-19  
**Status:** COMPLETED  
**Priority:** HIGH  
**Assignee:** Antigravity Agent  
**Inisiatif:** Evaluasi UU 23/2014 — Integritas Baseline Relasional  
**Terkait:** [TASK-230](../02_completed/TASK-230-rekonstruksi-pengelolaan-hutan-08-094-baseline-bb.md), [TASK-231](../02_completed/TASK-231-rekonstruksi-matriks-ee-perindustrian-dan-catatan-dd.md), [TASK-205](../02_completed/TASK-205-audit-konformansi-atomik-lampiran-uu23.md), [TASK-207](../02_completed/TASK-207-redefinisi-metrik-gerbang-konformansi.md)

**Target Komponen:**
- Baseline kanonik: `storage/reports/matriks_komparasi_lampiran_uu23.json`
- Tabel relasional: `uu23_lampiran_kewenangan`, `uu23_lampiran_kewenangan_butir`
- Regenerasi JSON: `scripts/build_matriks_komparasi_uu23.py` (arah DB → JSON)
- Loader baru (usulan): `scripts/sync_uu23_relational_baseline.py`

---

## 1. Latar Belakang

TASK-230 dan TASK-231 memperbaiki baseline Lampiran UU 23/2014 langsung pada
`storage/reports/matriks_komparasi_lampiran_uu23.json`:

- `BB_sub_2` (Kehutanan / Pengelolaan Hutan) — rekonstruksi lintas halaman PDF Sulsel & UU 430–432.
- `EE_sub_1..3` (Perindustrian) — rekonstruksi 10 baris dari PDF Sulsel 106–117 dan perbaikan baseline baris 1–3.

Perbaikan itu belum merambat ke tabel relasional PostgreSQL. Audit read-only 2026-10-19
menemukan **9 atom** berbeda antara JSON (kanonik, sudah diperbaiki) dan
`uu23_lampiran_kewenangan` (belum diperbarui):

| Bidang | Sub | Tingkat | Butir JSON | Butir DB | Catatan |
| :--- | ---: | :--- | ---: | ---: | :--- |
| BB | 2 | pemerintah_pusat | 7 | 6 | kurang 1 butir |
| BB | 2 | daerah_provinsi | 8 | 3 | kurang 5 butir |
| EE | 1 | pemerintah_pusat | 1 | 0 | `teks_umum` lama terisi, butir 0 |
| EE | 1 | daerah_provinsi | 1 | 0 | kurang 1 butir |
| EE | 1 | daerah_kabupaten_kota | 1 | 0 | kurang 1 butir |
| EE | 2 | pemerintah_pusat | 4 | 2 | kurang 2 butir |
| EE | 3 | pemerintah_pusat | 1 | 0 | `teks_umum` lama terisi, butir 0 |
| EE | 3 | daerah_provinsi | 1 | 0 | kurang 1 butir |
| EE | 3 | daerah_kabupaten_kota | 1 | 0 | kurang 1 butir |

Jumlah baris tetap **492 kewenangan / 164 sub-urusan / 32 bidang**, sehingga gate
"baseline PG 492 terjaga" yang hanya memeriksa count **tidak mendeteksi drift isi ini**.
Total butir saat ini 565; estimasi setelah sinkronisasi **579** (+14).

## 2. Tujuan

1. Menjadikan tabel relasional konsisten dengan baseline JSON yang sudah diperbaiki.
2. Menyediakan loader deterministik JSON → DB dengan dry-run default, backup, `--apply`, dan idempotensi.
3. Menambahkan drift-test paritas isi (bukan hanya count) agar kasus ini tidak terulang.
4. Memastikan tidak ada atom lain berubah dan tidak ada teks lama hilang tanpa jejak.

## 3. Ruang Lingkup

**Termasuk:**
- 9 atom bermasalah (`BB_sub_2`, `EE_sub_1..3`) beserta butirnya.
- Script loader/patcher + mode dry-run + backup + `--apply`.
- Rekonsiliasi before/after: 492/164/32 tetap; total butir 565 → 579; hash atom lain tidak berubah.
- Drift-test paritas JSON ↔ DB dan integrasinya ke gate repo.
- Dokumentasi route pipeline di `docs/` dan status report.

**Di luar lingkup:**
- Perubahan pada `matriks_komparasi_lampiran_uu23.json`, master sarmak, atau vector store.
- Re-ingest penuh 492 atom bila patching bertarget sudah cukup.
- Perubahan skema tabel relasional.
- `load_uu23_to_postgres.py` (membaca JSON lain dan memakai `TRUNCATE`) — **jangan dipakai**.

## 4. Rencana Kerja Bertahap

### Fase 0 — Inventaris & paket keputusan (read-only)
- [x] 0.1 Verifikasi ulang 9 atom dan butirnya terhadap JSON kanonik (hash per atom).
- [x] 0.2 Petakan `id` DB → `bidang.kode`/`sub_urusan.nomor`/`lingkup_kewenangan` tanpa mengandalkan asumsi urutan.
- [x] 0.3 Susun manifest per-record: `atom`, `teks_umum lama → baru`, daftar butir `huruf/teks lama → baru`, alasan (TASK-230/231).
- [x] 0.4 Tentukan keputusan D1: patch 9 atom saja (rekomendasi) vs sinkronisasi penuh 492 atom.
- **Gate 0:** 9/9 atom terpetakan; manifest lengkap; nol mutasi DB.

### Fase 1 — Loader & dry-run
- [x] 1.1 Buat `scripts/sync_uu23_relational_baseline.py` (dry-run default).
- [x] 1.2 Dry-run menghasilkan diff 9 atom, 0 atom lain, estimasi +14 butir.
- [x] 1.3 Backup `.bak`/snapshot baris terdampak + manifest sha256.
- [x] 1.4 Uji jalur negatif: sumber tidak ada, atom tidak ketemu, butir duplikat → gagal sebelum tulis.
- **Gate 1:** diff terbatas 9 atom; 0 tulis; backup terbaca.

### Fase 2 — Apply & rekonsiliasi
- [x] 2.1 `--apply` setelah persetujuan owner dan token tercatat.
- [x] 2.2 Verifikasi 9/9 atom sama dengan JSON (teks_umum, jumlah butir, isi butir).
- [x] 2.3 Verifikasi 492/164/32 tetap; total butir **579**; atom lain 0 berubah (hash before/after).
- [x] 2.4 Jalankan ulang dry-run → **0 perubahan** (idempoten).
- [x] 2.5 Audit `--strict` / audit atom P1=0.
- **Gate 2:** paritas 9/9; 0 regresi atom lain; idempoten; audit hijau.

### Fase 3 — Gate drift & dokumentasi
- [x] 3.1 Tambah test paritas `JSON ↔ DB`: 9 atom target exact + guard 492 atom dengan whitelist 5 residual representasi D/3–D/4 (butir dibandingkan sebagai multiset).
- [x] 3.2 Daftarkan test ke gate repo (`make gate`/`make tasks-check` sesuai konvensi).
- [x] 3.3 Dokumentasikan route pipeline (JSON kanonik → loader → tabel relasional) di `docs/`.
- [x] 3.4 Laporan + status report + manifest task.
- **Gate 3:** test drift menggigit saat drift disuntikkan; gate repo hijau; dokumentasi tertaut.

## 5. Acceptance Criteria

- [x] 9/9 atom (`BB_sub_2`, `EE_sub_1..3`) identik dengan baseline JSON pada `teks_umum`, jumlah butir, dan teks butir.
- [x] `uu23_lampiran_bidang` 32, `uu23_lampiran_sub_urusan` 164, `uu23_lampiran_kewenangan` 492 tetap.
- [x] `uu23_lampiran_kewenangan_butir` **579** (dari 565), dengan +14 butir terdistribusi tepat pada 9 atom.
- [x] 0 atom lain berubah oleh loader — loader hanya menargetkan 9 atom; 8 residual pra-eksisting tetap dan terdaftar di §10.
- [x] Dry-run kedua = 0 perubahan (idempoten).
- [x] Drift-test paritas isi tersedia dan gagal bila satu atom disimpangkan.
- [x] Backup + manifest sha256 + persetujuan owner sebelum `--apply`.
- [x] `make tasks-check` dan `make lint` hijau.

## 6. Subtasks

- [x] TASK-233-A: Inventaris 9 atom + manifest per-record.
- [x] TASK-233-B: Loader dry-run + backup + uji jalur negatif.
- [x] TASK-233-C: Apply + rekonsiliasi 492/164/32 + 579 butir.
- [x] TASK-233-D: Drift-test paritas + integrasi gate.
- [x] TASK-233-E: Dokumentasi route + status report + gate repo.

## 7. Dependensi

- Depends on: TASK-230 & TASK-231 (selesai — baseline JSON sudah diperbaiki).
- Terkait: TASK-205/TASK-207 (semantik atom & metrik), TASK-220 (kualitas data lampiran).
- Blocks: kepercayaan baseline untuk audit konformansi berikutnya.

## 8. Risiko & Mitigasi

| Risiko | Mitigasi |
| :--- | :--- |
| Salah arah sinkronisasi (DB menimpa JSON) | JSON ditetapkan kanonik; loader satu arah JSON → DB; JSON read-only |
| Loader menghapus data luas | Patch bertarget 9 atom; tanpa `TRUNCATE`; backup + dry-run |
| Butir lama hilang tanpa jejak | Manifest `huruf/teks lama → baru`; hash per atom; backup |
| Gate count tetap hijau meski isi drift | Tambah drift-test paritas isi, bukan hanya count |
| Id tabrakan / urutan butir berubah | Upsert per `(kewenangan_id, huruf)`; verifikasi 14 butir baru |
| Pemakaian loader lama yang salah | Larang `load_uu23_to_postgres.py`; dokumentasikan alasannya |

## 9. Catatan

- Gunakan `/home/aseps/MCP/.venv/bin/python`; tanpa `sudo`.
- Mutasi wajib: backup + dry-run default + `--apply` + persetujuan eksplisit owner.
- Bukti awal sesi 2026-10-19: vector store sudah disinkronkan (`scripts/sync_pgvector_uu23.py`);
  laporan `storage/reports/pgvector-uu23-sync-20261019_165416.{json,md}`.
- Backup vector (bukan backup relasional): `storage/backups/pgvector-uu23-sync-20261019-apply/`.
- Residual yang sengaja tidak dikerjakan di sesi sinkronisasi vector: 9 atom relasional ini.
- Token owner: `SETUJU TASK-233 <token_bebas>`; SHA256 `83c62d3371646494f91124f53e66824405dc4b3524c4dc564d09edd813ac941d`.
- `task-233_apply_manifest.json` yang tersimpan adalah run residual; manifest per-record lengkap ada di `task-233_inventory.json`.

## 10. Residual Pra-Eksisting (Di Luar Scope)

Audit independen 2026-10-20 menemukan 8 atom yang masih berbeda dari JSON dan **tidak** diubah oleh loader:

| Atom | ID | Sifat | Tindak lanjut |
| :--- | ---: | :--- | :--- |
| D/3/pemerintah_pusat | 70 | JSON placeholder `---` vs DB kosong | Keputusan owner: samakan representasi |
| D/3/daerah_provinsi | 71 | JSON placeholder `---` vs DB kosong | Keputusan owner: samakan representasi |
| D/4/pemerintah_pusat | 73 | DB menumpuk 3 kolom di `teks_umum`; JSON memisah | Perlu re-mapping data |
| D/4/daerah_provinsi | 74 | Teks ada di JSON, kosong di DB | Perlu re-mapping data |
| D/4/daerah_kabupaten_kota | 75 | Teks ada di JSON, kosong di DB | Perlu re-mapping data |
| O/1/daerah_kabupaten_kota | 243 | Multiset butir sama; urutan berbeda | Tidak perlu mutasi |
| Y/2/daerah_kabupaten_kota | 378 | Multiset butir sama; urutan berbeda | Tidak perlu mutasi |
| FF/3/daerah_kabupaten_kota | 492 | Multiset butir sama; urutan berbeda | Tidak perlu mutasi |

Audit forensik atom (`audit_atom_lampiran_uu23.py --phase 3`) juga melaporkan **10 mismatch presence**
akibat flag `kosong` basi (DB berisi teks/butir tetapi `kosong=true`). Dua di antaranya sudah termasuk
D/4 provinsi dan D/4 kabupaten/kota; delapan atom tambahan:

- L/Pencatatan Sipil/pemerintah_pusat
- BB/Perencanaan Hutan/pemerintah_pusat
- BB/Pendidikan dan Pelatihan…/daerah_provinsi
- Y/Pengolahan dan Pemasaran/pemerintah_pusat
- U/Akreditasi dan Sertifikasi/pemerintah_pusat
- R/Kerja Sama Penanaman Modal/pemerintah_pusat
- L/Pendaftaran Penduduk/pemerintah_pusat
- Y/Pengembangan SDM Masyarakat Kelautan dan Perikanan/pemerintah_pusat

Total atom residual unik: **16** (8 konten/urutan + 10 flag presence − 2 overlap).

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-19 | BACKLOG | Command Code Agent | Task dibuat dari temuan drift isi 9 atom pasca TASK-230/231; belum ada mutasi. |
| 2026-10-20 | COMPLETED | Antigravity Agent | Selesai Fase 0-3: 9 atom tersinkronkan (+14 butir), paritas 100%, test relasional lulus di make gate. |
| 2026-10-20 | VERIFIED | Command Code Agent | Verifikasi independen: 9/9 target exact; 431 `kosong` True→False; 475/481 `teks_umum` dikosongkan; 579 butir; 8 residual pra-eksisting terdaftar; guard paritas 492 atom ditambahkan (5 passed); tautan task diperbaiki. |

<!-- prune-backup-note-20261126 -->
> **Catatan pemangkasan (26 Nov 2026):** sebagian rujukan `storage/backups/...` pada
> dokumen ini sudah dipangkas saat pembersihan backup. Jejak lengkap (nama, ukuran,
> umur) ada di `storage/reports/prune-backups-20261126.txt`; kronologi dan alasannya di
> `storage/reports/INSIDEN-prune-backup-20261126.md`.
