# TASK-220: Analisis Gap Bidang/Sub-Urusan Lampiran UU 23/2014 & Katalog Usulan Urusan Baru

**Dibuat:** 2026-10-18
**Status:** REVIEW OWNER (Fase 1–4 selesai; laporan terbit; menunggu persetujuan Gate 4)
**Priority:** HIGH (P1 — kelengkapan cakupan lampiran; menentukan apakah ruang kosong itu nyata atau artefak pemetaan)
**Assignee:** TBD
**Inisiatif:** Evaluasi UU 23/2014 — Kelengkapan Lampiran & Usulan Urusan Baru
**Terkait:** [TASK-219](../02_completed/TASK-219-remediasi-fragmen-record-master-sarm.md) (integritas record), [TASK-206](../04_backlog/TASK-206-remediasi-konformansi-atomik-uu23.md) (konformansi lampiran)

**Target Komponen:**
- Baseline lampiran: `storage/reports/matriks_komparasi_lampiran_uu23.json` (33 bidang, 164 sub-urusan)
- Master atomik: `storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json` (274 `LAMPIRAN_URUSAN`)
- Inventaris gap: `storage/reports/gap_lampiran_uu23.{json,csv}`
- Skrip inventaris: `workspace/evaluasi-uu23-2014/scripts/inventory_gap_lampiran.py`
- Brief sesi: `workspace/evaluasi-uu23-2014/docs/sesi-gap-bidang-urusan-lampiran.md`

---

## 1. Latar Belakang

Lampiran UU 23/2014 membagi urusan konkuren ke dalam **33 bidang** (32 bidang eksisting +
1 bucket `LINTAS URUSAN / KELEMBAGAAN / SPM / SIPD`) dengan **164 sub-urusan**.
Dataset masukan berisi **274 record `LAMPIRAN_URUSAN`**:

| Kelas (pipeline lama) | Record |
| :--- | ---: |
| `LAMPIRAN_VALID` | 181 |
| `USULAN_SUB_BARU` | 44 |
| `REVIEW` | 49 |

Inventaris Fase 0 (pencocokan nama exact + fuzzy ≥ 0,75) menunjukkan:

| Metrik | Nilai |
| :--- | ---: |
| Record terpetakan ke sub-urusan baseline | **152** |
| Record tidak terpetakan | **122** |
| Sub-urusan baseline tanpa record | **75** dari 164 |
| Bidang baseline tanpa record | **7** dari 33 |
| Nama bidang pada record yang tidak ada di baseline | **11** |

> **Peringatan metodologis:** angka 75/122 adalah batas atas, bukan vonis.
> Tiga sudut pandang saling bertentangan — `kelas_lampiran` pipeline lama menyebut
> 181 valid, sementara pencocokan nama hanya memetakan 152. Perbedaan ini berasal dari
> nama sub-urusan yang berupa kalimat panjang, varian ejaan, dan `<br>`/penanda halaman.
> **Rekonsiliasi ketiga sudut pandang adalah inti Fase 1**, bukan pekerjaan tambahan.

## 2. Tujuan

1. Menetapkan daftar definitif sub-urusan baseline yang **benar-benar tidak memiliki**
   saran/masukan (bukan sekadar tidak cocok nama).
2. Menyusun **katalog usulan urusan/sub-urusan baru** yang belum ada di Lampiran UU 23/2014,
   dengan bukti kutipan dan status: `BARU`, `VARIAN_NOMENKLATUR`, atau `SALAH_SEGMENTASI`.
3. Menyajikan bahan keputusan: mana gap yang perlu diusulkan, mana yang memang sengaja kosong.

## 3. Ruang Lingkup

**Termasuk:** 33 bidang/164 sub-urusan baseline; seluruh 274 record lampiran; rekonsiliasi
tiga sudut pandang; katalog usulan baru; laporan + decision paper.

**Di luar lingkup:** mengubah master/matriks/kanal publik; re-ekstraksi dokumen sumber;
penilaian konformansi kutipan (itu TASK-206/207); record batang tubuh atau kajian.

## 4. Rencana Kerja Bertahap (tiap fase bergate)

### Fase 0 — Inventaris read-only (SELESAI 2026-10-18)
- [x] 0.1 Bangun `inventory_gap_lampiran.py` (exact + fuzzy, output JSON/CSV).
- [x] 0.2 Profil baseline (33 bidang, 164 sub) dan master (274 record; 181/44/49).
- [x] 0.3 Terbitkan `storage/reports/gap_lampiran_uu23.{json,csv}`.
- **Gate 0:** artefak inventaris tersedia; nol mutasi.

