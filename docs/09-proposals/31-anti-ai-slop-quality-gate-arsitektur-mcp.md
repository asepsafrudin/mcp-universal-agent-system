# 31 — Arsitektur Anti-AI Slop Quality Gate pada Ekosistem MCP Unified Hub

> **Status:** Draft Proposal (Menunggu Persetujuan Implementasi)  
> **Tanggal:** 17 Desember 2026  
> **Konteks:** Evaluasi & adaptasi pola *Anti-AI Slop Middleware* ke arsitektur modular `servers/` (`config/modular-servers.json`)

---

## 1. Ringkasan Eksekutif & Keputusan Arsitektural

Dokumen ini merumuskan penempatan yang tepat untuk mekanisme deteksi dan pencegahan *AI slop* (keluaran generik, bertele-tele, klise, atau klaim tanpa dasar sumber) di ekosistem **MCP Unified Hub**.

**Keputusan inti:**
1. **TIDAK menerapkan `QualityGuardMiddleware` sebagai *blocker* global** di lapisan transport/protokol `call_tool()` seluruh server MCP (`servers/stdio_runner.py` maupun `servers/base.py`).
2. **MENERAPKAN pendekatan hibrida berbasis domain dan orkestrasi** pada tiga titik yang selaras dengan arsitektur kita saat ini:
   - **Lapis 1 (Deterministik & Ringan):** Aturan deteksi pola *slop* di validator domain konten (khususnya `mcp-office-server` dan `mcp-legal-server`).
   - **Lapis 2 (Quality Gate Orkestrasi):** Tahap verifikasi hasil pada `servers/orchestrator/executor.py` untuk tugas multi-langkah otonom.
   - **Lapis 3 (Sisi Client/Agent):** Rubrik kualitas dan *self-correction* di level Skill & Playbook agent.

---

## 2. Evaluasi Kesesuaian terhadap Arsitektur Aktual

Pendekatan generik yang menempatkan *slop middleware* di depan `LLM Inference` pada `MCP Server` (dengan asumsi stack `mcp-universal-agent-system` dan `CrewAI`) **tidak sesuai** dengan topologi aktual MCP Unified Hub:

| Aspek | Pola Generik (Asumsi Eksternal) | Kondisi Aktual MCP Unified Hub | Implikasi Desain |
|---|---|---|---|
| **Posisi LLM** | LLM berada di belakang MCP Server (`Tool Executor -> LLM Inference`). | **LLM berada di sisi Client/Agent** (Antigravity IDE, LibreChat, Claude Code); MCP Server mengeksekusi aksi deterministik. | Middleware MCP tidak meng-intercept *prompt* percakapan utama, melainkan parameter/hasil tool teknis. |
| **Orkestrator** | Menggunakan `CrewAI` (`Manager Agent` / `Slop Checker Agent`). | Menggunakan suite modular di `config/modular-servers.json` dengan `mcp-decision-server` (`:8009`) dan `mcp-orchestrator-server` (`:8010`). | Peran *Task Validator* lebih tepat ditempatkan di `servers/orchestrator/executor.py`. |
| **Risiko *False Positive*** | Memblokir seluruh input `"prompt"` dan output `str` di `call_tool()`. | Banyak tool mengembalikan teks mentah sah (`read_file`, `extract_text_pdf`, `ocr_extract_text`, `vane_search`). | Pemblokiran global berisiko mematahkan pipeline ekstraksi dokumen & OCR. |
| **Guard Lintas-Server** | Belum terdefinisi selain *slop filter*. | Sudah memiliki `servers/security_primitives.py` (`scrub_sensitive_data`, `append_tool_call_log`) dan `servers/capability_guard.py` (`enforce_capability`). | Lapisan keamanan & RBAC tetap terpisah dari validasi kualitas konten. |

---

## 3. Arsitektur Target (Hibrida 3 Lapis)

```mermaid
flowchart TD
    A["Client / Agent (IDE, LibreChat, Bot)<br/>Lapis 3: Skill & Playbook Self-Correction"] -->|Tool Call| B["Transport & Security Layer<br/>(stdio_runner.py, security_primitives.py, capability_guard.py)"]
    B -->|Tool Infrastruktur / Read-Only<br/>core, document, memory, knowledge| C["Eksekusi Langsung (Tanpa Slop Blocker)"]
    B -->|Tool Produksi Naskah / Analisis<br/>office, legal| D["Lapis 1: Domain Content Validator<br/>(Cek Klise, Struktur, & Sitasi)"]
    B -->|Tugas Multi-Langkah Otonom<br/>orchestrator| E["Lapis 2: Orchestrator Quality Gate<br/>(executor.py: Evaluasi Output & Retry/HITL)"]

    D -->|Warning / Skor Kualitas| F["Hasil Terstruktur ke Client"]
    E -->|Lolos Gate| F
    E -->|Gagal Gate| G["Revisi / Retry Terbatas atau Eskalasi HITL"]

    style D fill:#e8f5e9,stroke:#2e7d32,stroke-width:2px
    style E fill:#fff3e0,stroke:#ef6c00,stroke-width:2px
    style C fill:#e3f2fd,stroke:#1565c0,stroke-width:1px
```

