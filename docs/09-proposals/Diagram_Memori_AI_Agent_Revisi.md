# Diagram Memori AI Agent — Versi Revisi
### (Retrieval Paralel + Write/Consolidation Path + Field Tambahan)

---

## 1. Sequence Diagram — Read Path (Retrieval Paralel + Router)

Perubahan utama: ada **lightweight router** dulu untuk menentukan memori mana yang relevan, lalu retrieval berjalan **paralel**, dan `ImplicitMemory` dipindah jadi proses async (tidak blocking jawaban).

```mermaid
sequenceDiagram
    participant User as Pengguna
    participant Agent as Agen AI
    participant Router as Memory Router (ringan)
    participant Working as Memori Kerja
    participant Recent as Memori Percakapan Terkini
    participant Profile as Memori Profil Pengguna
    participant Explicit as Memori Eksplisit
    participant Durable as Memori Tahan Lama
    participant Implicit as Memori Implisit (async)

    User->>Agent: Kirim pertanyaan/instruksi
    Agent->>Working: Simpan pesan masuk (context sementara)
    Agent->>Router: Tentukan memori apa saja yang relevan

    par Retrieval paralel (hanya yang relevan)
        Router->>Recent: Ambil ringkasan percakapan terakhir
        Router->>Profile: Ambil preferensi & tujuan pengguna
        Router->>Explicit: Cek instruksi "ingat..." tersimpan
        Router->>Durable: Ambil fakta jangka panjang (semantic search)
    end

    Recent-->>Agent: ringkasan
    Profile-->>Agent: preferensi
    Explicit-->>Agent: instruksi tersimpan
    Durable-->>Agent: fakta relevan

    Agent->>Agent: Gabungkan seluruh konteks (context assembly)
    Agent->>User: Kirim jawaban

    Note over Agent,Implicit: Setelah respons terkirim, proses lanjut async
    Agent-)Implicit: Analisis pola interaksi (background job, tidak blocking)
```

---

## 2. Sequence Diagram — Write & Consolidation Path (BARU)

Ini diagram baru yang sebelumnya tidak ada. Menjelaskan bagaimana fakta baru masuk, siapa yang memprosesnya, dan bagaimana konflik/duplikasi ditangani.

```mermaid
sequenceDiagram
    participant User as Pengguna
    participant Agent as Agen AI
    participant Orchestrator as AI Orchestrator (ekstraksi)
    participant Explicit as Memori Eksplisit
    participant Profile as Memori Profil Pengguna
    participant Durable as Memori Tahan Lama
    participant Consolidator as Consolidation Job

    Agent->>User: (setelah jawaban terkirim)
    Agent-)Orchestrator: Kirim turn percakapan untuk ekstraksi fakta (async)

    alt User eksplisit bilang "ingat bahwa..."
        Orchestrator->>Explicit: Simpan instruksi eksplisit (source=user, confidence=high)
    else Fakta tersirat dari percakapan
        Orchestrator->>Orchestrator: Ekstrak calon fakta/preferensi (LLM call)
        Orchestrator->>Consolidator: Kirim calon fakta baru
    end

    Consolidator->>Durable: Cek fakta serupa sudah ada? (similarity/embedding search)
    alt Fakta baru, tidak ada duplikat
        Consolidator->>Durable: Simpan fakta baru (source=inferred, confidence=medium)
    else Fakta mirip/kontradiktif ditemukan
        Consolidator->>Consolidator: Resolusi konflik (merge / timestamp terbaru menang / flag review)
        Consolidator->>Durable: Update fakta (versioning, updated_at)
    end

    Consolidator->>Profile: Update preferensi pengguna jika relevan
    Note over Consolidator,Durable: Semua write bersifat idempotent & audit-able
```

---

## 3. Class Diagram — Dengan Field Tambahan untuk Implementasi Nyata

Ditambahkan: `scope_type/scope_id` (personal vs grup), `created_at/expires_at` (retention), `source/confidence` (audit & trust), `embedding_vector` (semantic search di Durable Memory), dan `version` (untuk konsolidasi/konflik).

```mermaid
classDiagram
    class Memory {
        +scope_type: enum(personal, group)
        +scope_id: string
        +created_at: datetime
        +updated_at: datetime
        +retrieve()
        +store()
    }

    class WorkingMemory {
        +context: string
        +temporaryData: map
        +ttl_seconds: int
        +update()
    }

    class RecentConversationMemory {
        +summary: string
        +lastTurns: list
        +expires_at: datetime
        +getSummary()
    }

    class UserProfileMemory {
        +preferences: map
        +goals: list
        +source: enum(explicit, inferred)
        +confidence_score: float
        +getPreference()
        +upsertPreference()
    }

    class ExplicitMemory {
        +userInstructions: list
        +source: string
        +priority: int
        +recall()
        +invalidate()
    }

    class DurableMemory {
        +facts: list
        +knowledgeBase: string
        +embedding_vector: vector
        +source: enum(explicit, inferred, external)
        +confidence_score: float
        +version: int
        +expires_at: datetime nullable
        +queryFact()
        +queryBySimilarity()
    }

    class ImplicitMemory {
        +pattern: string
        +last_analyzed_at: datetime
        +infer()
        +analyze()
    }

    class ConsolidationJob {
        +detectDuplicate()
        +resolveConflict()
        +mergeFacts()
    }

    Memory <|-- WorkingMemory
    Memory <|-- DurableMemory
    Memory <|-- ImplicitMemory
    Memory <|-- ExplicitMemory
    Memory <|-- UserProfileMemory
    Memory <|-- RecentConversationMemory

    ConsolidationJob ..> DurableMemory : write/update
    ConsolidationJob ..> UserProfileMemory : write/update
```

---

## 4. Component Diagram — Dengan Router & Consolidation Job

```mermaid
graph TB
    subgraph AI_Agent[Agen AI - Node.js Bot]
        R[Memory Router]
        W[Memori Kerja]
    end

    subgraph Orchestrator[AI Orchestrator - Python]
        EX[Fact Extraction]
        CJ[Consolidation Job]
    end

    subgraph Storage[Storage Terpusat]
        RC[Memori Percakapan Terkini]
        UP[Memori Profil Pengguna]
        EM[Memori Eksplisit]
        DM[Memori Tahan Lama]
        IM[Memori Implisit]
    end

    G[Pengguna] -->|pesan| R
    R -->|paralel query| RC
    R -->|paralel query| UP
    R -->|paralel query| EM
    R -->|paralel query| DM
    RC & UP & EM & DM -->|hasil| W
    W -->|jawaban| G

    G -.->|turn percakapan, async| EX
    EX -->|calon fakta| CJ
    CJ -->|write/update| DM
    CJ -->|write/update| UP
    W -.->|batch/background| IM
```

---

## 5. Ringkasan Perubahan dari Versi Awal

| Aspek | Versi Awal | Versi Revisi |
|---|---|---|
| Retrieval | Serial (satu-satu) | Paralel, hanya memori relevan (via router) |
| Implicit Memory | Bagian dari hot-path jawaban | Proses async/background setelah respons dikirim |
| Write path | Tidak ada | Diagram terpisah: extraction → consolidation → write |
| Konflik/duplikasi fakta | Tidak dibahas | Ditangani `ConsolidationJob` (similarity check, merge, versioning) |
| Field data | Minim (hanya nama & tipe dasar) | + `scope_type/scope_id`, `source`, `confidence_score`, `embedding_vector`, `expires_at`, `version` |
| Selektivitas | Semua memori selalu dipanggil | Router menentukan mana yang perlu diquery per pesan |
