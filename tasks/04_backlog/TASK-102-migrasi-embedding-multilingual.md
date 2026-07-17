# TASK-102: Migrasi Embedding Multilingual (bge-m3) + Unifikasi Dimensi

**Dibuat:** 2026-07-17  
**Status:** BACKLOG  
**Priority:** MEDIUM  
**Assignee:** TBD

---

## Deskripsi

Dua store vektor memakai dua model berbahasa-Inggris-sentris dengan dua dimensi berbeda:

- `knowledge_documents` — `nomic-embed-text`, 768-dim (RAG dokumen UU/arsip/GHS, semuanya **Bahasa Indonesia**)
- `memories` — `all-minilm`, 384-dim (LTM)

Konfigurasi rapuh: satu env var `EMBEDDING_MODEL` dipakai dua layanan dengan kebutuhan dimensi berbeda (AGENTS.md §5.2 mendokumentasikan pemisahan ini sebagai aturan, bukan solusi). Rekomendasi: migrasi bertahap ke **satu model multilingual** `bge-m3` (1024-dim, kuat di Bahasa Indonesia, mendukung dense+sparse) untuk kedua store — sekaligus menambah HNSW di `memories.embedding` (saat ini belum ada index vektor → seq scan saat tumbuh).

## Acceptance Criteria

- [ ] (Wajib) Menjalankan `semantic_analyze_file` (Serena Tools) sebelum membaca atau memodifikasi file berukuran >100 baris.
- [ ] (Wajib) Menggunakan `run_coding_task` (OpenHands) — migrasi data multi-tabel.
- [ ] `bge-m3` tersedia di Ollama (`ollama pull bge-m3`) dan lolos benchmark golden set (TASK-101): skor recall@5 ≥ baseline nomic-embed-text.
- [ ] Migrasi shadow: tabel `knowledge_documents_v2` (vector 1024) → re-embed → dual-read A/B → cutover (rename) → drop lama. **DILARANG** alter kolom in-place tanpa backup (patuhi AGENTS.md §1 Data Loss Prevention: tampilkan statistik sebelum operasi).
- [ ] Tabel `memories` di-re-embed ke 1024-dim + HNSW index (`vector_cosine_ops`).
- [ ] Config dipisah eksplisit (`KNOWLEDGE_EMBEDDING_MODEL`, `MEMORY_EMBEDDING_MODEL`) meski nilainya sama; validasi dimensi saat startup (fail fast jika mismatch dengan skema DB).
- [ ] (Opsional) halfvec quantization untuk `knowledge_documents` sesuai proposal `memory-distillation-architecture.md` jika jumlah dokumen >50k.
- [ ] Dokumentasi AGENTS.md §5.2 diperbarui setelah unifikasi.

## Subtasks

- [ ] 102-A: Benchmark bge-m3 vs baseline pada golden set
- [ ] 102-B: Shadow migration knowledge_documents + cutover
- [ ] 102-C: Re-embed memories + HNSW
- [ ] 102-D: Pemisahan config + validasi dimensi startup
- [ ] 102-E: Update AGENTS.md + dokumentasi

## Dependensi

- Depends on: TASK-101 (baseline eval sebagai pembanding objektif)
- Blocks: None

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Kualitas bge-m3 ternyata tidak lebih baik di korpus legal ID | Keputusan berbasis data golden set; jika kalah, tetap di nomic dan tutup task dengan catatan |
| Re-embed ribuan dokumen membebani Ollama | Batch bertahap + jadwal malam; checkpoint resume |
| Downtime saat cutover | Shadow table + rename atomik dalam satu transaksi |

## Catatan

Update terakhir konfigurasi embedding WAJIB tercatat di `metadata->>'embedding_model'` per dokumen (lihat TASK-094) agar migrasi berikutnya auditable.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-07-17 | BACKLOG | kimi-audit | Task dibuat dari hasil audit eksternal |