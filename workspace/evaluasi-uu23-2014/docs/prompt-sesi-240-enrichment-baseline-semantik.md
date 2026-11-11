# Rencana TASK-240 — Enrichment Baseline Semantik UU 23/2014 (Opsi A)

**Status:** `RENCANA` — **belum dieksekusi**, menunggu go-ahead owner.
**Keputusan owner (2026-10-21):** Opsi **A** dipilih — *enrichment sidecar, 768-d, tabel terpisah*.
**Asal gagasan:** insight eksternal `enrichment_baseline_uu_pgvector.md` (rekap konsep *Pasal Knowledge Base*
+ hybrid search RRF), disaring terhadap kondisi riil repositori ini.
**Sifat:** brief arsip. Jangan dijalankan sebelum ada token eksplisit.

---

## 1. Ringkasan keputusan

Bangun **tabel sidecar** `uu23_pasal_semantic` berisi lapisan pengayaan semantik per pasal
(411 baris), di-embed dengan **model yang sama** dengan store yang ada (`nomic-embed-text`, **768-d**),
lengkap dengan index **HNSW** dan **GIN `tsvector`** untuk pencarian hibrida (RRF).

**Alasan menolak opsi lain:**

| Opsi | Isi | Alasan ditolak |
| :--- | :--- | :--- |
| B | Tambah kolom `tsvector` + enrichment JSONB ke `knowledge_documents` | Mengotori store umum 7.374 dok; rollback sulit; blast radius besar |
| C | `bge-m3` 1.024-d sebagai tabel kedua | Dimensi baru + dependensi model baru sebelum ada bukti A gagal; melanggar semangat `AGENTS.md` §5 bila dicampur |

Opsi A menjaga **nol perubahan** pada `knowledge_documents` dan pada baseline relasional
`uu23_lampiran_kewenangan` (492 atom). Rollback = `DROP TABLE uu23_pasal_semantic`.

---

## 2. Fakta baseline terverifikasi (2026-10-21, read-only probe)

Angka di bawah **bukan asumsi** — diukur langsung ke `mcp_knowledge`.

| Objek | Nilai | Catatan |
| :--- | :--- | :--- |
| `pgvector` | **0.6.0** | belum ada `hnsw.iterative_scan` (butuh ≥0.8) |
| `knowledge_documents` | **7.794** baris total; **7.374** ber-embedding 768-d; **420** NULL | index HNSW tunggal `m=16, ef_construction=64` |
| namespace `legal_regulations` | **584** | = **411 pasal + 9 penjelasan umum + 164 lampiran sub-urusan** |
| `uu23_pasal` | 411 | **tidak punya kolom `penjelasan`** |
| `uu23_ayat` / `uu23_butir` | 1.425 / 819 | granularitas ayat sudah ada secara relasional |
| `uu23_lampiran_kewenangan` / `_butir` | 492 / 579 | baseline PG yang selama ini disebut "492" |
| `to_tsvector('indonesian', ...)` | **berfungsi** | stem: "pemerintahan" → `perintah` |
| Pasal dengan penjelasan "Cukup jelas." | **273 / 411** | nilai komponen Penjelasan hanya untuk ~138 pasal |
| Panjang dokumen pasal | 342 ≤1.800 char; **69 > 1.800 char**; Pasal 1 = 9.709 char | `get_embedding()` memotong `[:1800]` |

### 2.1 Dua cacat retrieval yang WAJIB dihormati desain baru

1. **Zero-result HNSW + filter namespace (TASK-234, masih hidup).**
   Reproduksi: 2 dari 3 query relevan mengembalikan **0 baris** dengan planner default
   (`WHERE namespace='legal_regulations'` + `ORDER BY embedding <=> ...`); baru muncul setelah
   `SET LOCAL enable_indexscan=off; enable_bitmapscan=off`.
   Fallback exact-scan hanya ada di `core/mcp-unified/knowledge/stores/pgvector.py` —
   **tidak** di jalur SQL mentah. Implementasi hybrid baru **wajib** memakai fallback yang sama.

2. **Ambang cosine absolut 0,55 tidak berfungsi pada korpus ini.**
   Hasil ukur exact scan di `legal_regulations`:

   | Query | Top-1 cosine |
   | :--- | ---: |
   | "Sanksi administratif bagi kepala daerah yang melanggar ketentuan" (relevan) | **0,7493** |
   | "Daerah kehilangan diskresi karena semua pedoman teknis dikunci pemerintah pusat" (relevan) | **0,6948** |
   | "resep rendang padang yang enak dan empuk" (**tidak relevan**) | **0,6519** |

   Selisih query relevan vs tidak relevan = **0,043**; margin top1–top2 pada query sah = **0,0011**.
   `abstention_cosine_threshold = 0.55` dari insight akan **meloloskan keduanya**.
   → Ambang wajib **dikalibrasi dari set berlabel**, bukan diwarisi dari dokumen lain.

