# TASK-221: Atomisasi Hulu Gap Lampiran UU 23/2014 (41 Sub Prioritas)

**Dibuat:** 2026-10-18
**Status:** BACKLOG
**Priority:** HIGH
**Assignee:** TBD
**Inisiatif:** Evaluasi UU 23/2014 — Tindak Lanjut TASK-220
**Terkait:** [TASK-220](../04_backlog/TASK-220-analisis-gap-bidang-urusan-lampiran-uu23.md) (analisis gap), [TASK-219](../02_completed/TASK-219-remediasi-fragmen-record-master-sarm.md) (integritas record), [TASK-206](../04_backlog/TASK-206-remediasi-konformansi-atomik-uu23.md) (konformansi)

**Target Komponen:**
- Status sub: `storage/reports/status_sub_urusan_uu23.json` (41 sub `ADA_MASUKAN` dengan bukti hulu)
- Bukti hulu: `storage/reports/gap_lampiran_uu23_bukti_hulu.json`
- Katalog: `storage/reports/katalog_usulan_lampiran_uu23.json`
- Staging (baru): `storage/processed/saran_masukan_atomik/staging/atomisasi_uu23/`
- Master (READ-ONLY sampai disetujui): `storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json`

---

## 1. Latar Belakang

TASK-220 menemukan **41 sub-urusan** yang sudah memiliki bukti di markdown hulu tetapi **belum menjadi record master**. Gap ini bukan ketiadaan masukan, melainkan gap atomisasi. Prioritas tertinggi: Pekerjaan Umum (9 sub dari matriks 10 sub Kementerian PU), Pangan (4 sub dari matriks Badan Pangan Nasional), dan Kependudukan/KB (2 sub dari Kajian BKKBN).

## 2. Tujuan

1. Mengubah bukti hulu prioritas menjadi **staging record atomik** yang lengkap, unik, dan berprovenans.
2. Menyiapkan paket intake (dry-run diff) sebelum menyentuh master.
3. Menutup 41 sub `ADA_MASUKAN / HULU` menjadi record master **hanya setelah persetujuan eksplisit**.

## 3. Ruang Lingkup

**Termasuk:** 41 sub prioritas pada status Fase 2 TASK-220; ekstraksi ulang terbatas pada bagian hulu yang relevan; staging JSONL; dry-run diff; paket persetujuan.

**Di luar lingkup:** perubahan skema Lampiran; pembuatan sub-urusan baru (katalog TASK-223); remediasi record `SALAH_SEGMENTASI` (TASK-222); re-ekstraksi seluruh dokumen; publikasi kanal publik.

## 4. Rencana Kerja Bertahap

### Fase 0 — Skema staging & dedupe (read-only)
- [ ] 0.1 Tetapkan skema staging: `id_usulan`, `kategori_sumber`, `asal_instansi`, `dokumen_sumber`, `halaman_sumber`, `target_uu23=LAMPIRAN_URUSAN`, `bidang_urusan`, `sub_bidang_urusan`, `sub_urusan_baseline`, `bunyi_rekomendasi_saran`, `usulan_norma_baru`, `kewenangan_pusat/provinsi/kab_kota`, `kutipan_verbatim`, `sumber_bukti`.
- [ ] 0.2 Tetapkan aturan ID staging dan kunci dedupe (dokumen + halaman + hash kutipan).
- [ ] 0.3 Buat pemeriksa kelengkapan + validator kutipan verbatim.
- **Gate 0:** skema dan validator tersedia; nol mutasi.

### Fase 1 — Prioritas 1: Pekerjaan Umum + Pangan (13 sub)
- [ ] 1.1 Atomisasi 9 sub C dari matriks 10 sub Kementerian PU.
- [ ] 1.2 Atomisasi 4 sub I dari matriks Badan Pangan Nasional.
- **Gate 1:** 13/13 sub punya staging record lengkap; kutipan cocok dengan sumber; nol duplikat.

