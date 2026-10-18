# TASK-218: Analisis & Pemetaan Residu Bagian III Matriks Redline UU 23/2014

**Dibuat:** 2026-10-17  
**Status:** SELESAI (Gate 4) — terbit 2026-10-18  
**Priority:** HIGH  
**Assignee:** TBD  
**Inisiatif:** Evaluasi UU 23/2014 — Pemetaan Residu Batang Tubuh

**Target Komponen:**
- Matriks terbit: `storage/reports/arsip_html_publik/matriks-komparasi-perubahan-uu23-redline.html`
  (anchor `#bagian-iii-apendiks-residu-usulan-terkait-bab-belum-terpetakan-ke-pasal`)
- Residu JSON: `storage/reports/matriks_komparasi_residu_v4.json`
- Master: `storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json`
- Baseline pasal: `storage/reports/uu23_2014_naskah_asli.json`
- Generator matriks: `workspace/korespondensi-server/scripts/generate_matriks_komparasi_redline_v4.py`
- Inventaris sesi: `workspace/evaluasi-uu23-2014/storage/reports/task-218-inventaris-residu.{csv,json}`

---

## 1. Latar Belakang

Matriks redline sudah terbit dengan **802 record**: 203 Bagian I, 274 Bagian II,
83 Bagian II-C, dan **242 Bagian III (residu)**. Seluruh 242 residu bertarget
`BATANG_TUBUH`, tetapi belum terpetakan ke nomor pasal sehingga diparkir di
Apendiks Residu.

Inventaris awal (read-only, 2026-10-17):

| Klasifikasi awal | Jumlah | Arti |
| :--- | ---: | :--- |
| `EXPLICIT_PASAL` | **13** | teks sudah menyebut `Pasal N`; kandidat kuat |
| `BAB_ONLY` | **77** | hanya indikasi BAB; perlu diturunkan ke pasal |
| `NO_LOCUS` | **103** | tanpa lokus eksplisit; perlu analisis substantif |
| `NO_OP` | **49** | `TETAP_DIPERTAHANKAN` / tidak ada usulan perubahan |
| **Total** | **242** | 29 tanpa `rujukan_pasal` |

Sebaran dokumen terbesar: Kalbar 37, Gunungkidul 32, Tapanuli Tengah 28,
Jatim 23, Sulawesi Selatan 20, Madiun 16, Bandung 14, Natuna 11, Bali 10.

## 2. Tujuan

Menentukan disposisi dan pemetaan setiap record residu ke pasal/ayat UU 23/2014
(atau klasifikasi resmi lain), lalu menurunkan jumlah residu tanpa kehilangan
kutipan dan tanpa mengubah record di luar scope.

## 3. Ruang Lingkup

**Termasuk:** 242 record `BATANG_TUBUH` di `matriks_komparasi_residu_v4.json`;
triase, pemetaan `rujukan_pasal`/`naskah_asli_ref`, regenerasi matriks, verifikasi,
publikasi bergerbang.

**Di luar lingkup:** re-ekstraksi dokumen, record `LAMPIRAN_URUSAN`/`KAJIAN_NARATIF`,
perubahan model komparasi, penambahan dokumen baru.

## 4. Acceptance Criteria

- [x] **242/242** record memiliki disposisi: `MAPPED_PASAL`, `MAPPED_BAB`,
  `NO_OP`, `OUT_OF_SCOPE`, atau `AMBIGUOUS` (dengan alasan).
- [x] Setiap `MAPPED_PASAL` punya `rujukan_pasal` eksplisit + kutipan bukti;
  multi-target didokumentasikan.
- [x] `NO_OP` dan `OUT_OF_SCOPE` tidak dipaksa masuk pasal; alasannya tercatat.
- [x] Master + skema + linter hijau; diff hanya menyentuh record residu yang disetujui.
- [x] Matriks diregenerasi; residu turun terukur; 99/99 Jatim, PII 0, arsip = publik.
- [x] Publikasi hanya setelah Gate 4 dan persetujuan pemilik.

## Subtasks

- [x] TASK-218-A: Fase 0 — inventaris read-only + klasifikasi awal
- [x] TASK-218-B: Fase 1 — triase P1 (pasal eksplisit) & P2 (BAB saja)
- [x] TASK-218-C: Fase 2 — keputusan aturan pemetaan + triase P3/P4
- [x] TASK-218-D: Fase 3 — terapkan pemetaan + regenerasi + lint/diff
- [x] TASK-218-E: Fase 4 — verifikasi + publikasi bergerbang

## 5. Rencana Kerja Bertahap (tiap fase bergate)

