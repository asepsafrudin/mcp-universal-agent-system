# Proposal 14: Arsitektur Memory Graph & Hybrid GraphRAG di MCP Unified

**Dibuat:** 2026-08-28  
**Status:** PROPOSED (Ready for Implementation)  
**Author:** AI Agent (Antigravity) & System Architect  
**Workspace:** `/home/aseps/MCP`

---

## 1. Latar Belakang & Masalah

Sistem **MCP Unified** saat ini memiliki dua pilar penyimpanan pengetahuan:
1. **Long Term Memory (LTM):** Menyimpan ringkasan pengalaman dan percakapan terkuantisasi (PostgreSQL `memories` 384d & SQLite-vec `memory_v2.db` 768d).
2. **Knowledge Base (RAG):** Menyimpan dokumen regulasi (UU 23/2014, NSPK, Perda) dalam potongan teks (*chunks*) berindeks vektor di `knowledge_documents` (pgvector 768d).

### Kelemahan RAG Vektor Murni:
* **Kehilangan Hubungan Struktural (*Relational Blindness*):** RAG vektor murni hanya mencocokkan kemiripan teks kosinus (*cosine similarity*). Ia tidak mengetahui secara pasti hierarki organisasi, silsilah pasal hukum, atau alur disposisi antar pejabat.
* **Kegagalan Penalaran Multi-Hop (*Multi-Hop Reasoning*):** Pertanyaan yang menghubungkan lebih dari 2 entitas (misal: *"Surat tugas apa yang dikeluarkan untuk pejabat X berdasarkan regulasi Y pada bulan Z?"*) sering kali menghasilkan jawaban terfragmentasi atau halusinasi karena potongan teks relevan tersebar di dokumen yang berbeda.

---

## 2. Solusi: Memory Graph (Hybrid GraphRAG)

Mengintegrasikan lapisan graf semantik (*Semantic Knowledge Graph*) langsung di atas database PostgreSQL dan SQLite yang sudah ada, tanpa perlu menambahkan database terpisah yang berat (seperti Neo4j).

```mermaid
flowchart TD
    subgraph Ingestion_Layer["📥 Ekstraksi Entitas & Relasi (Triples)"]
        OCR_Input["📄 Dokumen Vision OCR (Surat/Disposisi)"]
        Chat_Input["💬 Percakapan & LTM Experience"]
        Legal_Input["⚖️ Regulasi UU 23/2014 & NSPK"]
        
        LLM_Triple_Extractor["🤖 LLM Triples Extractor (minicpm-v / qwen2.5-coder / Gemini)"]
    end

    OCR_Input --> LLM_Triple_Extractor
    Chat_Input --> LLM_Triple_Extractor
    Legal_Input --> LLM_Triple_Extractor

    subgraph Storage_Layer["🗄️ Hybrid Graph & Vector Engine"]
        Nodes_Table[("Tabel graph_nodes (Entitas + 768d Vector)")]
        Edges_Table[("Tabel graph_edges (Relasi Berarah & Bobot)")]
        Local_SQLite_Graph[("SQLite Local Graph Mirror (memory_v2.db)")]
    end

    LLM_Triple_Extractor --> Nodes_Table
    LLM_Triple_Extractor --> Edges_Table
    Nodes_Table <--> Local_SQLite_Graph

    subgraph Query_Reasoning["🔍 Multi-Hop Hybrid Reasoning"]
        Tool_FindPath["mcp_graph_find_relation(source, target)"]
        Tool_GetNeighbors["mcp_graph_get_neighbors(node_id, depth)"]
        Tool_HybridSearch["mcp_graph_hybrid_search(query, max_hops)"]
    end

    Nodes_Table --> Query_Reasoning
    Edges_Table --> Query_Reasoning
```

---

## 3. Desain Skema Database (PostgreSQL + pgvector)

### A. Tabel `graph_nodes` (Entitas Pengetahuan)
```sql
CREATE TABLE IF NOT EXISTS graph_nodes (
    id VARCHAR(128) PRIMARY KEY,           -- ID unik: 'surat:000.2.2.4/038/PUU', 'pegawai:198303062008122001', 'regulasi:uu23_2014_pasal373'
    namespace VARCHAR(64) NOT NULL,        -- 'korespondensi', 'dashtu_supd_ii', 'shared_legal', 'antigravity'
    entity_type VARCHAR(32) NOT NULL,      -- 'surat', 'pegawai', 'instansi', 'regulasi', 'lokasi', 'topik'
    name VARCHAR(255) NOT NULL,            -- Nama entitas manusiawi
    summary TEXT,                          -- Ringkasan entitas
    metadata JSONB DEFAULT '{}',           -- Metadata fleksibel (nomor HP, tanggal, NIP, dsb.)
    embedding vector(768),                 -- Embedding 768d (nomic-embed-text) untuk semantic lookup
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_graph_nodes_ns ON graph_nodes(namespace, entity_type);
CREATE INDEX IF NOT EXISTS idx_graph_nodes_name ON graph_nodes(name);
CREATE INDEX IF NOT EXISTS idx_graph_nodes_embed ON graph_nodes USING hnsw (embedding vector_cosine_ops);
```