### Fase 2 — Prioritas 2: Kependudukan/KB + PPA + Penanaman Modal (14 sub)
- [ ] 2.1 Atomisasi 2 sub N dari Kajian BKKBN.
- [ ] 2.2 Pecah 6 sub H dari bukti kolektif Bappenas/Sulsel menjadi per sub.
- [ ] 2.3 Pecah 6 sub R dari bukti kolektif Bali menjadi per sub.
- **Gate 2:** 14/14 sub berstatus `TERATOMISASI` atau `TIDAK_DAPAT_DIPECAH` dengan alasan tertulis.

### Fase 3 — Prioritas 3: Kearsipan, Sosial, Kesehatan, Perhubungan, Perpustakaan, Pertanian, Kebudayaan, Tramtibum, Koperasi (14 sub)
- [ ] 3.1 Atomisasi X (3), F (2), B (2), O (1), W (1).
- [ ] 3.2 Atomisasi AA (1), V (1), E (2), Q (1).
- **Gate 3:** 14/14 sub teratomisasi atau beralasan; coverage 41/41 akuntabel.

### Fase 4 — Paket intake (dry-run)
- [ ] 4.1 Jalankan diff staging vs master: record baru, potensi duplikat, konflik ID.
- [ ] 4.2 Hitung delta coverage 164 sub dan dampak matriks.
- [ ] 4.3 Susun paket persetujuan owner (ringkasan + sampel kutipan + daftar record).
- **Gate 4:** 41/41 sub akuntabel; 0 duplikat; owner menyetujui paket.

### Fase 5 — Apply (hanya setelah persetujuan)
- [ ] 5.1 Backup master bertimestamp.
- [ ] 5.2 Apply staging dengan `--apply`.
- [ ] 5.3 Audit `--strict` P1=0; rekon matriks; laporan sebelum/sesudah.
- **Gate 5:** master bertambah sesuai paket; P1=0; nol kehilangan record lama.

## 5. Acceptance Criteria

- [ ] 41/41 sub prioritas berstatus `TERATOMISASI` atau `TIDAK_DAPAT_DIPECAH` dengan alasan.
- [ ] Setiap staging record punya kutipan verbatim, instansi, dokumen, halaman, bidang, dan sub.
- [ ] Nol duplikat ID/kutipan; nol record lama berubah sebelum Fase 5.
- [ ] Dry-run diff disetujui owner sebelum apply.
- [ ] Audit `--strict` P1=0 setelah apply; rekon 787 + delta.
- [ ] Nol mutasi tanpa backup + persetujuan eksplisit.

## 6. Subtasks

- [ ] TASK-221-A: Skema staging + validator.
- [ ] TASK-221-B: Atomisasi C + I.
- [ ] TASK-221-C: Atomisasi N + H + R.
- [ ] TASK-221-D: Atomisasi X/F/B/O/W/AA/V/E/Q.
- [ ] TASK-221-E: Paket intake + dry-run + apply.

## 7. Dependensi

- Depends on: TASK-220 (selesai — status 164/164 + bukti hulu).
- Blocks: regenerasi matriks setelah intake disetujui.

## 8. Risiko & Mitigasi

| Risiko | Mitigasi |
| :--- | :--- |
| Ekstraksi berlebihan / duplikat | Kunci dedupe + dry-run diff + sampel audit |
| Kehilangan provenans | Wajib dokumen+halaman+kutipan verbatim per record |
| Bukti kolektif H/R dipaksakan per sub | Status `TIDAK_DAPAT_DIPECAH` + alasan, bukan mengarang |
| Mutasi tanpa persetujuan | Fase 0–4 read-only; Fase 5 hanya setelah gate owner |
| Scope melebar ke seluruh dokumen | Batasi pada 41 sub dan bagian hulu yang dirujuk |

## 9. Catatan

- Gunakan `/home/aseps/MCP/.venv/bin/python`; tanpa `sudo`.
- Artefak staging/laporan di `storage/`; skrip di `workspace/evaluasi-uu23-2014/scripts/`.
- Jangan menyentuh record `BATANG_TUBUH`/`KAJIAN_NARATIF`.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-18 | BACKLOG | Command Code Agent | Task dibuat dari rekomendasi TASK-220: atomisasi 41 sub dengan bukti hulu. |