### Fase 0 — Inventaris read-only (SELESAI 2026-10-17)
- [x] 0.1 Klasifikasi awal 242 record (pasal/BAB/nolokus/no-op).
- [x] 0.2 Ekstrak kandidat `Pasal N` dari seluruh field teks.
- [x] 0.3 Simpan CSV/JSON inventaris; belum ada mutasi.
- **Gate 0:** inventaris 242 baris disetujui.

### Fase 1 — Triase P1 & P2 (SELESAI 2026-10-18)
- [x] 1.1 P1: verifikasi 13 record berpasal eksplisit; kunci `rujukan_pasal`.
- [x] 1.2 P2: 77 record BAB-only; turunkan ke pasal/ayat dengan bukti kutipan.
- [x] 1.3 Tandai multi-target dan konflik pasal.
- **Gate 1:** P1+P2 tuntas; setiap mapping punya bukti.

### Fase 2 — Keputusan aturan & triase P3/P4 (SELESAI 2026-10-18)
- [x] 2.1 Putuskan D1–D5 (lihat §6).
- [x] 2.2 P3: 103 record tanpa lokus → pasal, out-of-scope, atau ambiguous.
- [x] 2.3 P4: 49 no-op → pertahankan di residu dengan label `NO_OP`.
- **Gate 2:** aturan final + 242/242 disposisi.

### Fase 3 — Terapkan & regenerasi (SELESAI 2026-10-18)
- [x] 3.1 Patch `rujukan_pasal` pada 112 record disetujui.
- [x] 3.2 Regenerasi residu + matriks; diff per record.
- [x] 3.3 Lint master/skema/batch; 99/99 Jatim; PII 0.
- **Gate 3:** diff terbatas; tidak ada record hilang; residu 242 → 130.

### Fase 4 — Verifikasi & publikasi (SELESAI 2026-10-18)
- [x] 4.1 Backup + publish public/arsip.
- [x] 4.2 Checklist Jatim `html_line` disegarkan.
- [x] 4.3 Verifikasi HTTP 200, arsip = publik, PII 0.
- **Gate 4:** semua bukti terbit; rollback tersedia.

## 6. Keputusan yang Diminta (sebelum Fase 1 eksekusi)

- **D1 — Granularitas:** `Pasal` saja, `Pasal + ayat`, atau `Pasal` + `naskah_asli_ref`.
- **D2 — No-op:** tetap di Bagian III, pindah ke daftar “Tetap Dipertahankan”,
  atau keluarkan dari matriks (dengan catatan).
- **D3 — Multi-target:** satu pasal utama + daftar pasal terkait, atau pecah record.
- **D4 — Out-of-scope:** pertahankan di residu dengan label, atau pindah ke Apendiks
  “di luar UU 23”.
- **D5 — Publikasi:** publish langsung setelah Gate 3, atau tahan untuk verifikasi visual.

## 7. Risiko & Mitigasi

| Risiko | Mitigasi |
| :--- | :--- |
| Pemetaan pasal salah | Bukti kutipan + baseline `uu23_2014_naskah_asli.json`; gate per record |
| Scope melebar | Batasi 242 record; jangan sentuh Lampiran/Kajian |
| Multi-target terlewat | Kolom `pasal_terkait`; tandai konflik |
| Line shift Jatim | Checklist `html_line` baru; CSV lama dibackup |
| Publikasi sampah | Gate 4 + rollback `storage/backups/` |

## 8. Catatan

- Inventaris awal dan triase bersifat read-only; mutasi pada Fase 3 (115 `rujukan_pasal`) dan koreksi audit (13 record).
- Matriks terbit 2026-10-18: Bagian I 317 · II 274 · II-C 83 · III 128 = 802.
- Koreksi audit 2026-10-18: 13 record (12 Natuna + `KL-13-005`); 4 `AMBIGUOUS` selesai.
- Sesi terarah: `workspace/evaluasi-uu23-2014/docs/sesi-analisis-residu-bagian-iii.md`.
- Laporan lengkap: `workspace/evaluasi-uu23-2014/storage/reports/task-218-laporan-fase3.md`.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-17 | BACKLOG | agent | Task dibuat; Fase 0 inventaris 242 record selesai (read-only) |
| 2026-10-18 | FASE 3 SELESAI | agent | D1–D5 disetujui; 242/242 disposisi; 112 patch `rujukan_pasal`; residu 242→130; lint/PII/Jatim hijau; publikasi ditahan |
| 2026-10-18 | SELESAI | agent | Gate 4: publish public/assets + arsip; HTTP 200; arsip `<main>` = publik; PII 0; 99/99 Jatim |
| 2026-10-18 | KOREKSI AUDIT | agent | 13 record diperkaya; 4 AMBIGUOUS selesai; residu 130→128; Bagian I 317 |
