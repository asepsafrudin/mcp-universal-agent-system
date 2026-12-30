# Proposal 43 — Arsitektur *Unified Embedding & Reranker* Rust Sidecar (Lanjutan PRD 41 Fase 5)

**Tanggal:** 2026-12-30  
**Status:** 📝 DRAFT SIAP EKSEKUSI (Menunggu jadwal implementasi)  
**Terkait:** [PRD 41 — Migrasi ke Rust](./41-prd-migrasi-komponen-berat-ram-ke-rust.md) (Fase 5) · [Penelitian 40](./40-penelitian-migrasi-komponen-berat-ke-rust.md) (§4.5) · [Laporan PoC Fase 5](../../storage/reports/prd41-fase5-assessment-2026-12-30.md)

---

## 1. Latar Belakang & Data Empiris (2026-12-30)

Pengukuran baseline dan PoC `fastembed = "8.1.2"` (`rustls-tls`) pada PRD 41 Fase 5 menunjukkan:

| Jalur | Dimensi | *Cosine Similarity* vs Ollama | Single (`ms`) | Batch 10 (`chunks/s`) | RSS Peak |
|---|---|---:|---:|---:|---|
| Ollama `all-minilm` (+ daemon) | `384` | `1,000000` (ref) | `25,9 ms` | `167,1 /s` | `139,3 MiB` (`111,3 + 28,0`) |
| `fastembed` `AllMiniLML6V2` | `384` | **`0,999999`** | **`5,7 ms`** | **`500,5 /s`** | `160,1 MiB` |
| Ollama `nomic-embed-text` (+ daemon) | `768` | `1,000000` (ref) | `444,8 ms` | `33,8 /s` | `379,5 MiB` (`351,5 + 28,0`) |
| `fastembed` `NomicEmbedTextV15` (FP32) | `768` | `0,829723` | `31,1 ms` | `68,0 /s` | `885,5 MiB` |

*(Saat kedua model Ollama aktif bersamaan, RSS gabungan mencapai `490,8 MiB`; indeksasi `puu:produk-hukum:ocr` 6.795 chunk memakan `~22 menit` di CPU Ollama.)*

**Kesimpulan teknis:**
1. Menanamkan bobot ONNX ke dalam masing-masing modul `mcp-rust-hub` (`4–10 MiB` per modul) akan menggandakan pemakaian RAM.
2. Sebaliknya, menjadikannya **satu *sidecar* terpadu** dengan *idle auto-unload* memberi manfaat luas ke seluruh ekosistem (`knowledge`, `memory`, `hindsight`, `satria-librechat-rag`, `ai-orchestrator`, dan `decision`), bukan sekadar menggantikan `/api/embed`.

---

## 2. Arsitektur Target (*Unified Semantic Inference Sidecar*)

Layanan tunggal (`services/embedding-worker`, Rust `axum` + `fastembed 8.1.2` + `rustls-tls`) yang mengelola model ONNX **on-demand** dengan **idle TTL auto-unload** (mis. 5 menit tanpa trafik → model dilepas dari RAM → RSS idle `~5 MiB`):

```text
  [servers/knowledge] ──┐
  [servers/memory]    ──┼──► POST /api/embed       (kompatibel shared/embedding_client.py)
  [hindsight]         ──┘
                            [embedding-worker (Rust)]
  [satria-librechat-rag] ─► POST /v1/embeddings    (kompatibel OpenAI)
  [ai-orchestrator]      ─► POST /v1/rerank        (TextRerank cross-encoder ONNX)
```

### 4 Pilar Peningkatan
1. **2-Stage Retrieval (*Embedding + Cross-Encoder Rerank*):**
   - Memanfaatkan `TextRerank` yang sudah tersedia di crate `fastembed` untuk menyaring ulang top-K hasil pencarian vektor + BM25 pada `knowledge_search`, `memory_search`, `hindsight`, dan RAG LibreChat tanpa memanggil API LLM eksternal.
