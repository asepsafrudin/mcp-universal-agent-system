# Prompt Sesi 237 — Rekonsiliasi Ekstraksi Jatim 02 (Batch Vision + Kanonik)

**Status:** SIAP DIMULAI · menunggu batch hasil model vision  
**Fokus:** `SARM-DAERAH-02` — Matriks Saran dan Masukan UU 23/2014, Provinsi Jawa Timur (70 halaman)  
**Prinsip:** batch vision masuk sebagai **bahan audit/enrichment**, bukan pengganti 98 record kanonik. Tidak ada mutasi kanonik sebelum dry-run + persetujuan.

---

## 1. Titik awal & bukti yang sudah diverifikasi

- **Batch 1 diterima:** `JATIM02-B01`, 22 atom, halaman PDF 1–15.
  - Intake: `storage/reports/jatim_vision_batches/jatim02_batch01_pages01-15.jsonl`
  - Manifest: `jatim02_batch01_manifest.json` (sha256 `24b282bd…`)
  - Mapping: `jatim02_batch01_mapping.json`
  - Laporan: `jatim02_batch01_report.md`
- **Batch 2 diterima:** `JATIM02-B02`, 30 atom, halaman PDF 15–26.
  - Intake: `jatim02_batch02_pages15-26.jsonl` (sha256 `36e916b2…`)
  - 24 atom pasal **1:1** ke kanonik 022–046; 6 skeleton tanpa record.
  - **027 = fragmen 026**, bukan record independen hilang.
  - Anomali terkonfirmasi: Pasal 156 ayat (5) tanpa rujukan ayat (4); duplikasi APBD
    (kanonik 031 satu salinan); kalimat nyasar Pasal 396 sudah tersambung di 045.
  - Temuan baru: **072/073 ber-target BATANG tetapi berasal dari Lampiran**.
- **Batch 3 diterima:** `JATIM02-B03`, 23 atom, halaman PDF 27–42.
  - Intake: `jatim02_batch03_pages27-42.jsonl` (sha256 `7aacce13…`)
  - **23/23 atom = kanonik 047–069** (Sosial, Kebudayaan, Pariwisata, Ekraf, Kehutanan).
  - Inline commentary tercemar di **047, 048, 049, 067**.
  - Sequence gap Perfilman (no. 5 hilang); Ekraf no. 5 ganda (064/065);
    orphan bullet 052 (`d.`) dan 066 (`c.`); label Kesenian Tradisional 055 vs 092.
- **Batch 4 diterima:** `JATIM02-B04`, 16 atom, halaman PDF 43–56.
  - Intake: `jatim02_batch04_pages43-56.jsonl` (sha256 `4a62915d…`)
  - 16 atom → **22 record kanonik 070–091**.
  - **072/073 salah target** (`BATANG_TUBUH`); **073 menggabungkan 4 usulan Kelautan**.
  - **077 menggabungkan EBT + Mineral/Batubara**; anomali `150.000` terkonfirmasi.
  - Numbering ESDM kacau tidak tersimpan; split Komdigi/Statistik/Siber/Kesehatan.
- **Batch 5 diterima:** `JATIM02-B05`, 10 atom, halaman PDF 56–70.
  - Intake: `jatim02_batch05_pages56-70.jsonl` (sha256 `c8650ac2…`)
  - 8 atom matriks → kanonik **092–099**; 2 naskah naratif belum berrecord.
  - **Total 5 batch = 101 atom**, bukan 102 → perlu klarifikasi.
  - Temuan: label/bidang **092 mismatch**; narasi Seni Budaya & Penerbangan hilang;
    penandatangan akhir Adhy Karyono tercatat.