### Fase 1 — Rekonsiliasi tiga sudut pandang
- [x] 1.1 Bandingkan `kelas_lampiran` pipeline lama vs pencocokan nama vs resolver baseline
  (`generate_matriks_komparasi_redline_v4.py`: `resolve_bidang`/`lookup_sub`).
- [x] 1.2 Putuskan aturan pemetaan (D1) dan normalisasi nama sub-urusan.
- [x] 1.3 Hitung ulang coverage dengan aturan final; tandai setiap konflik.
- **Gate 1:** satu tabel 274 record dengan status pemetaan konsisten + daftar konflik.

### Fase 2 — Verifikasi gap (164/164)
- [x] 2.1 Untuk setiap sub-urusan tanpa record, cek sumber hulu (mungkin masukannya ada
  tetapi tersegmentasi ke sub lain).
- [x] 2.2 Uji sampel acak + uji seluruh bidang kosong (7 bidang).
- **Gate 2:** 164/164 sub-urusan berstatus `ADA_MASUKAN` / `TANPA_MASUKAN` / `TIDAK_RELEVAN`
  dengan bukti.

### Fase 3 — Katalog usulan urusan baru
- [x] 3.1 Klasifikasi setiap usulan tak terpetakan: `BARU` / `VARIAN_NOMENKLATUR` /
  `SALAH_SEGMENTASI` (nama berupa kalimat, penanda halaman, `<span>`).
- [x] 3.2 Untuk status `BARU`: kutipan verbatim + bidang induk + instansi pengusul.
- [x] 3.3 Susun matriks disposisi usulan baru.
- **Gate 3:** setiap usulan punya status + bukti; nol usulan menggantung.

### Fase 4 — Laporan & bahan keputusan
- [x] 4.1 Laporan gap + katalog (`storage/reports/gap_lampiran_uu23.md`).
- [x] 4.2 Decision paper: sub-urusan mana yang diusulkan diisi/diubah.
- **Gate 4:** laporan disetujui owner; publikasi (bila ada) lewat gate + backup.

### Hasil eksekusi (2026-10-18)

| Metrik | Hasil |
| :--- | ---: |
| Record terpetakan / terklasifikasi | **227 / 47** dari 274 |
| Status record | 166 `TERPETAKAN`, 7 `KONFLIK_TERSELESAIKAN`, 26 `VARIAN`, 43 `SALAH_SEGMENTASI`, 32 `BARU` |
| Sub-urusan | 145 `ADA_MASUKAN` (104 record + 41 hulu), 19 `TANPA_MASUKAN`, 0 `TIDAK_RELEVAN` |
| Bidang nol record | 3 (H, I, R) — semuanya punya bukti hulu |
| Katalog | 101 record: 32 `BARU`/30 kelompok, 26 `VARIAN`/20 target, 43 `SALAH_SEGMENTASI` |
| Disposisi BARU | 8 `DIUSULKAN_PRIORITAS`, 15 `DIUSULKAN`, 7 `PARKING_LOT` |
| Menggantung | 0 |
| Mutasi dataset | 0 |

## 5. Acceptance Criteria

- [x] **164/164** sub-urusan baseline memiliki status akhir + bukti.
- [x] Seluruh **274** record lampiran terpetakan atau terklasifikasi (nol menggantung).
- [x] Setiap usulan urusan/sub-urusan baru berstatus `BARU`/`VARIAN`/`SALAH_SEGMENTASI`
  dengan kutipan verbatim.
- [x] Konflik antar-sudut pandang didokumentasikan dan diselesaikan dengan aturan tertulis.
- [x] Nol mutasi dataset tanpa persetujuan eksplisit + backup.

## 5a. Artefak hasil

- Laporan: `storage/reports/gap_lampiran_uu23.md`
- Decision paper: `storage/reports/decision-paper-gap-lampiran-uu23.md`
- Rekonsiliasi: `storage/reports/rekonsiliasi_gap_lampiran_uu23.{json,csv,md}`
- Status sub: `storage/reports/status_sub_urusan_uu23.{json,csv,md}`
- Katalog: `storage/reports/katalog_usulan_lampiran_uu23.{json,csv,md}`
- Overlay keputusan: `storage/reports/gap_lampiran_uu23_keputusan.json`
- Bukti hulu: `storage/reports/gap_lampiran_uu23_bukti_hulu.json`
- Pemindaian hulu: `storage/reports/verifikasi_gap_lampiran_uu23_hulu.{json,md}`
- Skrip: `workspace/evaluasi-uu23-2014/scripts/{reconcile_gap_lampiran,verify_gap_lampiran,status_sub_urusan,catalog_usulan_lampiran,build_laporan_gap}.py`