2. **Model Kuantisasi (`INT8`) + Jalur *Multilingual* Hukum Indonesia:**
   - Menguji `NomicEmbedTextV15Q` (INT8) untuk menekan RSS 768-d jauh di bawah FP32 (`885,5 MiB`).
   - Menambahkan dukungan model *multilingual* (keluarga `multilingual-e5` / `bge-m3`) pada *shadow namespace* terpisah untuk meningkatkan akurasi pencarian korpus regulasi Bahasa Indonesia (`puu:produk-hukum:ocr`, `UU 23/2014`, `srikandi`) tanpa memutus indeks lama.
3. **Integrasi *Hindsight* & *Semantic Cache / Routing*:**
   - Mempercepat embedding refleksi *Hindsight* (`< 10 ms` untuk `384-d`/`AllMiniLML6V2`) serta membuka peluang *semantic cache* & *intent routing* deterministik di `orchestrator`/`decision`.
4. **Hash-Based Embedding Cache & Batch Pipelining:**
   - Cache hash teks (SQLite/LRU) di depan `embed` untuk menghindari komputasi ulang teks identik saat indeksasi malam (`index_knowledge_corpora.py`).

---

## 3. Rencana Eksekusi Bertahap

### Fase 1 — PoC Lanjutan (`INT8` + `TextRerank` + `Multilingual`)
- Perluas PoC terisolasi di `storage/poc/embedding-rust/` untuk mengukur:
  - `NomicEmbedTextV15Q` (INT8): RSS peak, `chunks/s`, dan *cosine similarity* vs Ollama `nomic-embed-text`.
  - `TextRerank`: latensi rerank top-20 dokumen regulasi Indonesia + RSS tambahan.
  - Model *multilingual* (`384-d` / `768-d`): uji relevansi kueri regulasi UU 23/2014.
- **Gerbang Go/No-Go:** tetapkan model default untuk 384-d, 768-d, dan reranker.

### Fase 2 — Implementasi Sidecar HTTP & Registrasi
- Bangun `services/embedding-worker/` (`axum` + `fastembed` + idle TTL unload + hash cache + `/health`).
- Konsultasi dan daftarkan port baru di `config/port-registry.json` serta entri worker di `config/worker-registry.json`.
- Sediakan unit `systemd --user` atau runner terkontrol.

### Fase 3 — Integrasi Ekosistem (Zero-Downtime, Fallback ke Ollama)
- Tambahkan adapter opsional di `shared/embedding_client.py` (aktif via flag/env, fallback otomatis ke Ollama bila sidecar mati).
- Aktifkan jalur `384-d` (`memory`) lebih dulu karena terbukti `cosine_similarity = 0,999999` (nol kebutuhan *re-embed*).
- Hubungkan `/v1/rerank` ke `knowledge_search` dan `satria-librechat-rag` (`:8109`).

### Fase 4 — *Shadow Index Multilingual* (Opsional)
- Uji *dual-write* / *shadow index* model *multilingual* pada satu korpus uji (`puu:produk-hukum:ocr`), bandingkan kualitas *retrieval* (MRR/Recall@5) terhadap indeks lama sebelum keputusan migrasi penuh.

---

## 4. Kriteria Keberhasilan & Risiko

| Kriteria | Target | Mitigasi Risiko |
|---|---|---|
| RSS idle (setelah TTL unload) | ≤ 15 MiB | Timer TTL melepas sesi `ort` saat idle |
| Presisi 384-d (`memory`) | *Cosine sim* ≥ 0,999 vs `all-minilm` | Sudah terverifikasi `0,999999` di PoC Fase 5.1 |
| Ketahanan kegagalan | Fallback ke Ollama tetap aktif | `shared/embedding_client.py` menjaga jalur Ollama sebagai cadangan |
| Integritas indeks lama | Tidak merusak vektor `knowledge_v2.db` | Perubahan model 768-d wajib lewat *shadow index* atau *re-embed* eksplisit |
