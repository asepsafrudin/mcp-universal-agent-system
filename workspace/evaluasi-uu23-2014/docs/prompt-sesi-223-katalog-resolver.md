# Prompt Sesi TASK-223 — Katalog Usulan BARU & Perbaikan Resolver

**Dibuat:** 2026-10-18
**Menggantikan:** Prompt C pada `prompt-sesi-tindak-lanjut-uu23.md` (versi pra-TASK-222).
**Konteks:** TASK-222 sudah COMPLETED (28 remap/44 field). Sesi ini fokus pada katalog
BARU, 10 keputusan `PERLU_DECISION_OWNER` yang diwariskan, dan patch resolver.

---

## Catatan penyusun (jangan dipaste ke sesi baru)

- Katalog TASK-220 masih 101 record: 32 `BARU`, 26 `VARIAN_NOMENKLATUR`, 43
  `SALAH_SEGMENTASI` (28 sudah di-apply TASK-222; 15 sudah berdisposisi).
- 10 record `PERLU_DECISION_OWNER` dari TASK-222 belum menjadi kelompok BARU; sesi
  TASK-223 harus menguji irisannya, bukan otomatis menambah 10 kelompok.
- `workspace/` di-ignore git. Generator resolver **tidak ter-track** oleh repo utama,
  sehingga instruksi brief "branch terpisah" tidak bisa diterapkan apa adanya.
  Prompt meminta backup + patch file, bukan klaim branch/commit palsu.
- Generator menulis ke path hardcoded (`OUTPUT_MD`, `OUTPUT_RESIDU_JSON`) dan belum
  punya CLI output-dir. Mode dry-run harus dibuat dulu agar matriks terbit tidak
  tertimpa.

---

## Prompt siap paste