### B. Tabel `graph_edges` (Relasi Berarah Antar-Entitas)
```sql
CREATE TABLE IF NOT EXISTS graph_edges (
    id BIGSERIAL PRIMARY KEY,
    namespace VARCHAR(64) NOT NULL,
    source_id VARCHAR(128) NOT NULL REFERENCES graph_nodes(id) ON DELETE CASCADE,
    target_id VARCHAR(128) NOT NULL REFERENCES graph_nodes(id) ON DELETE CASCADE,
    relation VARCHAR(64) NOT NULL,         -- 'ditandatangani_oleh', 'merujuk_ke', 'atasan_langsung', 'bertugas_ke', 'membahas_topik'
    weight FLOAT DEFAULT 1.0,              -- Bobot/kekuatan relasi
    metadata JSONB DEFAULT '{}',           -- Konteks relasi (misal: 'tanggal_tugas: 2026-03-05', 'nomor_nota: 038')
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    CONSTRAINT uq_graph_edge UNIQUE (namespace, source_id, target_id, relation)
);

CREATE INDEX IF NOT EXISTS idx_graph_edges_source ON graph_edges(source_id, relation);
CREATE INDEX IF NOT EXISTS idx_graph_edges_target ON graph_edges(target_id, relation);
CREATE INDEX IF NOT EXISTS idx_graph_edges_ns ON graph_edges(namespace);
```

---

## 4. Struktur Modul di `core/mcp-unified/`

```text
core/mcp-unified/memory/graph/
├── __init__.py
├── schema.py          # Pydantic models (Node, Edge, Triple, GraphPath, Subgraph)
├── extractor.py       # LLM Semantic Triple Extractor (Text -> Triples)
├── store_postgres.py  # Async PostgreSQL Graph Adapter (CRUD & Recursive CTE Queries)
├── store_sqlite.py    # Local SQLite Graph Adapter for IDE offline speed
├── traverser.py       # Multi-Hop Graph Traversal Engine (BFS / Shortest Path / Community)
├── hybrid_search.py   # Hybrid GraphRAG (Vector Similarity + Graph Neighbors Fusion)
└── tools.py           # Registrasi MCP Tools ke execution.registry
```

---

## 5. Rencana MCP Tools yang Disediakan

| Nama Tool MCP | Parameter | Deskripsi & Kegunaan |
| :--- | :--- | :--- |
| **`graph_add_triple`** | `source, relation, target, namespace, metadata` | Menambahkan fakta/relasi baru ke dalam graph. |
| **`graph_extract_and_ingest`** | `text, namespace, source_doc_id` | Ekstraksi triples otomatis dari teks/dokumen via LLM dan simpan ke graph. |
| **`graph_get_neighbors`** | `node_id, depth (1-3), relation_filter, namespace` | Menelusuri entitas tetangga hingga N-hop. |
| **`graph_find_relation`** | `source_id, target_id, max_hops, namespace` | Menemukan rantai jalur relasi terpendek (*shortest path*) antara dua entitas. |
| **`graph_hybrid_search`** | `query, namespace, top_k, expand_hops` | Melakukan pencarian vektor kemiripan lalu memperluas konteks dengan entitas terkait di graf (*Hybrid GraphRAG*). |

---

## 6. Contoh Alur Penggunaan Nyata (Use Case)

### Kasus: Disposisi Surat Masuk & Cross-Check Pejabat
1. Surat `PUU03032026_0002` di-OCR oleh Vision Model.
2. `graph_extract_and_ingest` otomatis mengekstrak:
   * `(surat:PUU03032026_0002) -[ditandatangani_oleh]-> (pegawai:Lady_Diana)`
   * `(pegawai:Lady_Diana) -[menjabat_sebagai]-> (jabatan:Analis_Hukum_Ahli_Madya)`
   * `(surat:PUU03032026_0002) -[tujuan_tugas]-> (lokasi:Banten)`
   * `(surat:PUU03032026_0002) -[merujuk_dasar]-> (regulasi:UU23_2014)`
3. Saat pimpinan bertanya via WhatsApp: *"Siapa yang bertugas ke Banten pada Maret 2026 dan apa dasar hukumnya?"*
4. Agent memanggil `graph_hybrid_search` dan langsung mendapatkan jawaban yang 100% faktual tanpa halusinasi.