## 6. Subtasks

- [x] TASK-220-A: Inventaris read-only (Fase 0).
- [x] TASK-220-B: Rekonsiliasi tiga sudut pandang (Fase 1).
- [x] TASK-220-C: Verifikasi gap 164/164 (Fase 2).
- [x] TASK-220-D: Katalog usulan baru (Fase 3).
- [x] TASK-220-E: Laporan & decision paper (Fase 4 — menunggu persetujuan owner).

## 7. Keputusan (DISETUJUI 2026-10-18)

| Kode | Keputusan | Konsekuensi |
| :--- | :--- | :--- |
| **D1** | **Strict** + status ketiga `TIDAK_RELEVAN` | Sub-urusan hanya dianggap gap bila nol record setelah verifikasi manual; yang memang tidak relevan diberi status eksplisit |
| **D2** | **Temuan + catatan singkat per bidang** | Tidak menyusun naskah kebijakan penuh |
| **D3** | **Katalog read-only** | Usulan baru tidak (belum) dijadikan perubahan skema |
| **D4** | **Markdown internal dulu** | Tidak ada publikasi kanal publik/HTML pada sesi ini |

Fase 1 dapat dimulai tanpa pertanyaan terbuka.

## 8. Dependensi

- Depends on: TASK-219 (selesai — dataset 787, P1 0).
- Terkait: TASK-206/207 (konformansi & metrik lampiran).
- Blocks: [TASK-221](TASK-221-atomisasi-hulu-gap-lampiran-uu23.md) (atomisasi hulu), [TASK-222](TASK-222-remediasi-salah-segmentasi-lampiran-uu23.md) (remediasi segmentasi), [TASK-223](TASK-223-katalog-usulan-baru-dan-resolver-uu23.md) (katalog + resolver).

## 9. Risiko & Mitigasi

| Risiko | Mitigasi |
| :--- | :--- |
| Gap palsu karena nama sub-urusan bervariasi | Rekonsiliasi 3 sudut pandang + verifikasi hulu |
| Usulan baru sebenarnya varian nomenklatur | Klasifikasi eksplisit + kutipan verbatim |
| Scope melebar ke seluruh revisi UU | Batasi ke 33 bidang/164 sub/274 record lampiran |
| Angka dilaporkan tanpa dasar | Semua angka berasal dari skrip read-only yang dapat dijalankan ulang |

## 10. Catatan

- Inventaris bersifat read-only; artefak di `storage/reports/`.
- Jalankan lewat `/home/aseps/MCP/.venv/bin/python`; tanpa `sudo`.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-18 | BACKLOG | Command Code Agent | Fase 0 selesai: baseline 33 bidang/164 sub; 274 record (181/44/49); pencocokan nama 152 terpetakan/122 tidak; 75 sub tanpa record; 7 bidang kosong; 11 nama bidang di luar baseline. Fase 1+ menunggu keputusan D1–D4. |
| 2026-10-18 | SIAP FASE 1 | Command Code Agent | D1–D4 disetujui: strict + `TIDAK_RELEVAN`; temuan + catatan per bidang; katalog read-only; markdown internal. Brief sesi: `workspace/evaluasi-uu23-2014/docs/sesi-gap-bidang-urusan-lampiran.md`. |
| 2026-10-18 | REVIEW OWNER | Command Code Agent | Fase 1–4 selesai. 274/274 record terpetakan/terklasifikasi; 164/164 sub berstatus (145 ADA: 104 record + 41 hulu; 19 TANPA; 0 TIDAK_RELEVAN). Tiga bidang nol record (H/I/R) terbukti punya bukti hulu. Katalog 101 record: 32 BARU/30 kelompok, 26 VARIAN, 43 SALAH_SEGMENTASI; 0 menggantung. Laporan + decision paper terbit. Audit `--strict` P1=0; nol mutasi dataset. |
| 2026-10-18 | TINDAK LANJUT | Command Code Agent | Owner menyetujui rekomendasi; tindak lanjut dipecah menjadi TASK-221 (atomisasi hulu), TASK-222 (remediasi 43 `SALAH_SEGMENTASI`), TASK-223 (katalog BARU + resolver). Brief: `workspace/evaluasi-uu23-2014/docs/sesi-22{1,2,3}-*.md`. |
