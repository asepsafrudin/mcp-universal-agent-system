# TASK-206: Remediasi Konformansi Atomik Ekstraksi Kewenangan UU 23/2014 (Gerbang Ketat ≥ 0.90)

**Dibuat:** 2026-10-16
**Status:** BACKLOG (Fase 1 selesai; **tahanan Fase 5 DILEPAS** oleh #29)
**Priority:** HIGH (P1 — prasyarat kelayakan model komparasi 3-tingkat; hasil TASK-205 = NO-GO)
**Assignee:** TBD
**Inisiatif:** Legal Regulatory Intelligence — Komparasi 3-Tingkat Kewenangan (Pusat/Provinsi/Kab-Kota)

**Target Komponen:**
- Dataset usulan (diperbaiki): `storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json` (+`.jsonl`)
- Skema: `config/schemas/sarmak_atomik.schema.json`
- Baseline & DB: `storage/reports/matriks_komparasi_lampiran_uu23.json`; tabel PG `uu23_lampiran_kewenangan*`
- Gerbang audit: `scripts/audit_atom_lampiran_uu23.py` (dari TASK-205)
- Laporan referensi: `storage/reports/audit_konformansi_atom_lampiran_uu23.md`

---

## 1. Latar Belakang & Justifikasi

TASK-205 menetapkan **NO-GO**: model komparasi atomik `(bidang, sub-urusan, tingkat)` belum layak dibangun karena ekstraksi `kewenangan_*` belum setia pada naskah asli. Bukti faktual:

| Metrik | Nilai |
| :--- | :---: |
| Konformansi ketat vs naskah asli | **30.7%** (43/140 atom komparabel) |
| Konformansi longgar (kutipan sebagian ≥80% token) | **54.3%** (76/140) |
| Level drift | 4 kasus |
| Baseline JSON ↔ PG tak sinkron | 11 atom |
| Record lampiran tak terpetakan ke sub-urusan resmi | 116 / 297 |

Akar masalah: field `kewenangan_*` sering memuat **rumusan usulan/kajian bebas** (bukan salinan sel naskah asli), sering **kosong/placeholder non-standar**, dan kadang **tertukar tingkat**. Task ini adalah remediasi wajib sebelum model dibangun.

---

## 2. Tujuan

Menaikkan konformansi atomik hingga **target gerbang konformansi ketat ≥ 0.90** (per tingkat & keseluruhan) melalui perbaikan sumber ekstraksi, normalisasi, mitigasi drift, dan sinkronisasi baseline — lalu membuktikannya dengan menjalankan ulang `scripts/audit_atom_lampiran_uu23.py`.

---

## 3. Ruang Lingkup

**Termasuk:** klasifikasi & pelabelan ulang field `kewenangan_*`; normalisasi placeholder; penanganan sel kosong; mitigasi level drift + bucket `tingkat_tidak_spesifik`; sinkronisasi 11 atom JSON↔PG; re-run audit sebagai gerbang.

**Di luar lingkup:** pembangunan model komparasi 3-tingkat itu sendiri (task terpisah, hanya dibuat bila gerbang lulus); re-ekstraksi massal dari PDF sumber *bila* terbukti perlu (diputuskan pada Fase 1 dan dapat menjadi task turunan).

---

## 4. Rencana Kerja Bertahap (chunking <300 baris diff; tiap fase bergate)

### Fase 1 — Audit Klasifikasi Sumber `kewenangan_*` (read-only) — SELESAI 2026-10-17
- [x] 1.1 Tulis `scripts/classify_kewenangan_sources.py`: untuk tiap sel terisi, klasifikasikan menjadi `KUTIPAN_VERBATIM` (konforman dgn baseline) vs `RUMUSAN_USULAN` (menyimpang) vs `PLACEHOLDER` vs `KOSONG`.
- [x] 1.2 Kuantifikasi sebaran kelas per tingkat & per instansi sumber; daftarkan sel `RUMUSAN_USULAN` yang perlu re-ekstraksi/re-label.
- **Gate Fase 1:** laporan klasifikasi (`storage/reports/klasifikasi_sumber_kewenangan_uu23.md`) + keputusan: (a) cukup re-label/normalisasi, atau (b) perlu re-ekstraksi dari dokumen sumber (task turunan).
- **Hasil:** klasifikasi **891 sel** = 61/42/271/182/48/287; proyeksi re-label **140 → 74 / 56,8%**;
  keputusan = metrik gerbang didefinisikan ulang → **TASK-207** (keputusan #20, kini **#29**).

### Fase 2 — Normalisasi Placeholder & Penanganan Sel Kosong (mutasi dataset)
- [ ] 2.1 Standarkan deteksi placeholder (`-`, `—`, `tetap`, `dihapus`, `tidak ada usulan penyesuaian`, dll.) → perlakukan sebagai kosong secara eksplisit (bukan diam-diam `BEDA`).
- [ ] 2.2 Reduksi sel `TAK_ADA_DI_EKSTRAKSI` yang sebenarnya berisi (perbaiki pemetaan bila ada salah tarik); tandai sel yang benar-benar nihil.
- [ ] 2.3 Backup `.bak` sebelum tulis ulang master; sediakan mode dry-run default + `--apply`.
- **Gate Fase 2:** master tersinkron skema & lint bersih; skor cakupan & konformansi dilaporkan ulang.

### Fase 3 — Mitigasi Level Drift & Bucket `tingkat_tidak_spesifik` (mutasi dataset + skema)
- [ ] 3.1 Tambah bucket `tingkat_tidak_spesifik` pada `config/schemas/sarmak_atomik.schema.json` (enum `target_tingkat` opsional) untuk usulan yang tak menyebut tingkat spesifik.
- [ ] 3.2 Relabel record yang terdeteksi drift/ambigu ke bucket tsb; benahi 4 kasus drift TASK-205.
- [ ] 3.3 Validasi skema (`scripts/lint_sarmak_atomik.py`) tetap hijau.
- **Gate Fase 3:** drift turun mendekati nol; skema & lint hijau.

### Fase 4 — Sinkronisasi Baseline JSON ↔ PostgreSQL (mutasi DB/baseline)
- [ ] 4.1 Rekonsiliasi 11 atom tak sinkron (JSON punya teks, DB menandai kosong) — tentukan sumber otoritatif, terapkan koreksi dengan backup.
- [ ] 4.2 Verifikasi ulang `count(*)` = 492 baris & distribusi 164/164/164 + `mismatch presence = 0`.
- **Gate Fase 4:** integritas baseline 100% (0 mismatch).

### Fase 5 — Re-run Audit Gerbang & Laporan **(TAHANAN DILEPAS — keputusan #29)**
> **Tahanan dilepas 2026-10-17** setelah **TASK-207** selesai: gate M2 berlaku
> (quote-fidelity **100,0%**, 75/75; skenario terburuk **97,3%**) — lihat
> [`docs/keputusan-gerbang-m2.md`](../../workspace/evaluasi-uu23-2014/docs/keputusan-gerbang-m2.md).
> Fase 5 boleh dijalankan dengan metrik M2; Fase 2–4 tetap disarankan untuk higiene data.
- [ ] 5.1 Jalankan `scripts/audit_atom_lampiran_uu23.py --phase 3` pasca-remediasi.
- [ ] 5.2 Terbitkan laporan gerbang baru; bandingkan sebelum/sesudah (ketat 30.7% → target ≥ 0.90).
- [ ] 5.3 Keputusan akhir: bila lulus → ajukan task implementasi model komparasi 3-tingkat; bila gagal → identifikasi blokir & rencana re-ekstraksi.
- **Gate Fase 5:** laporan gerbang + keputusan tertulis; TASK-206 ditutup atau dibuka task turunan.

---

## 5. Acceptance Criteria (Definisi Selesai)

- [x] Sebaran kelas sumber `kewenangan_*` terdokumentasi (Fase 1) sebagai dasar keputusan remediasi.
- [ ] Placeholder non-standar & sel kosong ditangani eksplisit; jumlah `TAK_ADA_DI_EKSTRAKSI` akurat.
- [ ] Level drift (TASK-205: 4) turun mendekati nol; bucket `tingkat_tidak_spesifik` tersedia di skema.
- [ ] Baseline JSON↔PG 0 mismatch (dari 11); `count(*)` = 492 tetap terjaga.
- [ ] **Konformansi ketat ≥ 0.90** per tingkat & keseluruhan pada re-run audit (bukti output script dikutip).
      **Revisi 2026-10-16 (keputusan #20):** scope = **seluruh 297 record `LAMPIRAN_URUSAN` (492 atom)** —
      **bukan** "7/8 dokumen" (skrip gerbang memang tidak membaca manifest); dan `%SAMA` dihitung
      **hanya atas kelas `VERBATIM` + `TIDAK_BERUBAH`**. Metrik lama (semua 140 atom) terbukti tidak
      tercapai: proyeksi terbaik 56,8%. Metrik baru dikerjakan di **TASK-207**.
- [ ] Semua mutasi data memakai backup `.bak` + mode dry-run/`--apply`, dan **tidak** dijalankan tanpa persetujuan eksplisit pemilik.
- [ ] `make gate` hijau (lint + test + hooks + tasks + global-rules).

## 6. Subtasks

- [x] TASK-206-A: Audit & klasifikasi sumber `kewenangan_*` (Fase 1).
- [ ] TASK-206-B: Normalisasi placeholder & penanganan sel kosong (Fase 2).
- [ ] TASK-206-C: Mitigasi level drift & bucket `tingkat_tidak_spesifik` (Fase 3).
- [ ] TASK-206-D: Sinkronisasi baseline JSON↔PG (Fase 4).
- [ ] TASK-206-E: Re-run audit gerbang & laporan keputusan (Fase 5).

## 7. Dependensi

- Depends on: `TASK-205` (audit konformansi — **selesai**, keputusan NO-GO).
- Depends on (khusus **Fase 5**): **TASK-207** — redefinisi metrik gerbang. Fase 5 ditahan sampai selesai.
- Blocks: task implementasi model komparasi 3-tingkat (belum dibuat — hanya bila gerbang lulus).

## 8. Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Mutasi dataset/DB produksi merusak data | Backup `.bak` + dry-run default + persetujuan eksplisit; read-only untuk audit (Fase 1). |
| Target ketat ≥0.90 tak realistis tanpa re-ekstraksi | Fase 1 memutuskan lebih dulu; bila perlu, buka task turunan re-ekstraksi (LLM/OCR dokumen sumber). **Sudah terjadi (2026-10-16):** Fase 1 membuktikan metrik lama tak tercapai → metrik didefinisikan ulang di **TASK-207** (keputusan #20) |
| Placeholder didefinisikan terlalu agresif (teks valid terbuang) | Daftar placeholder eksplisit & teruji; audit sampel sebelum `--apply`. |
| Skema berubah → konsumen (`generate_matriks_komparasi_redline_v4.py`) rusak | Field baru opsional (backward-compatible); jalankan generator + lint skema sebagai regresi. |
| Cakupan data berubah saat task berjalan | Bekukan snapshot dataset & catat hash input di laporan tiap fase. |

## 9. Konteks Sesi Sebelumnya (mulai bersih)

Artefak TASK-205 yang **dapat dipakai ulang** (jangan dibangun ulang):
- Gerbang audit: `scripts/audit_atom_lampiran_uu23.py` (`--phase 1|2|3`); hasil: `storage/reports/audit_konformansi_atom_lampiran_uu23.{json,md}`.
- Resolver join: `generate_matriks_komparasi_redline_v4.py` (`resolve_bidang`, `lookup_sub`).
- Normalisasi/placeholder: `gm.strip_html`, `gm.norm_key`, `gm.meaningful`, `gm.PLACEHOLDERS` (tambahan `blank()` & `token_coverage()` di script TASK-205).
- Mutasi dataset ber-backup (teladan): `scripts/audit_reklasifikasi_lampiran.py` (dry-run + `--apply`, `.bak`).
- Laporan gaya repo: `storage/reports/audit_konformansi_atom_lampiran_uu23.md`.

Catatan: dataset master memiliki 837 record (454 batang tubuh, 297 lampiran, 86 kajian). Fokus remediasi = 297 `LAMPIRAN_URUSAN`.

## Catatan

- **Task ini MENULIS** ke dataset/skema/DB (berbeda dari TASK-205 yang read-only). Setiap fase mutasi **wajib** dry-run + backup + persetujuan eksplisit pemilik sebelum `--apply`.
- Ikuti gate verifikasi `.agents/workflows/task-management-system.md` sebelum menyatakan tiap fase selesai.
- Jalankan lewat `.venv/bin/python`.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-16 | BACKLOG | Command Code Agent | Task dibuat atas permintaan pemilik, menindaklanjuti rekomendasi NO-GO TASK-205 |
| 2026-10-17 | BACKLOG | Command Code Agent | **Fase 1 ditandai selesai** (artefak `classify_kewenangan_sources.py` + laporan, 891 sel = 61/42/271/182/48/287). **Tahanan Fase 5 DILEPAS** oleh keputusan **#29** setelah TASK-207 selesai: gate M2 quote-fidelity **100,0%** (75/75; terburuk 97,3%). Fase 5 dapat dimulai; Fase 2–4 tetap untuk higiene data. |
