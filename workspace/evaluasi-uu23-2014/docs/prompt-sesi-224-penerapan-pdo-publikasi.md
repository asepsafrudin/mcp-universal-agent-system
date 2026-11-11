# Prompt Sesi TASK-224 — Penerapan Remap PDO & Publikasi Matriks

**Dibuat:** 2026-10-18
**Menggantikan:** tidak ada (lanjutan langsung TASK-223).
**Konteks:** TASK-223 COMPLETED. Master/baseline/matriks terbit belum berubah.
Sesi ini adalah gate eksekusi: 7 remap field + 2 paket restrukturisasi + publikasi matriks.

---

## Catatan penyusun (jangan dipaste ke sesi baru)

- 9 PDO `DIUSULKAN` **bukan** 9 remap. Hanya 7 yang field-level:
  08-173..175, 10-018, 10-020, 14-033, KL-03-001.
- KL-01-001 (7 sub Sosial) dan KL-33-001 (10 sub PU) adalah **paket restrukturisasi**;
  jangan dimutasi menjadi satu sub.
- 08-176 `TIDAK_DIUSULKAN`; tidak ada mutasi.
- 30 kelompok BARU tetap read-only; menambah sub ke Lampiran adalah task skema terpisah.
- `workspace/` di-ignore git. Generator untracked; pakai backup + patch, bukan branch.
- Matriks terbit masih pra-TASK-222. Dry-run TASK-223 sudah memuat 17 pindah warisan
  TASK-222 + 9 pindah TASK-223; 11 remap TASK-222 stabil secara tampilan.

---

## Prompt siap paste