### 2.2 Cacat pada skrip insight yang tidak boleh disalin apa adanya

- `bge-m3` 1.024-d → **diganti** 768-d (model store yang ada).
- `FULL OUTER JOIN` + `JOIN ... ON p.id = COALESCE(s.id, l.id)` → berpotensi menggandakan/menghapus baris.
- `LIMIT 20` di kedua CTE → RRF bias korpus.
- `temperature=0` **bukan** jaminan deterministik lintas run → butuh cache + hash.
- Header boilerplate ±200 char ("UNDANG-UNDANG REPUBLIK INDONESIA NOMOR 23 TAHUN 2014 …")
  mendominasi vektor → **dikeluarkan** dari `enriched_composite_text`.

---

## 3. Skema target

```sql
CREATE TABLE uu23_pasal_semantic (
    pasal_id        INTEGER PRIMARY KEY REFERENCES uu23_pasal(id) ON DELETE CASCADE,
    pasal_sha256    CHAR(64) NOT NULL,          -- sha256(nomor|ayat|teks batang tubuh asli)
    versi_prompt    VARCHAR(32) NOT NULL,       -- mis. "enrich-v1"
    model_llm       VARCHAR(120) NOT NULL,      -- provenance, bukan rahasia
    model_embedding VARCHAR(64)  NOT NULL,      -- wajib "nomic-embed-text"

    intensi_norma   TEXT NOT NULL,
    subjek_hukum    TEXT[] NOT NULL DEFAULT '{}',
    objek_hukum     TEXT[] NOT NULL DEFAULT '{}',
    sinonim         TEXT[] NOT NULL DEFAULT '{}',
    potensi_isu     TEXT[] NOT NULL DEFAULT '{}',
    relevansi_lampiran BOOLEAN NOT NULL DEFAULT FALSE,

    enriched_composite_text TEXT NOT NULL,      -- tanpa header boilerplate
    embedding       vector(768),
    ts_lexeme       tsvector GENERATED ALWAYS AS (
                        to_tsvector('indonesian',
                            coalesce(enriched_composite_text, ''))
                    ) STORED,
    dibuat_pada     TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_uu23_pasal_sem_hsnw ON uu23_pasal_semantic
    USING hnsw (embedding vector_cosine_ops) WITH (m=16, ef_construction=64);
CREATE INDEX idx_uu23_pasal_sem_fts  ON uu23_pasal_semantic USING gin (ts_lexeme);
```

**Guardrail skema (wajib ditegakkan di kode, bukan komentar):**
- Tolak penulisan bila `vector_dims(embedding) <> 768` atau `model_embedding <> 'nomic-embed-text'`.
- `pasal_sha256` = kunci idempotensi: baris dengan hash sama **tidak** dipanggil LLM ulang.
- `enriched_composite_text` **tidak** dipotong 1.800 char untuk disimpan; pemotongan hanya di sisi
  embedding dan jumlahnya dicatat.

---

## 4. Fase & gate

### Fase 0 — Kalibrasi & kontrak (read-only)
- Bentuk **set berlabel** ≥30 query per kelas: (a) kata kunci eksplisit pasal, (b) bahasa populer/akademis,
  (c) topik di luar UU (harus abstain). Label = pasal acuan yang disetujui manusia.
- Ukur baseline **sekarang** (dense-only, 584 dok) pada set itu: recall@5, MRR, top-1 cosine, top1–top2 margin.
- Tentukan `abstention`: kandidat = margin relatif + quantile dari kelas (c). **Bukan** angka 0,55.
- Tetapkan kontrak Pydantic enrichment + `versi_prompt`.
- **Gate 0:** set berlabel tersimpan (JSON), metrik baseline tercatat, aturan abstain terpilih beserta
  bukti numeriknya, nol mutasi DB.

### Fase 1 — Enrichment LLM (411 pasal, idempoten)
- Skrip: baca `uu23_pasal` + `teks` ayat/butir + `penjelasan` dari
  `inputs/naskah/uu23_2014_naskah_asli.json`; panggil LLM dengan kontrak Pydantic; cache per
  `pasal_sha256 + versi_prompt` di `storage/` (JSON), **dry-run default**.
