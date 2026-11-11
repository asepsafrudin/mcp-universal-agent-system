# Sesi TASK-222 — Hasil Fase 0–3 (Manifest, Dry-run, Persetujuan, Apply)

**Tanggal:** 2026-10-18
**Status:** Fase 0–3 selesai; apply terverifikasi
**Mutasi dataset:** 28 record / 44 field (disetujui owner, backup tersedia)

---

## 1. Rekonsiliasi klaim brief vs kondisi repo

| Klaim brief | Kondisi nyata | Hasil |
| :--- | :--- | :--- |
| Master 787 record | JSON 787, JSONL 787, identik | Cocok |
| 444 BATANG_TUBUH / 274 LAMPIRAN_URUSAN / 69 KAJIAN_NARATIF | 444 / 274 / 69 | Cocok |
| Baseline 33 bidang, 164 sub | 33 bidang (32 eksisting + `LINTAS_BIDANG`), 164 sub | Cocok |
| TASK-220 memetakan 274/274 | 274 record; status final 166 TERPETAKAN, 7 konflik, 26 varian, 43 salah, 32 baru; 0 tidak terpetakan | Cocok |
| 43 SALAH_SEGMENTASI = 28 + 15 | 28 bertarget + 15 tanpa target; 43 ID unik, semua ada di master | Cocok |
| Belum ada mutasi | SHA256 master `c814ecd0…bbd5f5`; tidak ada diff pada `storage/processed` | Cocok |
| Audit `--strict` P1=0 | P1 0, P2 2, P3 37, exit 0 | Cocok |

### Selisih yang perlu dicatat

1. **Definisi coverage berbeda.** Rekonsiliasi TASK-220 melaporkan 227/274 record
   dan 102/164 sub karena memakai overlay adjudikasi (termasuk 28 target remap dan
   varian nomenklatur). Resolver atas field master apa adanya hanya menghasilkan
   189/274 record dan 94/164 sub. Delta TASK-222 karena itu dihitung dari kondisi
   master (189 → 206), bukan dari angka adjudikasi.
2. **Berkas task belum ter-commit.** `TASK-221/222/223`, status report, dan
   registrasi di `tasks_manifest.json` masih untracked/modified dari sesi
   persiapan. Ini bukan mutasi dataset.
3. **Sumber Sulawesi Selatan salah label.** Bagian `P. KOMUNIKASI DAN INFORMATIKA`
   pada dokumen sumber memuat tabel substansi Desa. Ini menjelaskan record
   08-173..176 dan menjadi dasar keputusan `PERLU_DECISION_OWNER`, bukan remap paksa.

---

## 2. Manifest Fase 0

- 43/43 baris, 0 keputusan kosong, 0 record menggantung.
- 28 remap: bidang/sub baru persis ada di baseline; 100% cocok dengan overlay.
- 15 tanpa target: `BIARKAN` 3, `REKLASIFIKASI_KAJIAN` 2,
  `PERLU_DECISION_OWNER` 10.
- Setiap baris memuat field lama, field baru, alasan, kutipan verbatim,
  dokumen/halaman sumber, dan hash teks sebelum.

## 3. Dry-run Fase 1

- Simulasi resolver: 28/28 menghasilkan pasangan `bidang+sub` tepat seperti target.
- Sebelum patch: 11/28 sudah jatuh ke target lewat `sub-global`, tetapi field
  `bidang_urusan` tetap salah; sesudah patch 28/28 konsisten.
- Diff: 44 perubahan field pada 28 record (22 bidang + 22 sub). Dua bidang yang
  hanya berbeda kapitalisasi dipertahankan agar patch minimal.
- Collision: 0 ID duplikat, 0 target di luar baseline, 0 konflik katalog vs
  overlay. Satu sub tujuan dipakai 2 record (`G/Penempatan Tenaga Kerja`) — sah.
- Teks: 0 perubahan pada `bunyi_rekomendasi_saran`, `usulan_norma_baru`,
  `pokok_masalah`, `keterangan`, `substansi_sumber`, dan kewenangan.
- Master 787 → 787; distribusi kategori tidak berubah.

### Delta coverage (master-based)

| Metrik | Sebelum | Sesudah | Delta |
| :--- | ---: | ---: | ---: |
| Record terpetakan | 189 | 206 | +17 |
| Sub tercakup | 94 | 98 | +4 |
| Sub kosong | 70 | 66 | −4 |
| Resolusi `bidang+sub` | 157 | 185 | +28 |
| Resolusi tepat ke target | 11 | 28 | +17 |

Sub baru tercakup: `C/Penataan Ruang`, `N/Pengendalian Penduduk`,
`P/Penyelenggaraan, Sumber Daya, dan Perangkat Pos, serta Informatika`,
`Y/Karantina Ikan, Pengendalian Mutu dan Keamanan Hasil Perikanan`.
Tidak ada sub yang kehilangan cakupan.

## 4. Keputusan 15 record tanpa target

