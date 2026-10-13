# TASK-158: Ekspansi Namespace RAG SATRIA + Citation Enforcement (Anti-Halusinasi)

**Dibuat:** 2026-10-05  
**Status:** BACKLOG  
**Priority:** MEDIUM (P2 — Roadmap Laporan SATRIA `a4e06315-798b-49`)  
**Assignee:** TBD  
**Sumber Insight:** `storage/reports/wa_reports/Laporan_SATRIA_1790860711224_a4e06315-798b-49.html` — Area 2 (Kedalaman RAG & Anti-Halusinasi)

---

## Deskripsi

RAG SATRIA saat ini hanya terhubung ke **satu namespace**: `srikandi_korespondensi` (1.288 chunks, `nomic-embed-text` 768-D, threshold 0.55 — lihat `srikandi_rag_connector.py`). Laporan meminta perluasan namespace (regulasi, korespondensi, kepegawaian) plus **citation enforcement** agar jawaban bersumber dari memori parametrik (halusinasi) bisa dideteksi/ditegah.

## Acceptance Criteria

- [ ] (Wajib) Menjalankan `semantic_analyze_file` / `symbol_search` sebelum membaca atau memodifikasi file >100 baris.
- [ ] (Wajib) Menggunakan `MAFCodeAgent` / runner (Microsoft Agent Framework) jika modifikasi menyangkut arsitektur kompleks atau >2 file sekaligus.
- [ ] Connector mendukung multi-namespace: `srikandi_korespondensi`, `regulasi`/`shared_legal`, `kepegawaian` (sesuai namespace yang benar-benar ada di DB — verifikasi dulu via `knowledge_list_namespaces` / query DB, jangan asumsi).
- [ ] Parameter `namespace` & `top_k` dapat dikontrol dari tool schema yang dilihat `tool_selector.py`.
- [ ] **Citation enforcement**: jawaban yang memakai fakta RAG wajib menyertakan referensi sumber (nomor naskah/nomor regulasi/tanggal); prompt handler diperkuat + validator pasca-generasi menandai jawaban tanpa sumber.
- [ ] Guardrail anti-halusinasi: bila retrieval di bawah threshold, bot menjawab "tidak menemukan sumber" alih-alih mengarang.
- [ ] Evaluasi golden-set minimal 20 query hukum (recall@3 sebelum vs sesudah) terdokumentasi.
- [ ] Tests lulus: routing namespace, threshold behavior, citation validator.

## Subtasks

- [ ] 158-A: Inventarisasi namespace vector/KB yang benar-benar ada + kualitas chunk per namespace.
- [ ] 158-B: Refactor `srikandi_rag_connector.py` → connector multi-namespace (tanpa memutus perilaku lama).
- [ ] 158-C: Citation enforcement di prompt `legal_madya_handler.py` + validator pasca-generasi.
- [ ] 158-D: Golden-set eval 20 query + laporan recall sebelum/sesudah.
- [ ] 158-E: Tests unit + smoke test via WhatsApp.

## Dependensi

- Depends on: TASK-090 (rag-retrieval-hardening-epic, backlog) sebagai referensi, tidak blocking
- Blocks: TASK-161 (`generate_draft_naskah` membutuhkan sumber regulasi terpercaya)

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Namespace kandidat ternyata kosong/miskin kualitas | Gate di 158-A: hanya namespace dengan jumlah chunk & kualitas memadai yang diaktifkan |
| Citation membebani latensi respons | Validasi ringan (regex nomor naskah/UU) + fallback peringatan, bukan regenerasi penuh |

## Catatan

Jangan hardcode nama namespace — baca dari konfigurasi (`config/`), konsisten dengan `namespace` wajib operasi `memory_*`/`knowledge_*` (Rule #1).

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-05 | BACKLOG | cline-agent | Task dibuat dari analisis laporan SATRIA a4e06315-798b-49 |
