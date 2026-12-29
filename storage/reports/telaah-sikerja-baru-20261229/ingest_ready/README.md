# Paket `ingest_ready` — Telaah Sikerja Baru (CAKRA / Permendagri 23/2026 / SE 9857/SJ)

- Dibuat: 29 Desember 2026
- Status: **SIAP REVIEW — BELUM DI-INGEST**. Tidak ada penulisan ke PostgreSQL.
- Gate wajib: integritas konten diverifikasi + **persetujuan eksplisit pengguna** (.agents/AGENTS.md invariant #6).

## Isi paket

| Berkas | Keterangan |
|---|---|
| `sumber/permendagri-23-2026.md` | Permendagri 23/2026, text layer asli per halaman (lossless) |
| `sumber/se-100.4.4.1-9857-SJ-transkrip-terverifikasi.md` | Transkrip SE hasil verifikasi visual (bukan OCR mentah); typo asli ditandai [sic]; nama penandatangan diredaksi |
| `sumber/manual-book-cakra.md` | Manual CAKRA (non-normatif) |
| `sumber/r2-sosialisasi-cakra-bangda.md` | Bahan sosialisasi R2; snapshot NKO 21 Des 2026 08.30 WIB (time-bound, non-normatif) |
| `sumber/coaching-clinic-cakra-bangda.md` | Coaching Clinic CAKRA; kontak person & username akun diredaksi |
| `sumber/laporan-telaah-cakra-sikerja.md`, `sumber/matriks-substantif.md`, `sumber/matriks-implementatif.md`, `sumber/rencana-tindak-lanjut.md` | Laporan telaah (bebas PII) |
| `chunks.jsonl` | 134 chunk siap-embed (maks 1.985 karakter; metadata lengkap) |
| `manifest_ingest.json` | Ringkasan & hasil validasi |
| `plan_ingest_dryrun.json` | Hasil dry-run --check-db (read-only) |
| `build_chunks.py` | Generator chunk (deterministik) |
| `ingest_dry_run.py` | Validator + rencana ingest (default tanpa DB; --check-db read-only) |

## Statistik chunk

- Total: **134 chunk**, **117.867 karakter**, maks **1.985** karakter/chunk.
- Namespace `puu:regulasi:pencari` = 74 (Permendagri 42, SE 9, Manual 10, R2 13).
- Namespace `puu:legal:analyst` = 60 (laporan telaah 37, matriks substantif 8, matriks implementatif 7, rencana tindak lanjut 8).
- Embedding rencana: `nomic-embed-text` **768 dim**, tabel `knowledge_documents`, DB `mcp_knowledge` (DB saat ini 768-dim -> cocok).
- Clean refresh: prefix ID `tbs_20261229_`; saat ini **0** baris dengan prefix itu di DB.
- Validasi: chunk_id unik OK, semua <=2.000 karakter OK, namespace sah (bukan default) OK, **pindai PII PASSED** OK.

## Catatan kualitas data
- SE memakai **transkrip terverifikasi visual**; OCR mentah (`se_ocr_full.txt`) hanya arsip, tidak di-chunk.
- Bahan pendukung diberi label `doc_class: pendukung_non_normatif` dan `catatan` time-bound (snapshot 21 Des 2026).
- Manual CAKRA memakai placeholder tanggal bila tidak diketahui; lihat metadata per chunk.
- `master_tim_kerja_bangda_2026` (nama/NIP) **tidak** dimasukkan ke paket ini.

## Cara menjalankan
```bash
# validasi + rencana (tanpa DB)
.venv/bin/python storage/reports/telaah-sikerja-baru-20261229/ingest_ready/ingest_dry_run.py
# validasi + cek bentrok ID & dimensi embedding (read-only)
.venv/bin/python storage/reports/telaah-sikerja-baru-20261229/ingest_ready/ingest_dry_run.py --check-db
```

## Prosedur apply (HANYA setelah persetujuan eksplisit)
1. Setujui isi paket (`chunks.jsonl` + `manifest_ingest.json`).
2. Pastikan Ollama + `nomic-embed-text` aktif, dan env DB terisi via scripts/load_env.py.
3. Backup scoped / catat baseline: jumlah baris namespace target + hash manifest.
4. Dalam satu transaksi: DELETE FROM knowledge_documents WHERE id LIKE 'tbs_20261229_%'; lalu insert 134 chunk + embedding 768-dim.
5. Verifikasi: count(*) WHERE id LIKE 'tbs_20261229_%' = 134; knowledge_search mengembalikan cuplikan benar; rollback tersedia.
