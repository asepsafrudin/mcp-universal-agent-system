# Proposal Arsitektur: Memory Distillation (STM-LTM-Knowledge)

Arsitektur ini bertujuan untuk mengubah tumpukan data mentah (raw tokens) menjadi pengetahuan terstruktur (structured knowledge) melalui dua lapisan distilasi (Quantize Layers).

## 1. Konsep Arsitektur: Memory Distillation Pipeline

| Layer | Karakteristik | Peran | Penyimpanan |
| :--- | :--- | :--- | :--- |
| **STM** | Raw, Volatile, Mahal | Context Window aktif | RAM / LLM Cache |
| **Quantize 1** | Semantic Compression | Buang noise, ekstrak fakta | LLM Prompting |
| **LTM** | Dense, Searchable | Memori jangka panjang | PostgreSQL (`pgvector`) |
| **Quantize 2** | Synthesis & Abstraction | Pola, aturan, generalisasi | LLM Analysis |
| **Knowledge** | Structured, Static | Kebenaran tunggal (Truth) | Graph / JSON / Docs |

---

## 2. Rencana Implementasi Teknis

### Phase 1: Quantize Layer 1 (Semantic Compressor)
*Tujuan: Mengurangi token LTM hingga 70-80% tanpa kehilangan informasi kunci.*

- **Action**: Implementasi `memory_distill_v1` tool.
- **Workflow**:
    1. Ambil 20-30 pesan terakhir dari STM.
    2. Jalankan prompt "Dense Synthesis":
       ```text
       Extract:
       - KEY_ENTITIES: [list]
       - CORE_FACTS: [list]
       - ACTION_TAKEN: [summary]
       - OUTCOME: [success/fail]
       Remove: Conversational filler, repetitive code, greetings.
       ```
    3. Simpan output terkompresi ke `ltm_entries`.

### Phase 2: LTM Optimization (The Bridge)
- **Action**: Update skema `ltm_entries` untuk mendukung metadata "Abstraction Level".
- **Fields**:
  - `raw_content`: Teks asli (opsional).
  - `dense_content`: Hasil Quantize 1.
  - `entities`: JSON array untuk filtering cepat.
  - `embedding`: Vektor dari `dense_content` (FLOAT32).

### Phase 2.5: Vector Quantization & Indexing (HNSW)
*Tujuan: Menghemat penggunaan RAM (hingga 50%) dan mempercepat pencarian (bypass 99% data).*
- **Action**: Membuat HNSW Index dengan *Halfvec Quantization* di PostgreSQL.
- **Teknis**: Tipe data `embedding` dibiarkan 32-bit (tingkat presisi tinggi). Namun, indeks pencarian dikonversi menjadi 16-bit: `CREATE INDEX ON knowledge_documents USING hnsw ((embedding::halfvec(768)) halfvec_cosine_ops);`
- **Hybrid Search**: Implementasi pre-filter metadata di tingkat query SQL sebelum proses kalkulasi vektor.

### Phase 2.6: Semantic Caching (Redis)
*Tujuan: Mem-bypass penuh pemrosesan SQL untuk kueri yang identik atau sangat mirip secara semantik.*
- **Action**: Simpan hasil pencarian vektor (`embedding` dari kueri) ke dalam Redis.
- **Workflow**: Jika kueri masuk memiliki nilai semantik yang menyamai *cache* yang valid, sistem mengembalikan hasil dari Redis dalam <5 milidetik, tanpa menyentuh PostgreSQL atau model Embedding.

### Phase 3: Quantize Layer 2 (Knowledge Abstractor)
*Tujuan: Menghindari redundansi dan membangun pola (Patterns).*

- **Action**: Background job `knowledge_synthesizer.py`.
- **Workflow**:
    1. Ambil N entitas serupa dari LTM (misal: "FastAPI Error").
    2. Minta LLM melakukan sintesis: "Berdasarkan 5 error terakhir, apa aturan umum (pattern) untuk mencegah ini?"
    3. Output: Satu "Knowledge Entry" yang merangkum 5 LTM entry tersebut.
    4. Tandai LTM entry terkait sebagai `archived` atau `subsumed`.

### Phase 4: Knowledge Agent (Ontology Layer)
- **Action**: Implementasi `KnowledgeAgent` yang mengelola `docs/knowledge/ontology.json`.
- **Structure**:
  ```json
  {
    "concepts": {
      "DatabaseMigration": {
        "best_practice": "Use migrate_korespondensi_to_postgres.py for all PG tasks",
        "related_ltm_ids": [102, 145]
      }
    }
  }
  ```
- **Benefit**: Agent cukup membaca file ini (0 token storage) untuk mendapatkan konteks arsitektur besar.

---

## 3. Feedback Loop: "Knowledge-Guided STM"

Agar Knowledge Agent berguna, ia harus membimbing STM:
1. **Recall Trigger**: Saat Task dimulai, Agent memanggil `recall_knowledge(task_keywords)`.
2. **Context Injection**: Knowledge Layer memberikan "Aturan Emas" (Golden Rules) ke STM.
3. **Outcome**: Agent tidak melakukan kesalahan yang sama yang sudah "terdistilasi" ke Knowledge Layer.

---

## 4. Rekomendasi Tools & Model
- **Quantize 1**: Gemini 1.5 Flash (Sangat cepat, murah, jendela konteks besar).
- **Quantize 2**: Gemini 1.5 Pro (Penalaran kuat untuk abstraksi pola).
- **Storage**: PostgreSQL dengan `pgvector` untuk LTM, Git-managed Markdown/JSON untuk Knowledge.

---

## 5. Next Steps
1. [ ] Buat script `scripts/quantize_stm_to_ltm.py`.
2. [ ] Definisikan skema `ontology.json` di `docs/00-meta`.
3. [ ] Integrasikan `memory_save` dengan auto-distillation.

> [!IMPORTANT]
> Arsitektur ini memindahkan beban kerja dari "Searching" (mencari di ribuan dokumen) ke "Knowing" (memahami pola yang sudah disintesis).
