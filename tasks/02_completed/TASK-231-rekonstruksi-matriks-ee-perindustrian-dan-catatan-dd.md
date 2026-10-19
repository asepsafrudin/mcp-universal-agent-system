# TASK-231: Rekonstruksi Matriks EE Perindustrian & Rekonsiliasi Catatan DD (08-178)

**Dibuat:** 2026-10-19
**Status:** COMPLETED
**Priority:** HIGH
**Assignee:** Command Code Agent
**Inisiatif:** Evaluasi UU 23/2014 — Perbaikan Kualitas Ekstraksi
**Terkait:** [TASK-230](../02_completed/TASK-230-rekonstruksi-pengelolaan-hutan-08-094-baseline-bb.md), [TASK-229](../02_completed/TASK-229-reklasifikasi-fragmen-lanjutan-m-bb-sulsel.md), [TASK-226](../02_completed/TASK-226-rekonsiliasi-matriks-catatan-pokok-masalah-uu23.md)

---

## 1. Latar Belakang

Sampling visual EE Perindustrian menemukan `SARM-DAERAH-08-178` (catatan “Pada Lampiran,
Pembagian Urusan … pada”) yang terpotong dan salah section. Penelusuran PDF Sulawesi Selatan
halaman 106–117 menunjukkan tiga masalah terpisah:

1. **Matriks EE terpotong/missing**:
   - Baris 5 `08-116` berhenti di “Tenaga kerja industri;”.
   - Baris 6 `Infrastruktur Industri` **tidak memiliki record**; source markdown semua “-”.
   - Baris 7 `08-117` berhenti di “menerbitkan aturan”.
   - Baris 8 `08-118` berhenti di “Industri nasional dan”.
   - Ada penanda “Penambahan Sub Urusan” yang tidak terekstrak.
2. **Catatan DD salah tempat**:
   - `08-178` adalah catatan DD Perdagangan halaman 133 (bukan EE), terpotong di “pada”.
   - Note 1 (Perizinan Pendaftaran Perusahaan) substansinya sudah ada di `08-110`.
   - Note 2 (Pengembangan Ekspor) substansinya sudah ada di `08-111`; note 2 tidak menjadi record.
3. **Entity guard blind spot**:
   - `_ROW_MARKER_RE` menuntut `1.`/`1)`, sedangkan tabel M/BB/EE memakai `| 1 |`.
   - Guard hanya menemukan 5 label untuk dok 08; “Infrastruktur Industri” yang hilang tidak terdeteksi.

## 2. Tujuan

1. Rekonstruksi matriks EE baris 1–10 dari PDF halaman 106–117.
2. Perbaiki record `08-116/117/118`; buat record untuk `Infrastruktur Industri` bila disetujui.
3. Rekonsiliasi catatan DD: `08-178` → `DIGABUNG` ke `08-110`; note 2 ke `08-111`.
4. Perbaiki entity guard agar tabel bernomor `| 1 |` ikut diperiksa.
5. Regenerasi render/publikasi/arsip/manifest dan rekonsiliasi angka turunan.

## 3. Ruang Lingkup

**Termasuk:**
- Rekonstruksi teks EE baris 5–10 + “Penambahan Sub Urusan”.
- Perbaikan record `08-116/117/118`; keputusan record baru Infrastruktur Industri.
- Rekonsiliasi `08-178` dan catatan DD 1–2 ke `08-110/111`.
- Perbaikan guard + manifest expected-entity dok 08.
- Re-baseline Markdown/HTML/publikasi/arsip/manifest + refresh snapshot.

**Di luar lingkup:**
- Section lain, `08-170..177`, `08-178` sebagai `FRAGMEN`.
- Menghapus record.
- Menambah sub-urusan di luar bukti PDF.

## 4. Fase Kerja

### Fase 0 — Audit read-only (SELESAI)
- [x] 0.1 Ekstraksi PDF EE halaman 106–117.
- [x] 0.2 Bandingkan 10 baris EE dengan source markdown + master.
- [x] 0.3 Audit catatan DD 1–2 dan `08-178`.
- [x] 0.4 Audit entity guard (`_ROW_MARKER_RE`, label coverage).
- [x] 0.5 Tulis inventaris keputusan.
- **Gate 0:** owner menjawab D1–D6 + token; 0 baris tanpa disposisi.

### Fase 1 — Skema/guard + script dry-run
- [x] 1.1 Perbaiki guard dan tambah manifest expected-entity.
- [x] 1.2 Buat script rekonstruksi EE + rekonsiliasi DD (dry-run default).
- [x] 1.3 Verifikasi token a–k/Infrastruktur/note 1–2.
- **Gate 1:** diff terbatas; 0 teks lain hilang; test lulus.

