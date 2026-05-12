# System Workflow

Dokumen ini menjelaskan alur kerja rinci dari berbagai subsistem dalam proyek MCP Universal.

## 1. Alur Interaksi Global (High-Level Interaction)

Sistem beroperasi sebagai jembatan antara User/IDE dan berbagai kapabilitas otonom.

```mermaid
sequenceDiagram
    participant User
    participant IDE as Agent/IDE
    participant Main as Agents (Layer 4)
    participant Skill as Skills (Layer 3)
    participant Execution as Tools (Layer 2)
    participant Memory as Knowledge Base (LTM)
    participant External as External Services

    User->>IDE: Memberikan Perintah
    IDE->>Main: Request Eksekusi (MCP Protocol)
    
    Main->>Skill: PlanningSkill: Breakdown Task
    Skill-->>Main: Execution Plan
    
    loop Per Step in Plan
        alt Task Technical
            Main->>Skill: Invoke Domain Skill (e.g., Coding)
            Skill->>Execution: Execute Tool (File/Shell)
            Execution-->>Skill: Raw Result
            Skill-->>Main: Evaluated/Formatted Result
        else Task Knowledge
            Main->>Memory: Search Context (pgvector)
            Memory-->>Main: Relevant Context
        else Task Eksternal
            Main->>External: Call Integration (Vane/TG/WA)
            External-->>Main: Service Response
        end
    end

    Main-->>IDE: Response Akhir
    IDE-->>User: Tampilkan Hasil
```

## 2. Alur Kerja Memori (LTM Workflow)

Sistem memori bertindak sebagai "otak" persisten yang menyimpan pengalaman dan pengetahuan proyek.

### A. Penyimpanan Konteks (Context Storage)
Setiap interaksi atau perubahan kode yang signifikan disimpan untuk referensi masa depan.
1.  **Input Capture**: Data teks (chat, kode, docs) diterima.
2.  **Chunking**: Data dipecah menjadi segmen-segmen logis.
3.  **Embedding**: Setiap chunk diubah menjadi vektor menggunakan model embedding.
4.  **Storage**: Vektor dan metadata (timestamp, source) disimpan ke PostgreSQL (`pgvector`).

### B. Retrieval & Recall
Saat agen bekerja, ia memanggil memori untuk memahami konteks.
1.  **Query**: Agen mengirimkan query terkait tugas saat ini.
2.  **Similarity Search**: Database mencari vektor yang memiliki jarak cosine terdekat.
3.  **Filtering**: Hasil difilter berdasarkan relevansi dan recency.
4.  **Context Injection**: Informasi yang relevan dikembalikan ke agen sebagai konteks prompt.

### C. Automated Learning Loop
Mekanisme untuk meningkatkan performa seiring waktu.
1.  **Task Completion**: Sub-agent menyelesaikan tugas.
2.  **Experience Extraction**: Sistem mengekstrak pola solusi (misal: "Cara fix bug X").
3.  **Experience Archival**: Solusi sukses disimpan sebagai "Experience Entry" khusus di memori.
4.  **Future Planning**: Saat tugas serupa muncul, planner mengambil Experience Entry ini untuk memandu strategi.

## 3. Alur Kerja Eksekusi Otonom (Unified Execution)

Sistem MCP Unified dirancang untuk menyelesaikan tugas teknis secara mandiri melalui 4-layer architecture.

### Tahap 1: Inisialisasi & Perencanaan (Layer 4)
- **Input**: User Prompt melalui protokol MCP.
- **Agents (Layer 4)**:
    1. Menganalisis permintaan menggunakan LLM profile.
    2. Mengambil konteks historis dari Knowledge Base (LTM).
    3. Memanggil `PlanningSkill` (Layer 3) untuk membuat rencana eksekusi (Implementation Plan).

### Tahap 2: Komposisi & Eksekusi (Layer 3 & 2)
- **Skills (Layer 3)**:
    1. Menerima instruksi dari Agent.
    2. Menentukan komposisi tool yang diperlukan (misal: Read -> Analyze -> Write).
    3. Memanggil **Tools (Layer 2)** untuk eksekusi konkret.
- **Tools (Layer 2)**:
    1. Menjalankan operasi I/O (File, Shell, Database).
    2. Menjalankan validasi keamanan (Security Whitelist).
    3. Mengembalikan hasil mentah ke Skill Layer untuk evaluasi.

### Tahap 3: Self-Correction & Pelaporan
- Jika eksekusi gagal, Intelligence Layer akan melakukan analisis error dan merencanakan ulang (Self-Healing).
- Jika sukses, hasil akhir dikirimkan kembali ke IDE/User.

---

## 4. Integrasi Layanan Eksternal

MCP Unified bertindak sebagai hub untuk layanan eksternal:
1. **Vane AI Search**: Layanan riset berbasis SearxNG dan Groq untuk sintesis informasi web dan hukum secara cerdas.
2. **Telegram/WhatsApp**: Pengiriman notifikasi dan laporan status sistem.
3. **SQL Server**: Akses data terstruktur lintas-basis data melalui tool khusus.
4. **OpenHands**: Integrasi dengan lingkungan sandbox untuk tugas pengembangan yang kompleks.
---

## 5. Alur Data Korespondensi (Correspondence Data Lifecycle)

Sistem korespondensi menggunakan arsitektur **3-Layer Data Refinement** untuk mengubah data mentah dari lapangan menjadi entitas informasi yang siap digunakan oleh AI.

### Layer 1: Staging Area (Raw Pool)
*   **Tabel**: `korespondensi_raw_pool`
*   **Karakteristik**: Berisi data mentah hasil sinkronisasi langsung dari berbagai Spreadsheet unit (SUPD I-IV, PEIPD, Sekretariat).
*   **Fungsi**: Titik masuk pertama tanpa validasi ketat, menjaga integritas riwayat entri asli.

### Layer 2: Workspace Unit (Internal Buffer)
*   **Tabel**: `surat_masuk_puu_internal` & `surat_dari_luar_bangda`
*   **Karakteristik**: Filter selektif dari Layer 1 berdasarkan relevansi unit (misal: "jejak" PUU pada kolom posisi/disposisi).
*   **Fungsi**: Tempat penambahan metadata internal yang tidak ada di sumber (PIC, catatan, progres internal, dan disposisi lanjutan).

### Layer 3: Unified Entity (Intelligence Bridge)
*   **Tabel**: `mcp_korespondensi_unified`
*   **Karakteristik**: Jembatan antara data fisik (OCR Dokumen) dan metadata database (Layer 2).
*   **Fungsi**: Menyatukan "Tubuh Dokumen" (file fisik) dengan "Jiwa Metadata" (data database).
*   **Tantangan**: Memerlukan sinkronisasi berbasis *Fuzzy Matching* untuk mengatasi ketidaksempurnaan hasil OCR.