| ID | Keputusan | Ringkas |
| :--- | :--- | :--- |
| 08-171 | `BIARKAN` | Fragmen “Peningkatan” dari catatan permasalahan |
| 08-172 | `BIARKAN` | Fragmen “Pemberdayaan lembaga” |
| 08-173 | `PERLU_DECISION_OWNER` | Substansi Desa; kandidat sub baru TASK-223 |
| 08-174 | `PERLU_DECISION_OWNER` | Kapasitas aparatur desa; kandidat TASK-223 |
| 08-175 | `PERLU_DECISION_OWNER` | Usaha ekonomi desa; kandidat TASK-223 |
| 08-176 | `PERLU_DECISION_OWNER` | Ketahanan pangan desa; sumber tanpa usulan khusus |
| 08-178 | `REKLASIFIKASI_KAJIAN` | Paragraf meta tentang Lampiran |
| 10-018 | `PERLU_DECISION_OWNER` | Label bidang; isi LLAJ + pelayaran + penerbangan |
| 10-020 | `PERLU_DECISION_OWNER` | Label gabungan Pertanian dan Perikanan |
| 14-033 | `PERLU_DECISION_OWNER` | Label bidang ESDM; mineral + EBT |
| KL-01-001 | `PERLU_DECISION_OWNER` | Restrukturisasi 7 subbidang Sosial |
| KL-03-001 | `PERLU_DECISION_OWNER` | Pembinaan/pengawasan lintas sub |
| KL-11-001 | `BIARKAN` | Angka “2” artefak penomoran |
| KL-18-003 | `REKLASIFIKASI_KAJIAN` | PTSP/MPP mekanisme lintas sektor |
| KL-33-001 | `PERLU_DECISION_OWNER` | Restrukturisasi 10 sub-urusan PU |

## 5. Paket persetujuan Fase 2

- **Token:** `94cc1e1436694c06`
- **SHA256 manifest penuh:** `94cc1e1436694c0648c1db720a44b292193888a91841ef56f6fc5fd1ecbbf9ba`
- **SHA256 master dry-run:** `c814ecd03706ae66280a13de2a4a93968155c05085b0a5fd55c90c3844bbd5f5`
- **Pernyataan:** apply 28 remap bidang/sub; 15 record tanpa target tetap tanpa mutasi.

Perintah Fase 3 (hanya setelah persetujuan tertulis):

```bash
cd /home/aseps/MCP
.venv/bin/python workspace/evaluasi-uu23-2014/scripts/remediate_salah_segmentasi.py \
  --apply --approval-token 94cc1e1436694c06
```

Guard yang sudah diuji: token salah → exit 2, nol mutasi; hash master berubah →
apply dibatalkan; backup bertimestamp wajib dibuat sebelum penulisan.

## 6. Artefak

- `storage/reports/remediasi_salah_segmentasi_manifest.json`
- `storage/reports/remediasi_salah_segmentasi_manifest.csv`
- `storage/reports/remediasi_salah_segmentasi_dryrun.json`
- `storage/reports/remediasi_salah_segmentasi_laporan.md`
- `storage/reports/remediasi_salah_segmentasi_apply_20261018_183931.json`
- `storage/reports/remediasi_salah_segmentasi_apply_20261018_183931.md`
- `storage/backups/task-222-remediasi-segmentasi-20261018_183931/`
- `workspace/evaluasi-uu23-2014/scripts/remediate_salah_segmentasi.py`

## 7. Gate

- Audit fragmen `--strict` pasca-apply: exit 0, P1 0 · P2 2 · P3 37.
- `make tasks-check` dan `make lint`: lihat laporan sesi.
- Mutasi dataset: 28 record / 44 field, sesuai paket yang disetujui.

## 8. Langkah berikutnya

1. Tindak lanjuti 10 `PERLU_DECISION_OWNER` melalui TASK-223/owner.
2. Regenerasi matriks terbit hanya bila diminta terpisah.

## 9. Fase 3 — Apply & verifikasi

Owner menyetujui paket lengkap melalui token `94cc1e1436694c06`.

| Metrik | Hasil |
| :--- | ---: |
| Record dipatch | 28 |
| Field berubah | 44 (22 bidang + 22 sub) |
| Baris batch dipatch | 56 pada 4 berkas |
| Master sebelum/sesudah | 787 / 787 |
| Target cocok | 28/28 |
| Teks berubah | 0 dari 787 record |
| Field di luar segmentasi berubah | 0 |
| JSONL = JSON | ya |
| Audit `--strict` | P1 0 · P2 2 · P3 37 · exit 0 |
| Coverage record | 189 → 206 |
| Sub tercakup / kosong | 94/70 → 98/66 |

- Backup pra-apply: `storage/backups/task-222-remediasi-segmentasi-20261018_183931/`
  (master JSON, master JSONL, 4 batch JSONL).
- SHA256 master pra-apply: `c814ecd03706ae66280a13de2a4a93968155c05085b0a5fd55c90c3844bbd5f5`.
- SHA256 master pasca-apply: `47927e63e8cf98b5fdf0cc2ba3e753a35c164b690ac9e1dc94578e25244dc195`.
- Dua bidang yang hanya berbeda kapitalisasi (`02-079`, `KL-12-008`) tetap
  dipertahankan; hanya sub-nya yang berubah.

### Insiden & koreksi

Percobaan apply pertama menulis 46 field karena `patch_map` memakai nama kanonik
target. Dataset dipulihkan dari backup (hash kembali `c814ecd0…bbd5f5`), skrip
diperbaiki agar memakai `nilai_baru` manifest, lalu apply diulang dan menghasilkan
44 field. Log percobaan pertama disimpan sebagai
`remediasi_salah_segmentasi_apply_20261018_183844_GAGAL_46field.*`.