### Lapis 1 — Deterministic Slop & Format Guard (Domain Content Validator)
Ditempatkan khusus pada modul validasi dokumen/naskah (misalnya di `servers/office/tools/`), bukan di `servers/base.py`:
- **Deteksi Frasa Klise & Pengisi (*Filler*):** mendeteksi frasa generik LLM yang tidak lazim pada naskah dinas/laporan resmi (mis. pembuka/penutup klise tanpa substansi, klaim normatif berlebihan).
- **Verifikasi Ketertelusuran (*Grounding Check*):** menandai paragraf yang memuat angka, persentase, atau dasar hukum tanpa rujukan dokumen/sumber yang jelas.
- **Sifat Respons:** mengembalikan **peringatan terstruktur (`warnings` / `quality_score`)**, tidak membuang data mentah secara diam-diam agar pengguna/agent tetap bisa melakukan perbaikan.

### Lapis 2 — Semantic Quality Gate di Orkestrator
Ditempatkan pada alur eksekusi di `servers/orchestrator/executor.py`:
- Hanya aktif untuk tugas orkestrasi bertingkat yang menghasilkan sintesis/keluaran akhir (bukan untuk pemanggilan tool tunggal deterministik).
- Memeriksa kesesuaian output terhadap *acceptance criteria* tugas.
- Jika gagal gate: memicu *retry* terbatas atau mengembalikan status eksplisit untuk tinjauan manusia (*Human-in-the-Loop*), sesuai prinsip fail-explicit di `executor.py` (tanpa *mocking* atau mengembalikan hasil kosong seolah sukses).

### Lapis 3 — Playbook & Skill Agent (Sisi Client)
Memperkuat rubrik kualitas pada `.agents/skills/` (seperti `laporan-rapat-harness`, `notulensi-moderator`, `deckcraft-paparan`) agar LLM klien melakukan penyaringan sejak tahap penyusunan draf, sebelum menyentuh tool generator dokumen (`DOCX`/`PPTX`/`HTML`).

---

## 4. Batasan & Invariant Operasional

1. **Pengecualian Mutlak Tool Infrastruktur:** Tool pada `mcp-core-server`, `mcp-document-server`, `mcp-memory-server`, dan `mcp-knowledge-server` yang membaca berkas, menjalankan OCR, atau mengambil korpus RAG **tidak boleh** dikenai *slop blocker* pada output mentahnya.
2. **Pemisahan Tanggung Jawab (*Separation of Concerns*):**
   - Keamanan & redaksi rahasia tetap di `servers/security_primitives.py`.
   - Otorisasi tetap di `servers/capability_guard.py`.
   - Deteksi *slop* hanya mengurusi kualitas semantik dan gaya bahasa pada domain penghasil dokumen/sintesis.
3. **Observabilitas:** Setiap temuan *quality gate* dicatat ke observability event/log tanpa membocorkan data sensitif.

---

## 5. Rencana Implementasi Bertahap

| Fase | Ruang Lingkup | Target Berkas (Rencana) | Kriteria Selesai |
|---|---|---|---|
| **Fase 1: Spesifikasi & Heuristik Dasar** | Definisikan daftar indikator *AI slop* berbahasa Indonesia & format kedinasan (frasa klise, klaim tanpa sitasi, kepadatan informasi) sebagai modul utilitas murni tanpa efek samping import. | Modul validator di `servers/office/tools/` + unit test | Unit test skenario positif/negatif lulus; nol *false positive* pada korpus naskah dinas baku. |
| **Fase 2: Integrasi Domain Validator** | Integrasikan pemeriksaan sebagai mode peringatan (*advisory*) pada validator naskah/draft di `mcp-office-server` (opsional per parameter atau default *non-blocking*). | `servers/office/tools/` + `servers/office/tests/` | `make gate` hijau; validator mengembalikan skor & daftar temuan yang dapat ditindaklanjuti agent. |
| **Fase 3: Orchestrator Quality Gate** | Tambahkan *hook* evaluasi kualitas pasca-eksekusi di `servers/orchestrator/executor.py` untuk tugas sintesis/multi-langkah dengan batas *retry* eksplisit. | `servers/orchestrator/executor.py` + `servers/orchestrator/tests/` | Tes integrasi orkestrator lulus; kegagalan gate tercatat eksplisit tanpa *silent fallback*. |

---

## 6. Referensi Internal

- Manifest server modular: [config/modular-servers.json](file:///home/aseps/MCP/config/modular-servers.json)
- Runner stdio & proteksi lintas-tool: [servers/stdio_runner.py](file:///home/aseps/MCP/servers/stdio_runner.py), [servers/security_primitives.py](file:///home/aseps/MCP/servers/security_primitives.py), [servers/capability_guard.py](file:///home/aseps/MCP/servers/capability_guard.py)
- Eksekutor orkestrator: [servers/orchestrator/executor.py](file:///home/aseps/MCP/servers/orchestrator/executor.py)
- Roadmap inspeksi dokumen Office: [docs/09-proposals/24-roadmap-tooling-inspeksi-dokumen-office.md](file:///home/aseps/MCP/docs/09-proposals/24-roadmap-tooling-inspeksi-dokumen-office.md)
