# TASK-094: Hapus Hash Pseudo-Embedding Fallback

**Dibuat:** 2026-07-17  
**Status:** BACKLOG  
**Priority:** HIGH  
**Assignee:** TBD

---

## Deskripsi

`services/ai-orchestrator/memory_extract.py` memiliki `_fallback_embedding()` yang — saat Ollama down — men-generate vektor 384-dim pseudo-acak dari SHA-512 teks dan menulisnya ke tabel `memories`. Vektor ini **tidak bermakna semantik** tetapi tersimpan permanen dan ikut terbaca oleh similarity search — mencemari vector space secara diam-diam (silent poisoning).

Pola yang benar: **fail-and-flag**, bukan fake-and-forget.

## Acceptance Criteria

- [ ] (Wajib) Menjalankan `semantic_analyze_file` (Serena Tools) sebelum membaca atau memodifikasi file berukuran >100 baris.
- [ ] `_fallback_embedding()` dihapus total; kegagalan embedding menyebabkan record disimpan dengan `metadata->>'embedding_status' = 'pending'` (tanpa vektor) atau digagalkan eksplisit dengan log ERROR.
- [ ] Ada mekanisme retry: `scripts/backfill_memory_embeddings.py` diperluas untuk memproses record ber-flag `embedding_status='pending'` (bukan hanya `embedding IS NULL`).
- [ ] Data tercemar yang sudah terlanjur masuk ditangani: identifikasi & re-embed atau hapus (lihat query di Catatan).
- [ ] Log peringatan saat fallback dipicu sebelumnya tetap ada di observability (untuk mengukur frekuensi Ollama down).

## Subtasks

- [ ] 094-A: Hapus `_fallback_embedding()` + ganti alur ke fail-and-flag
- [ ] 094-B: Perluas backfill untuk record `pending`
- [ ] 094-C: Bersihkan/re-embed memori tercemar historis

## Dependensi

- Depends on: None
- Blocks: None

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Pipeline memory extract gagal total saat Ollama down (sebelumnya "selamat" karena fallback) | Simpan konten tetap, hanya embedding yang pending; retry otomatis via cron backfill |

## Catatan

Deteksi memori tercemar (heuristik — vektor hash tidak memiliki korespondensi semantik; tandai via metadata jika fallback pernah dicatat, atau re-embed seluruh baris yang dibuat pada rentang tanggal saat Ollama diketahui down):
```sql
SELECT key, created_at FROM memories
WHERE metadata->>'embedding_fallback' = 'true';  -- jika marker pernah diset
-- alternatif: re-embed semua baris yang embeddingnya dibuat fallback (perlu audit manual)
```
Ke depan, setiap penulisan embedding WAJIB mencatat `metadata->>'embedding_model'` agar auditable.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-07-17 | BACKLOG | kimi-audit | Task dibuat dari hasil audit eksternal |