### Fase 2 — Apply
- [x] 2.1 Backup master/baseline/source.
- [x] 2.2 Apply record/teks/record baru/status DIGABUNG.
- [x] 2.3 Rekonsiliasi counts (787 → 788/789 sesuai D2).
- **Gate 2:** semua entitas EE terwakili; guard 0; 0 teks hilang.

### Fase 3 — Regenerasi & publikasi
- [x] 3.1 Regenerasi Markdown/HTML/publikasi/arsip/manifest.
- [x] 3.2 Verifikasi EE 10 baris + Infrastruktur; 08-178 tidak lagi baris EE.
- [x] 3.3 G 21/9; PII 0; publik = arsip.
- **Gate 3:** publik = arsip; manifest cocok.

### Fase 4 — Laporan & gate repo
- [x] 4.1 Laporan + manifest apply.
- [x] 4.2 Status task & papan task.
- [x] 4.3 `make tasks-check`, `make lint`, linter skema, test.
- **Gate 4:** semua hijau.

## 5. Acceptance Criteria

- [x] Matriks EE 10 baris terwakili; baris 5/7/8 lengkap; baris 6 memiliki record.
- [x] “Penambahan Sub Urusan” memiliki disposisi tertutup.
- [x] `08-178` `DIGABUNG` ke `08-110`; catatan DD 1–2 tersimpan.
- [x] Guard menangkap tabel `| 1 |`; 0 entitas EE hilang.
- [x] Tidak ada teks lama hilang; record lain 0 berubah.
- [x] Counts direkonsiliasi dan didokumentasikan (787 + record baru).
- [x] G 21/9; PII 0; publik = arsip; `make tasks-check` + `make lint` hijau.

## 6. Gate 0 — keputusan owner

| Kode | Pertanyaan | Rekomendasi |
| :--- | :--- | :--- |
| D1 | Cakupan | Rekonstruksi EE + rekonsiliasi DD 08-178; section lain diparkir |
| D2 | Record baru | Tambah `Infrastruktur Industri` (dan sub-urusan baru bila valid); total 787→788/789 |
| D3 | ID record baru | `SARM-DAERAH-08-179` (Infrastruktur), `08-180` bila “Penambahan Sub Urusan” valid |
| D4 | Semantik 08-178 | `DIGABUNG` ke `08-110`; note 2 → `pokok_masalah` `08-111`; record tidak dihapus |
| D5 | Guard + re-baseline | Perbaiki `_ROW_MARKER_RE` + expected-entity; regenerasi seluruh artefak |
| D6 | Token | `SETUJU TASK-231 <token>`; tanpa token berhenti di Gate 0 |

## 7. Risiko & Mitigasi

| Risiko | Mitigasi |
| :--- | :--- |
| Penambahan record mengubah counts | Keputusan owner D2/D3 + rekonsiliasi seluruh angka |
| Teks PDF tidak verbatim | Verifikasi token + backup + diff |
| Guard false positive | Uji tabel `| 1 |` + manifest expected-entity |
| 08-178 salah merge | Bukti PDF halaman 106 + matrix 08-110/111 |
| ID baru bertabrakan | Cek 787 ID + manifest ID |

## 8. Catatan

- Fase 0 read-only; tidak ada mutasi master/baseline/source/render.
- Tanpa `sudo`; Python lewat `/home/aseps/MCP/.venv/bin/python`.
- Approval owner untuk Fase 0: “siapkan task 231 mulai dari fase 0”.
- Token apply belum ada; sesi berhenti di Gate 0.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-19 | ACTIVE | Command Code Agent | Fase 0 read-only selesai; inventaris EE/DD/guard; menunggu Gate 0. |
| 2026-10-19 | COMPLETED | Command Code Agent | **Selesai (token `SETUJU TASK-231 <token>`).** EE direkonstruksi 10 baris: 08-116/117/118 dilengkapi; 08-179 Infrastruktur ditambah; 08-115..120 dikembalikan ke LAMPIRAN; 08-113 bidang dikoreksi; baseline baris 1–3 diperbaiki; 08-178 DIGABUNG ke 08-110 + note 2 ke 08-111; guard `| 1 |` + expected-entity manifest. Counts **788/776/4/8**; target 444/269/63; 0 record lain berubah; entity guard 0; EE 10 baris/7 warning; G 21/9; HTML publik = arsip `d454b264…`; PII 0; snapshot disegarkan; gate repo hijau. |

---

> **Catatan lanjutan (TASK-232, 2026-10-19):** 10 record naratif KL-07 (Kemnaker)
> dipindahkan dari `LAMPIRAN_URUSAN` ke `KAJIAN_NARATIF`. Angka pada laporan ini
> (G 21/9; target 444/269/63; lampiran 281/269) adalah kondisi **saat TASK-231**.
> Kondisi terkini: G **11/7**; target **444/259/73**; lampiran **271/259**;
> total/aktif tetap **788/776** (4 DIGABUNG, 8 FRAGMEN).