- PDF 70 halaman, memiliki layer teks; bukan scan murni.
- Kanonik: **98 record** (47 BATANG_TUBUH, 49 LAMPIRAN_URUSAN, 2 KAJIAN_NARATIF).
- `clean.md` menyebut **99 butir** dan memuat `027`; batch/master tidak memuatnya.
  **Batch 2 mengonfirmasi 027 adalah fragmen lanjutan dari 026** (Pasal 279 jo. Pasal 27),
  bukan record independen yang hilang.
- Anomali ESDM `150.000 (sepuluh ribu)` vs `150.000 (seratus lima puluh ribu)` **sudah tertangkap** di `SARM-DAERAH-02-077`.
- Inline commentary **tercemar** di `047, 048, 049, 067`: `PERMASALAHAN DAN MASUKAN`
  (Sosial) dan narasi Kemenkumham (Kehutanan) masuk ke `bunyi_rekomendasi_saran`,
  `usulan_norma_baru`, dan `kewenangan_provinsi`.
- Duplikat kanonik: `018/021` (pokok_masalah) dan `090/091` (bunyi_rekomendasi_saran).
- Visual PDF hal. 1: nomor `100.1.4.2/34024/011.2/2025` (ada coretan tangan), penandatangan **Imam Hidayat, S.Sos., M.M.**, NIP **19700805 199703 1 004**.
  - `clean.md` kita menulis nomor `7401`, nama `[Nama Pejabat]`, dan `NIP. 197...` → salah/incomplete.
- Visual PDF hal. 70: `An. GUBERNUR JAWA TIMUR / Sekretaris Daerah / Adhy Karyono`.
- Output model vision saat ini: metadata + peta 16 segmen/skema + **5 sampel atom**; bukan ekstraksi penuh.

---

## 2. Protokol intake batch vision

Kirim apa adanya; saya normalisasi. Idealnya per batch:

### 2.1 Manifest batch (`*_manifest.json`)

```json
{
  "doc_id": "SARM-DAERAH-02",
  "batch_id": "JATIM02-B01",
  "source_pdf": "…/Matriks Saran dan Masukan UU 23 2014 Tentang Pemda (Prov Jatim).pdf",
  "sha256_pdf": "...",
  "page_pdf": [2, 10],
  "page_printed": [1, 9],
  "schema_pattern": "CLAUSE_INVENTORY_MATRIX_9COL",
  "column_order": ["NO", "SUBSTANSI UU", "PERMASALAHAN", "REKOMENDASI/USUL", "KETERANGAN"],
  "merged_cells": true,
  "inline_notes": false,
  "n_atoms": 12,
  "coverage": {"rows_expected": 12, "rows_extracted": 12},
  "model": "vision-…",
  "timestamp": "2026-…"
}
```

### 2.2 Atom (`*_atoms.jsonl`, satu atom per baris)

```json
{
  "atom_id": "JATIM02-B01-A001",
  "id_usulan_candidate": "SARM-DAERAH-02-0xx",
  "match_reason": "page + section + row anchor",
  "source_location": {
    "page_pdf": 2,
    "page_printed": 1,
    "section": "BAB IV …",
    "block_type": "CLAUSE_INVENTORY_MATRIX",
    "row_no": 3,
    "column": "PERMASALAHAN"
  },
  "schema_pattern": "CLAUSE_INVENTORY_MATRIX_9COL",
  "verbatim": "kutipan persis dari sumber",
  "normalized": {"…": "nilai terstruktur"},
  "anomaly": {
    "flags": ["INLINE_COMMENTARY", "DUPLICATE", "NUMBERING_GAP", "NUMBER_VS_WORDS", "OCR_RECONSTRUCTED"],
    "note": "…",
    "variants": ["…"]
  },
  "confidence": 0.95,
  "pii": false
}
```

Aturan:
- **Jangan** memotong batch sampai output truncation; pecah per rentang halaman.
- `page_pdf` dan `page_printed` **wajib** dipisah (hindari off-by-one).
- Simpan `verbatim` dan `normalized` terpisah; jangan menaruh parafrase di `verbatim`.
- Untuk nilai yang direkonstruksi (NIP/angka), simpan `raw` + `normalized` + `metode`.
- Untuk inline commentary, pisahkan `kewenangan_resmi` vs `masalah_atomik`.
- Sertakan `schema_pattern`, urutan kolom, dan `merged_cells` per batch.
- Lampirkan checksum + coverage; atom yang hilang harus eksplisit.