- Tidak memanggil LLM untuk 273 pasal "Cukup jelas." kecuali `intensi_norma`/`sinonim` tetap dibutuhkan
  → keputusan D2 di §6.
- Bangun `enriched_composite_text` **tanpa** header boilerplate.
- **Gate 1:** cache lengkap, 0 panggilan ganda, review sampling ≥20 pasal oleh owner, biaya (token/waktu)
  terdokumentasi, belum ada tulis DB.

### Fase 2 — Ingesti & embedding (tabel baru)
- `--apply` + token wajib. Snapshot `storage/backups/task-240/` + pembuktian `vector_dims = 768` untuk 411 baris.
- Rolling kosong (0 baris) diperbolehkan sebagai langkah pertama untuk membuktikan rollback.
- **Gate 2:** 411/411 baris terisi, 0 NULL embedding, `pasal_sha256` 411 unik, kedua index aktif,
  `knowledge_documents` **tidak berubah** (7.794 baris / 7.374 embedding / namespace 584 tetap).

### Fase 3 — Hybrid search RRF
- Query: CTE semantik + CTE leksikal → RRF (`k=60`), dengan **fallback exact-scan** bila hasil kosong
  (menghormati §2.1 butir 1). Bobot awal 0,7/0,3 **hanya titik awal**, bukan dogma.
- Output selalu menyertakan `pasal_sha256`, `nomor_pasal`, `nomor_ayat`, metrik per-metode, dan status
  `ABSTAIN` + alasan.
- **Gate 3:** recall@5 pada set berlabel **≥ baseline Fase 0** dan abstain benar pada kelas (c)
  (target ≥90% kelas (c) benar-abstain); p95 latensi tercatat.

### Fase 4 — Uji terhadap acuan nyata
- Evaluasi **hanya** pada **8 dokumen** yang punya kebenaran acuan (`ADA_KOLOM_EKSISTING` +
  `REDLINE_SEMULA_MENJADI`), bukan pada 316 record tanpa acuan.
- Hasil dipakai sebagai **kandidat HITL**, bukan auto-map.
- **Gate 4:** laporan before/after, keputusan owner: lanjut / parkir / buang (`DROP TABLE`).

---

## 5. Batasan keras

- **Jangan** menyentuh `knowledge_documents` (isi, embedding, index) dan `uu23_lampiran_kewenangan` (492).
- **Jangan** memperkenalkan dimensi vektor baru (1.024/384) di DB ini.
- **Jangan** `TRUNCATE`; mutasi hanya via `--apply` + token.
- **Jangan** meng-hardcode ambang abstain; semua ambang berasal dari Fase 0.
- **Jangan** mengklaim hasil dari satu query; gunakan set berlabel + metrik before/after.
- Tanpa `sudo`; Python lewat `/home/aseps/MCP/.venv/bin/python`; hasil ke `storage/`, kode ke `scripts/`.

## 6. Keputusan yang MASIH terbuka (harus dijawab sebelum Fase 1)

> [!IMPORTANT]
> **D1 — Provider LLM.** Ollama lokal (`qwen2.5:14b`) → gratis, lambat, kualitas menengah;
> Groq Tier-1 → cepat/murah tapi data keluar; RunPod vLLM → menengah.
> **Rekomendasi:** Ollama lokal untuk 411 pasal, karena enrichment hanya sekali jalan dan
> seluruh isi adalah dokumen publik.
>
> **D2 — 273 pasal "Cukup jelas.".** (a) tetap di-enrich penuh; (b) hanya `intensi_norma` + `sinonim`
> (tanpa HyDE); (c) lewati dan biarkan dense-only.
> **Rekomendasi:** (b) — biaya turun ~2/3, kualitas pencarian tetap terjaga.
>
> **D3 — Cakupan ayat.** Apakah tabel sidecar juga menyimpan baris per-ayat (1.425) atau tetap
> per-pasal dengan ayat di dalam teks komposit.
> **Rekomendasi:** mulai per-pasal; ayat-level = fase lanjutan hanya bila Fase 3 menunjukkan
> resolusi ayat kurang.

## 7. Perintah pemeriksaan (dipakai saat eksekusi)

```bash
cd /home/aseps/MCP
.venv/bin/python scripts/check_embed_dim.py        # pastikan 768
.venv/bin/python scripts/check_rag_status.py       # status namespace
make gate                                          # lint + test repo
```

## 8. Riwayat

| Tanggal | Peristiwa |
| :--- | :--- |
| 2026-10-21 | Rencana disusun dari insight eksternal + probe read-only. Owner memilih **Opsi A**. Status `RENCANA`, belum ada mutasi apa pun. |