```text
Lanjutkan proyek Evaluasi UU 23/2014 — sesi baru: TASK-224 (Penerapan Remap PDO &
Publikasi Matriks Lampiran UU 23/2014).

## Baca dulu (urutan wajib, jangan mulai sebelum selesai)
1. tasks/04_backlog/TASK-224-penerapan-pdo-dan-publikasi-matriks-uu23.md
2. tasks/05_status_reports/TASK-224-status.md
3. workspace/evaluasi-uu23-2014/docs/prompt-sesi-224-penerapan-pdo-publikasi.md
4. storage/reports/task-223_validasi_katalog.json
5. storage/reports/task-223_resolver_regression.json
6. storage/reports/task-223_matriks_dryrun_diff.json
7. storage/reports/task-223_matriks_dryrun_diff.md
8. storage/reports/task-223_ringkasan_prioritas.md
9. storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json
10. storage/reports/matriks_komparasi_lampiran_uu23.json (baseline READ-ONLY)
11. workspace/korespondensi-server/scripts/generate_matriks_komparasi_redline_v4.py
12. storage/reports/task-223_resolver.patch + task-223_outputdir.patch
13. workspace/korespondensi-server/docs/matriks-komparasi-perubahan-uu23-redline.md
14. storage/reports/matriks_komparasi_residu_v4.json

Setelah membaca, rekonsiliasi klaim brief dengan kondisi repo nyata (git log/status,
hash, jumlah record, artefak). Laporkan selisih sebelum bertindak.

## Kondisi awal terverifikasi (pasca-TASK-223)
- Master 787 record: 444 BATANG_TUBUH, 274 LAMPIRAN_URUSAN, 69 KAJIAN_NARATIF.
  SHA256: 47927e63e8cf98b5fdf0cc2ba3e753a35c164b690ac9e1dc94578e25244dc195.
- Baseline lampiran READ-ONLY: 33 bidang (32 + LINTAS_BIDANG), 164 sub.
  SHA256: 27ea2b4cd06e2a23f0e8bd8c5261bb206f3ac0b5d928d27ad35f3d8729e913b1.
- Matriks terbit: 1f9386c9fa1fff0357facfd5a95aee034d0ff6f40881d433e66f6f6110ce4338.
  Residu terbit: 22eab2d2f561df4e17433a0a8abc2d881dd7c5a3e3e218cfb5bddc7f0d647e45.
- Generator terpatch: 12a14825d96013b161d4657f4a158b6f37e2b11c0af090219601775ca764c373.
- TASK-223: 30/30 grup + 10/10 PDO berdisposisi; 8 prioritas, 14 diusulkan,
  8 parking lot; PDO 9 diusulkan + 1 tidak diusulkan.
- Regression resolver 274 record: 265 tetap, 9 berubah disengaja, 0 tak disengaja;
  7/7 kasus konflik stabil; 9 test lulus.
- Dry-run matriks: 248 tetap, 26 pindah, 0 baru, 0 hilang; 0 tak terklasifikasi.

## Rekonsiliasi khusus yang wajib dilaporkan
- 9 PDO `DIUSULKAN` bukan 9 remap: 7 remap field-level, 2 restrukturisasi skema.
  Jangan memutasi KL-01-001 dan KL-33-001 sebagai satu sub.
- 08-176 `TIDAK_DIUSULKAN`; tidak ada mutasi.
- 30 kelompok BARU tetap READ-ONLY. Menambah sub ke Lampiran bukan bagian sesi ini.
- `workspace/` di-ignore git; generator untracked. Jangan reset/checkout atau mengklaim
  commit untuk perubahan generator. Gunakan backup + patch file.
- Matriks terbit masih pra-TASK-222; diff dry-run memuat 17 pindah TASK-222 dan
  9 pindah TASK-223. 11 remap TASK-222 stabil secara tampilan karena resolver lama
  sudah memindahkannya lewat sub-global.
- Jangan menjalankan generator ke path terbit tanpa backup dan tanpa token owner.

## Keputusan yang sudah disetujui (jangan tanya lagi)
- TASK-222 sudah di-apply (28 remap/44 field) dan tidak dibuka kembali.
- TASK-223 sudah COMPLETED: katalog tervalidasi, resolver dipatch, dry-run selesai.
- Disposisi final: 8 `DIUSULKAN_PRIORITAS`, 14 `DIUSULKAN`, 8 `PARKING_LOT`
  untuk grup BARU; 9 `DIUSULKAN` + 1 `TIDAK_DIUSULKAN` untuk PDO.
- Patch resolver TASK-223 (termasuk fix `lookup_sub`) tidak dibuka kembali.
- Katalog BARU READ-ONLY; baseline dan skema Lampiran tidak berubah.
- Publikasi matriks belum dilakukan; sesi ini yang memutuskan.

## Keputusan baru yang harus diminta di Gate 0
P1. Setujui apply 7 remap field-level sebagai satu paket? (ya/tidak/subset)
P2. Representasi multi-sub: `sub_urusan_multi` di master (rekomendasi) atau overlay
    resolver terpisah? Jangan ubah skema baseline.
P3. Setujui regenerasi + publikasi matriks resmi setelah apply? (ya/tidak)
P4. Konfirmasi 08-176 tidak dimutasi dan 2 restrukturisasi tetap paket skema.
P5. Setujui token persetujuan (contoh: `SETUJU TASK-224 <token>`); catat token dan
    sha256-nya di manifest apply.
Jika owner belum memberi token, BERHENTI setelah Fase 0. Jangan apply.

## Klasifikasi 9 PDO DIUSULKAN (dari TASK-223)
| Kelas | ID | Tindakan |
| :--- | :--- | :--- |
| Remap | SARM-DAERAH-08-173 | Bidang M; sub "Penyediaan Anggaran Sarana dan Prasarana Desa" |
| Remap | SARM-DAERAH-08-174 | Bidang M; sub "Peningkatan Kapasitas dan Penyuluhan Pemerintahan Desa" |
| Remap | SARM-DAERAH-08-175 | Bidang M; sub "Pengembangan Kelembagaan Usaha Ekonomi Desa" |
| Remap | SARM-DAERAH-10-018 | O; `sub_urusan_multi` LLAJ + Pelayaran + Penerbangan |
| Remap | SARM-DAERAH-10-020 | AA; `sub_urusan_multi` AA/Sarana Pertanian + Y/Pengembangan SDM |
| Remap | SARM-DAERAH-14-033 | CC; `sub_urusan_multi` Mineral dan Batubara + EBT |
| Remap | SARM-KL-03-001 | X/Pengelolaan Arsip |
| Restrukturisasi | SARM-KL-01-001 | Paket 7 sub Sosial; JANGAN mutasi master |
| Restrukturisasi | SARM-KL-33-001 | Paket 10 sub PU; JANGAN mutasi master |
| Tidak diusulkan | SARM-DAERAH-08-176 | Tanpa mutasi |

## Target sesi ini
1. Fase 0: paket keputusan (7 remap + 2 restrukturisasi + 1 tanpa usulan) dan token.
2. Fase 1: dry-run apply ke salinan master + collision check + audit.
3. Fase 2: apply 7 remap + multi-sub ke master setelah token; 2 restrukturisasi tetap.
4. Fase 3: regenerasi matriks resmi + residu; backup; diff vs dry-run TASK-223.
5. Fase 4: audit, test, delta coverage, laporan, sinkronisasi papan task.

## Fase & gate
- Fase 0: 7/7 remap + 2/2 restrukturisasi + 1/1 tanpa usulan berstatus final.
  Gate: token owner tercatat; 0 keputusan menggantung; tidak ada mutasi.
- Fase 1: salinan kerja master; 7/7 target valid; 0 collision; 787 record;
  teks 0 berubah; audit exit 0.
- Fase 2: 7/7 remap terpasang; 3 multi-sub terisi; 2 restrukturisasi tidak dimutasi;
  0 field tak disengaja; 787 record.
- Fase 3: backup matriks + residu; 787 record; 0 entitas hilang; diff terdokumentasi.
- Fase 4: audit P1=0; test lulus; gate repo hijau; laporan tersedia.

## Batasan keras
- Bahasa Indonesia untuk dokumen, komentar, dan pesan commit.
- Tanpa sudo. Python lewat /home/aseps/MCP/.venv/bin/python.
- Jangan apply/publish tanpa token owner.
- Jangan mengubah baseline/skema Lampiran atau menambah 30 sub BARU.
- Jangan memutasi KL-01-001 dan KL-33-001; keduanya paket keputusan skema.
- Jangan mengubah teks rekomendasi/norma; hanya bidang/sub/multi-sub.
- Backup master, matriks terbit, dan residu terbit sebelum menulis.
- Generator: backup bertimestamp + patch file; jangan reset/checkout paksa.
- Jangan mencampur TASK-221 atau membuka kembali TASK-222.
- Setiap apply wajib punya bukti hash sebelum/sesudah dan target 7/7.

## Perintah yang tersedia
cd /home/aseps/MCP
.venv/bin/python -m pytest workspace/evaluasi-uu23-2014/tests -q
.venv/bin/python workspace/evaluasi-uu23-2014/scripts/audit_fragmen_lanjutan.py --strict
make tasks-check && make lint
# dry-run matriks (wajib output terpisah):
.venv/bin/python workspace/korespondensi-server/scripts/generate_matriks_komparasi_redline_v4.py \
  --dry-run --output-dir storage/reports/task-224-dryrun
# setelah token, regenerasi resmi (backup dulu):
.venv/bin/python workspace/korespondensi-server/scripts/generate_matriks_komparasi_redline_v4.py

## Artefak yang harus dihasilkan
- storage/reports/task-224_paket_keputusan.json
- storage/reports/task-224_apply_manifest.json
- storage/reports/task-224_apply_dryrun.json
- storage/reports/task-224_apply_report.md
- storage/backups/task-224-master-<timestamp>/
- storage/backups/task-224-matriks-<timestamp>/
- storage/reports/task-224_matriks_publish_diff.json
- storage/reports/task-224_matriks_publish_diff.md
- workspace/evaluasi-uu23-2014/docs/sesi-224-hasil.md

## Definisi selesai sesi ini
- Token owner tercatat; 7/7 remap terpasang (atau subset yang disetujui).
- 3 multi-sub terisi; 2 restrukturisasi tetap paket skema; 08-176 tidak berubah.
- Master tetap 787 record; teks 0 berubah; 0 collision; audit P1=0.
- Matriks resmi diregenerasi dengan backup; 0 entitas hilang; diff terdokumentasi.
- Baseline/skema Lampiran tidak berubah; gate repo hijau; test lulus.
```

---

## Catatan penggunaan

- Paste blok `text` di atas sebagai pesan pertama sesi baru.
- Jika owner hanya ingin Fase 0, tambahkan: "Berhenti setelah Fase 0; jangan apply
  atau publikasi pada sesi ini."
- Jika owner belum memberi token, sesi wajib berhenti di Gate 0.
- Jangan memakai prompt TASK-223; TASK-223 sudah selesai.