Lokasi intake (setelah dikirim):
`workspace/evaluasi-uu23-2014/storage/reports/jatim_vision_batches/`

---

## 3. Fase kerja

### Fase 0 — Intake & baseline
- Bekukan batch + hash; validasi JSON/JSONL; cek coverage halaman/baris.
- Bandingkan jumlah atom dengan 98 record dan 99 ID di `clean.md`.
- Output: `jatim_batch_inventory.json` + laporan coverage.

### Fase 1 — Claim matrix
- Verifikasi setiap klaim model (schema, inline, duplikat, numbering, signatory, angka-vs-terbilang) terhadap PDF/record.
- Tetapkan konvensi halaman (PDF vs cetak) dan peta 16 segmen.
- Output: `jatim_claim_matrix.md` (ACCEPT / CORRECT / REJECT / NEEDS_VISUAL).

### Fase 2 — Zona I sidecar Jatim
- Metadata: nomor + varian/coretan, tanggal, dua penandatangan, NIP raw/reconstructed, surat rujukan, prolegnas, alamat/telepon.
- Peta segmen + pola skema + provenance.
- Output: `sarmak_dokumen_metadata.jsonl` (baris Jatim 02) + validator.

### Fase 3 — Rekonsiliasi 98 record
- Pulihkan/putuskan `027` (ada di clean.md, hilang di batch/master).
- Bersihkan `047–049`: pindahkan `PERMASALAHAN DAN MASUKAN` dari field kewenangan/rekomendasi ke `pokok_masalah`/anomali.
- Rekonsiliasi duplikat `018/021` dan `090/091` (merge/`DIGABUNG`/pertahankan + provenance).
- Audit numbering gap/duplikat nomor sumber (Kebudayaan, Ekraf).
- Petakan setiap record ke segmen/halaman/skema.
- Output: diff per field + laporan anomali; **dry-run dulu**.

### Fase 4 — Enrichment sampel atom
- Petakan 5 atom model ke record kanonik.
- Tambahkan sidecar/enrichment: `skema_zona`, `page_pdf`, `anomali_sumber`, `kewenangan_resmi_eksisting`, `masalah_atomik_terpisah`, `regulasi_pembanding`.
- Jangan menimpa field kanonik tanpa keputusan.

### Fase 5 — Gate & publikasi
- Lint master/batch; manifest; PII; pytest; halaman HTML/arsip/review.
- Perbarui status triase dan riwayat review Jatim.

---

## 4. Keputusan yang menunggu pemilik

1. Nomor surat: `34024` (cetak) vs `7401` (clean.md) vs varian coretan/stempel — pilih sumber otoritatif atau simpan keduanya + flag.
2. ID 027: pulihkan ke kanonik atau dokumentasikan sebagai fragmen/merge.
3. Duplikat 018/021 & 090/091: merge, `DIGABUNG`, atau pertahankan dengan provenance.
4. Perluasan skema: field kanonik baru vs sidecar saja (rekomendasi: sidecar).
5. Apakah batch vision boleh menimpa `bunyi_rekomendasi_saran`/`usulan_norma_baru` atau hanya menjadi bukti audit.

---

## 5. Gate selesai

- Semua klaim model berstatus di claim matrix.
- 027 dan duplikat punya keputusan terdokumentasi.
- 047–049 bersih dari inline commentary di field kewenangan.
- Sidecar Zona I tervalidasi; PII 0 di kanal publik.
- Lint master/batch hijau; manifest konsisten; pytest hijau.
- Tidak ada mutasi kanonik tanpa diff + persetujuan.
