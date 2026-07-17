# TASK-103: Chunking & Ingestion Improvements

**Dibuat:** 2026-07-17  
**Status:** BACKLOG  
**Priority:** MEDIUM  
**Assignee:** TBD

---

## Deskripsi

Tiga kelemahan ingestion dari audit:

1. **`chunk_markdown()` (scripts/ingest_docs_pgvector.py)** — potong keras per 1500 karakter berbasis paragraf, **tanpa overlap**, bisa putus di tengah kalimat; metadata hanya `[file - Part N]`. Untuk dokumen legal, chunking selaras klausul/pasal + overlap ~10% terbukti membantu.
2. **Arsip OCR dipotong 3000 karakter pertama** (`scripts/generate_arsip_vectors.py`, `run_rag_scheduled.py`) — bagian akhir surat (tembusan, tanda tangan, catatan disposisi) hilang dari indeks.
3. **Ingestion docs = DELETE namespace + re-embed semua** — boros, ada jendela kosong, dan riwayat duplikasi (bukti: adanya `cleanup_duplicates.py`). Monitoring butuh **incremental**.

Yang sudah benar dan HARUS dipertahankan: 1 dokumen vektor = 1 pasal utuh untuk UU (chunking sadar struktur).

## Acceptance Criteria

- [ ] (Wajib) Menjalankan `semantic_analyze_file` (Serena Tools) sebelum membaca atau memodifikasi file berukuran >100 baris.
- [ ] Chunker sentence-aware (split di batas kalimat) dengan overlap ~10% untuk namespace dokumen umum; metadata chunk diperkaya (bab/section, halaman, sumber, tanggal) untuk filtering & sitasi.
- [ ] Arsip: tidak ada lagi pemotongan ekor — teks OCR panjang disimpan utuh sebagai parent + child chunks (ringkasan AI + segmen teks) atau minimal head+tail (awal 2000 + akhir 1000 char).
- [ ] Ingestion docs incremental berbasis content-hash: hanya file baru/berubah yang di-embed; penghapusan file sumber menghapus dokumennya; tidak ada lagi `DELETE namespace` massal.
- [ ] Test: dokumen 10KB ter-chunk tanpa kalimat terpotong (verifikasi sampling); ingestion ulang file yang tidak berubah = 0 dokumen baru.

## Subtasks

- [ ] 103-A: Chunker sentence-aware + overlap + metadata kaya
- [ ] 103-B: Perbaikan ingestion arsip (full-text/parent-child)
- [ ] 103-C: Incremental ingestion content-hash menggantikan DELETE+rebuild

## Dependensi

- Depends on: None (idealnya selaras dengan TASK-099 agar format metadata konsisten)
- Blocks: None

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Perubahan chunking mengubah hasil retrieval yang sudah stabil | Terapkan per-namespace (mulai dari `docs`), eval dengan golden set TASK-101 sebelum rollout penuh |

## Catatan

Prinsip dari riset 2026: pemilihan chunking menggeser recall hingga 9% pada korpus & retriever yang sama — investasi termurah sebelum mengganti model apa pun.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-07-17 | BACKLOG | kimi-audit | Task dibuat dari hasil audit eksternal |