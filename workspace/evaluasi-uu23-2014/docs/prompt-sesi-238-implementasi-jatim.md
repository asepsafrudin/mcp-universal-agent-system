# Prompt Sesi 238 — Implementasi Rekonsiliasi Jatim 02 (TASK-237)

**Baca ini dulu. Jangan memuat ulang seluruh percakapan lama.**  
Anda mengambil alih **TASK-237** di `/home/aseps/MCP`.

## 1. Status saat ini

- Dokumen: `SARM-DAERAH-02` — Jatim 02, 70 halaman.
- 5 batch vision sudah diintake di `workspace/evaluasi-uu23-2014/storage/reports/jatim_vision_batches/`:
  - B01 22 atom (hal. 1–15)
  - B02 30 atom (15–26)
  - B03 23 atom (27–42)
  - B04 16 atom (43–56)
  - B05 10 atom (56–70)
  - **Total 101 atom**, bukan 102.
- Kanonik Jatim: **98 record** (47 BATANG, 49 LAMPIRAN, 2 KAJIAN).
- **Belum ada mutasi kanonik.** Semua batch hanya intake + mapping awal.

## 2. Baca hanya ini (hemat konteks)

1. `docs/prompt-sesi-237-jatim-reconciliation.md` — rencana lengkap + bukti.
2. `storage/reports/jatim_vision_batches/jatim02_batch0{1..5}_report.md` — laporan per batch.
3. `storage/reports/jatim_vision_batches/jatim02_batch0{1..5}_mapping.json` — mapping atom → record.
4. `manifests/dokumen_sumber.json` + master kanonik bila perlu record spesifik.

## 3. Temuan yang harus dijaga

- **027 = fragmen 026** (Pasal 279 jo. Pasal 27), bukan record hilang.
- **072/073 salah target**: `BATANG_TUBUH` padahal Lampiran; **073 menggabungkan 4 usulan Kelautan**.
- **Ini commentary tercemar**: 047, 048, 049 (Sosial) dan 067 (Kehutanan).
- **077 menggabungkan EBT + Mineral/Batubara**; anomali `150.000 (sepuluh ribu)`.
- **092 mismatch**: kanonik “Kesenian Tradisional/KEBUDAYAAN”; sumber “Seni dan Budaya/PENDIDIKAN”.
- **2 narasi belum berrecord**: Seni Budaya (B5-002), Penerbangan (B5-006).
- **Numbering/orphan**: 052 (`d.`), 054 (no.5 hilang), 064/065 (no.5 ganda), 066 (`c.`, typo `menengan`).
- Metadata: nomor `34024`, NIP `19700805 199703 1 004`, penandatangan Imam Hidayat & Adhy Karyono.

## 4. Urutan kerja

1. **Claim matrix final** 101 atom → 98 record (`one-to-one`/`merged`/`one-to-many`/`narrative-only`).
2. **Sidecar Zona I Jatim** (metadata, dua penandatangan, segmen/skema, provenance).
3. **Sidecar enrichment/anomali** (atom ↔ record, flags, narasi).
4. **Patch dry-run**:
   - 072/073 target → `LAMPIRAN_URUSAN`;
   - 073 split/sidecar 4 proposisi;
   - inline 047–049/067;
   - label 092;
   - flag 027;
   - numbering/orphan.
5. **Tambah 2 narasi** (`KAJIAN_NARATIF` atau sidecar 092/094).
6. **Apply + gate** (backup, lint, manifest, PII, pytest).
7. **Publikasi** HTML/arsip/review.

## 5. Gate wajib

```bash
P=/home/aseps/MCP/.venv/bin/python
$P scripts/lint_sarmak_atomik.py storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.jsonl
$P workspace/evaluasi-uu23-2014/scripts/build_doc_manifest.py
$P workspace/evaluasi-uu23-2014/scripts/build_review_uu23.py
$P workspace/evaluasi-uu23-2014/scripts/build_arsip_uu23.py
$P scripts/build_doc_html.py --all --source-tables --redact --out storage/reports/saran_masukan_html_publik
$P -m pytest workspace/evaluasi-uu23-2014/tests -q
```

## 6. Aturan

- Tanpa `sudo`; interpreter `/home/aseps/MCP/.venv/bin/python`.
- Mutasi kanonik: **dry-run default → backup → `--apply` → persetujuan eksplisit**.
- Jangan menimpa teks kanonik dengan parafrase model; simpan di sidecar.
- PII hanya internal; kanal publik wajib teredaksi.
- Jangan bulk 43 dokumen sebelum TASK-237 selesai.

## 7. Keputusan owner yang masih terbuka

1. Konfirmasi 101 vs 102 atom (apakah ada file/atom ke-102).
2. 073: split menjadi 4 record atau sidecar.
3. Narasi: `KAJIAN_NARATIF` atau sidecar.
4. 092: koreksi label/bidang.
5. 027: `FRAGMEN`/`DIGABUNG` ke 026.
6. Hash atestasi: tetap global atau pindah `sha256_record` sebelum patch besar.

## 8. Task

`tasks/01_active/TASK-237-implementasi-rekonsiliasi-jatim-02.md`