```text
Lanjutkan proyek Evaluasi UU 23/2014 — sesi baru: TASK-223 (Katalog Usulan BARU &
Perbaikan Resolver Lampiran UU 23/2014).

## Baca dulu (urutan wajib, jangan mulai sebelum selesai)
1. tasks/04_backlog/TASK-223-katalog-usulan-baru-dan-resolver-uu23.md
2. tasks/05_status_reports/TASK-223-status.md
3. workspace/evaluasi-uu23-2014/docs/sesi-223-katalog-dan-resolver.md
4. storage/reports/katalog_usulan_lampiran_uu23.json
5. storage/reports/rekonsiliasi_gap_lampiran_uu23.json
6. storage/reports/status_sub_urusan_uu23.json
7. storage/reports/remediasi_salah_segmentasi_manifest.json
8. storage/reports/remediasi_salah_segmentasi_apply_20261018_183931.md
9. workspace/korespondensi-server/scripts/generate_matriks_komparasi_redline_v4.py
10. storage/reports/matriks_komparasi_lampiran_uu23.json
11. storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json

Setelah membaca, rekonsiliasi klaim brief dengan kondisi repo nyata (git log/status,
jumlah record, hash, artefak). Laporkan selisih sebelum bertindak.

## Kondisi awal terverifikasi (pasca-TASK-222)
- Master 787 record: 444 BATANG_TUBUH, 274 LAMPIRAN_URUSAN, 69 KAJIAN_NARATIF.
  SHA256 master saat ini: 47927e63e8cf98b5fdf0cc2ba3e753a35c164b690ac9e1dc94578e25244dc195.
- Baseline lampiran READ-ONLY: 33 bidang (32 eksisting + LINTAS_BIDANG), 164 sub.
- TASK-222 selesai: 28 remap/44 field terpasang; 15 record tanpa target berdisposisi
  (3 BIARKAN, 2 REKLASIFIKASI_KAJIAN, 10 PERLU_DECISION_OWNER).
- Coverage master pasca-TASK-222: 206/274 record terpetakan; 98/164 sub tercakup;
  66 sub kosong. Metode resolver: bidang 60, bidang+sub 185, doc-override 7,
  naskah_asli_ref 17, sub-global 5.
- Katalog TASK-220: 101 record = 32 BARU (30 kelompok), 26 VARIAN_NOMENKLATUR,
  43 SALAH_SEGMENTASI. Disposisi awal BARU: 8 DIUSULKAN_PRIORITAS, 15 DIUSULKAN,
  7 PARKING_LOT; 0 menggantung.
- Audit fragmen --strict: P1 0, P2 2, P3 37, exit 0.
- Matriks terbit, baseline, dan skema Lampiran tidak berubah pada TASK-222.

## Rekonsiliasi khusus yang wajib dilaporkan
- `rekonsiliasi_gap_lampiran_uu23.json` adalah snapshot pra-apply TASK-222; field
  `bidang_record`/`sub_record` untuk 28 record masih nilai lama. Gunakan master
  sebagai kondisi terkini, rekonsiliasi sebagai adjudikasi historis.
- `workspace/` di-ignore git dan generator resolver tidak ter-track. Jangan
  `git checkout/reset` atau mengklaim commit di repo utama. Buat backup generator
  bertimestamp + patch file bila mengubahnya.
- Generator memakai path output hardcoded dan belum punya argumen CLI. Dry-run
  matriks wajib memakai output terpisah; jangan jalankan `main()` default.

## Keputusan yang sudah disetujui (jangan tanya lagi)
- D1: definisi gap STRICT; status TIDAK_RELEVAN tersedia tetapi tidak dipakai.
- D2: keluaran temuan + catatan singkat per bidang.
- D3: katalog usulan baru READ-ONLY; belum ada perubahan skema Lampiran.
- D4: keluaran markdown internal; tidak ada publikasi publik/HTML.
- TASK-222 sudah di-apply dan tidak dibuka kembali. 10 record
  PERLU_DECISION_OWNER menjadi input TASK-223; 3 BIARKAN dan 2 REKLASIFIKASI
  dianggap selesai.
- 8/15/7 pada katalog adalah disposisi awal yang harus divalidasi, bukan hasil final.
- Patch resolver tidak boleh mengubah perilaku single-target yang sudah benar,
  kecuali kasus yang secara eksplisit didaftarkan dan disetujui.

## Target sesi ini
1. Fase 0: validasi 30 kelompok BARU + 10 record PERLU_DECISION_OWNER; tetapkan
   disposisi final dan peta irisan. Jangan otomatis menambah 10 kelompok baru.
2. Fase 1: ringkasan 1 halaman per kelompok DIUSULKAN_PRIORITAS (8 kelompok).
3. Fase 2: patch resolver terisolasi + regression test 274 record (dan 787 sebagai
   pemeriksaan tambahan).
4. Fase 3: dry-run matriks ke output terpisah + diff terhadap matriks terbit;
   JANGAN menimpa matriks terbit atau baseline.

## Fase & gate
- Fase 0: 30/30 kelompok + 10/10 record berdisposisi final + alasan + bukti.
  Gate: 0 menggantung; peta irisan/duplikasi eksplisit; tidak ada perubahan skema.
- Fase 1: 8/8 ringkasan prioritas (dasar regulasi, instansi, kutipan verbatim,
  risiko tumpang tindih). Gate: 8/8 tersedia.
- Fase 2: tiga perbaikan resolver diuji. Gate: regression test lulus; snapshot
  274 record menunjukkan 0 perubahan tak disengaja; backup + patch file tersedia.
- Fase 3: dry-run output terpisah. Gate: diff terdokumentasi (pindah/tetap/baru/
  hilang); 0 penimpaan matriks terbit; 0 perubahan baseline.
- Di luar sesi ini (hanya bila owner meminta terpisah): publikasi/regen matriks
  resmi setelah persetujuan eksplisit. Jangan lakukan pada sesi ini.

## Tiga kelemahan resolver yang harus diperbaiki
1. `resolve_bidang()` memakai `_global_sub_match()` meskipun bidang record sudah
   berhasil diresolusi. Batasi sub-global hanya bila bidang record TIDAK dapat
   diresolusi (`bk is None`).
2. Nama sub duplikat lintas bidang (contoh: Persampahan C/K, Akreditasi A/F,
   Penataan Ruang C/Y). Jangan memilih kandidat pertama secara diam-diam. Gunakan
   presedensi bidang record > exact within bidang > global hanya bila tunggal;
   bila ambigu, kembalikan status eksplisit `AMBIGU`/perlu `sub_urusan_baseline`.
3. Belum ada dukungan multi-sub eksplisit. Record seperti 10-018 (LLAJ + Pelayaran
   + Penerbangan), 10-020 (Pertanian + Perikanan), dan 14-033 (Mineral + EBT) tidak
   boleh dipaksa ke satu sub. Tambahkan representasi non-breaking (mis. daftar
   `sub_urusan_multi` atau `naskah_asli_ref.sub_urusan_list`) dan dukungan renderer;
   perilaku single-target harus tetap sama.

## Regression baseline
- Sebelum patch, rekam output resolver untuk 274 record ke
  `storage/reports/task-223_resolver_baseline.json` (read-only).
- Setelah patch, diff harus terklasifikasi: TIDAK_BERUBAH, BERUBAH_DISENGAJA
  (7 konflik + 5 sub-global + kasus multi-sub yang eksplisit),
  BERUBAH_TAK_DISENGAJA (harus 0).
- 7 konflik TASK-220 yang wajib jadi kasus uji: `SARM-DAERAH-04-027`,
  `SARM-DAERAH-06-123`, `SARM-DAERAH-10-017`, `SARM-KL-01-020`,
  `SARM-KL-01-021`, `SARM-KL-05-005`, `SARM-KL-05-006`.
- 5 record yang masih `sub-global` pasca-TASK-222 dan akan terpengaruh fix 1:
  | ID | Bidang record | Sub record | Resolusi sekarang |
  | :--- | :--- | :--- | :--- |
  | `SARM-DAERAH-06-120` | LINGKUNGAN HIDUP | Kebakaran Hutan dan Lahan | E/Kebakaran |
  | `SARM-DAERAH-08-148` | PERUMAHAN DAN KAWASAN PERMUKIMAN | Pengembang Permukiman yang berkelanjutan... | C/Permukiman |
  | `SARM-DAERAH-08-149` | PERUMAHAN DAN KAWASAN PERMUKIMAN | Peningkatan Kualitas Permukiman... | C/Permukiman |
  | `SARM-DAERAH-08-152` | PERUMAHAN DAN KAWASAN PERMUKIMAN | PSU Permukiman... | C/Permukiman |
  | `SARM-KL-11-007` | Pertanian | Pascapanen, Pengolahan, dan Pemasaran... | Y/Pengolahan dan Pemasaran |
  Perubahan pada kelima record ini harus dinyatakan eksplisit sebagai
  BERUBAH_DISENGAJA beserta alasan, bukan dibiarkan sebagai regresi diam-diam.

## 10 record PERLU_DECISION_OWNER dari TASK-222 (input Fase 0)
| ID | Bidang lama | Sub lama | Isu |
| :--- | :--- | :--- | :--- |
| SARM-DAERAH-08-173 | KOMUNIKASI DAN INFORMATIKA | Penyediaan anggaran sarana dan prasarana desa | Substansi Desa |
| SARM-DAERAH-08-174 | KOMUNIKASI DAN INFORMATIKA | Peningkatan Kapasitas, Penyuluhan dan Pelatihan... | Substansi Desa |
| SARM-DAERAH-08-175 | KOMUNIKASI DAN INFORMATIKA | Pengembangan dan Penguatan kelembagaan usaha ekonomi desa... | Substansi Desa |
| SARM-DAERAH-08-176 | KOMUNIKASI DAN INFORMATIKA | Pembinaan dan pengawasan ketahanan pangan masyarakat desa | Substansi Desa |
| SARM-DAERAH-10-018 | Perhubungan | Perhubungan (Transportasi) | Multi-sub: LLAJ/pelayaran/penerbangan |
| SARM-DAERAH-10-020 | Pertanian | Pertanian Dan Perikanan | Gabungan dua bidang |
| SARM-DAERAH-14-033 | ENERGI DAN SUMBER DAYA MINERAL | Penyelenggaraan Urusan Bidang ESDM | Multi-sub: mineral/EBT |
| SARM-KL-01-001 | Sosial | Pengelompokan Subbidang Sosial | Restrukturisasi 7 subbidang |
| SARM-KL-03-001 | Kearsipan | Kebijakan, Pembinaan, dan Pengawasan Kearsipan | Lintas sub |
| SARM-KL-33-001 | Pekerjaan Umum dan Penataan Ruang | Pemisahan Kelembagaan & 10 Sub Urusan PU | Restrukturisasi 10 sub |

Uji irisan dengan 30 kelompok BARU (mis. 08-173..176 vs M/08-170; KL-01-001 vs
F/Data Kesejahteraan Sosial & Sekolah Rakyat; KL-33-001 vs C). Jangan menduplikasi.

## 8 kelompok DIUSULKAN_PRIORITAS (validasi, bukan keputusan final)
- AA — Pelindungan Pertanian (KL-11-005)
- AA — Penyuluhan Pertanian (DAERAH-16-021, KL-11-006)
- F — Pengelolaan Pendidikan Sekolah Rakyat (KL-01-004, KL-01-022)
- G — Pelindungan Pekerja Migran Indonesia (KL-18-005)
- G — Sub bidang Perencanaan dan Pengembangan Ketenagakerjaan (KL-07-001)
- N — Pembangunan Keluarga (KL-35-003)
- U — Keamanan Siber (DAERAH-02-084)
- U — Sub-Urusan Keamanan Siber & Penanganan Insiden/CSIRT (KL-06-004)

## Batasan keras
- Bahasa Indonesia untuk dokumen, komentar, dan pesan commit.
- Tanpa sudo. Python lewat /home/aseps/MCP/.venv/bin/python.
- Katalog BARU tetap READ-ONLY; jangan menambah sub ke baseline/Lampiran.
- Jangan mengubah master, baseline, atau matriks terbit pada sesi ini.
- Jangan mencampur dengan TASK-221 (atomisasi hulu) atau TASK-222 (sudah selesai).
- Patch generator: backup bertimestamp + patch file; jangan reset/checkout paksa.
- Dry-run matriks wajib ke direktori terpisah; `main()` default dilarang.
- Setiap disposisi wajib punya kutipan verbatim + dokumen + halaman + instansi +
  bidang induk. Jangan mengarang teks.
- Storage isolation: laporan/artefak → storage/reports/; skrip → workspace/
  evaluasi-uu23-2014/scripts/; backup → storage/backups/.

## Perintah yang tersedia
cd /home/aseps/MCP
.venv/bin/python workspace/evaluasi-uu23-2014/scripts/audit_fragmen_lanjutan.py --strict
make tasks-check && make lint
# setelah patch resolver:
.venv/bin/python -m pytest workspace/evaluasi-uu23-2014/tests -q
# dry-run generator (setelah menambahkan --output-dir):
.venv/bin/python workspace/korespondensi-server/scripts/generate_matriks_komparasi_redline_v4.py \
  --output-dir storage/reports/task-223-dryrun

## Artefak yang harus dihasilkan
- storage/reports/task-223_validasi_katalog.json
- storage/reports/task-223_ringkasan_prioritas.md
- storage/reports/task-223_resolver_baseline.json
- storage/reports/task-223_resolver_regression.json
- storage/reports/task-223_resolver.patch
- storage/reports/task-223_matriks_dryrun_diff.md
- storage/reports/task-223_matriks_dryrun_diff.json
- storage/backups/task-223-generator-<timestamp>/
- workspace/evaluasi-uu23-2014/docs/sesi-223-hasil.md

## Definisi selesai sesi ini
- 30/30 kelompok BARU + 10/10 record TASK-222 berdisposisi final + alasan + bukti.
- 8/8 ringkasan prioritas tersedia.
- Patch resolver + regression test lulus; 0 perubahan tak disengaja pada 274 record.
- Dry-run diff matriks terdokumentasi; 0 penimpaan matriks terbit.
- 0 perubahan baseline/skema/master; gate repo hijau; audit --strict P1=0.
```

---

## Catatan penggunaan

- Paste blok `text` di atas sebagai pesan pertama sesi baru.
- Bila owner hanya ingin Fase 0–1, tambahkan: "Berhenti setelah Fase 1; jangan
  patch generator pada sesi ini."
- Bila owner ingin patch resolver, pastikan backup generator dibuat lebih dulu;
  generator tidak ter-track git sehingga tidak ada rollback otomatis.
- Jangan memakai Prompt C lama pada `prompt-sesi-tindak-lanjut-uu23.md`; prompt
  ini menggantikannya.
