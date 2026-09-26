# TASK-127: Peningkatan Logika Berpikir Legal-Agent: Multi-Dimension Reasoning Graph, Doctrine & Precedent Memory

**Dibuat:** 2026-09-02  
**Status:** COMPLETED  
**Priority:** HIGH  
**Assignee:** Antigravity AI Agent  

---

## Deskripsi

Mengupgrade kapabilitas penalaran yuridis `legal-agent` dari model RAG kutipan teks linier menjadi **Multi-Dimension Reasoning Graph** yang berlandaskan pemisahan 4-lapis memori (*Corpus, Doctrine, Precedent, Working Memory*), routing eksekusi multi-pass dinamis (LangGraph), validasi *vocabulary* indikator lemah untuk eliminasi halusinasi, dan sintesis konsistensi lintas-dimensi (*Cross-Dimension Consistency*).

---

## Acceptance Criteria

- [x] (Wajib) Menjalankan `semantic_analyze_file` (Serena Tools) sebelum membaca atau memodifikasi file berukuran >100 baris.
- [x] Tersedia file konfigurasi statis `doctrine_memory.yaml` (6 Dimensi Analisis: Mochtar, Soekanto, Maria Farida/UU 12/2011, BPHN, Jimly/HUM, OECD/RIA) yang dimuat utuh (*zero-retrieval latency*) di `core/mcp-unified/agents/profiles/legal/config/`.
- [x] Tersedia file `precedent_memory.yaml` dengan skema terstruktur (`faktor_kunci`, `distinguishing_note`, `ratio_decidendi`) untuk mendukung *analogical reasoning*.
- [x] Terintegrasi modul `dimension_analysis_impl.py` dengan validasi *vocabulary* ketat untuk `indikator_lemah` dan output JSON murni.
- [x] Terintegrasi `dimension_router_node.py` (Two-Pass LangGraph Router) yang mengeksekusi dimensi primer pada Pass 1 dan memicu pengujian konstitusional/HUM pada Pass 2 jika terdeteksi isu *ultra vires*.
- [x] Terhubung dengan `AgentKnowledgeBridge` dan `VaneConnector` untuk retrieval *excerpt* regulasi terarah dan inferensi multi-provider (Groq / RunPod / Ollama).
- [x] Terdaftar tool baru di `legal_tools.py` (misal: `evaluate_regulation_doctrine`) dan terbarui SOP pada `.agents/skills/legal-6-dimensions-evaluator/SKILL.md`.

---

## Subtasks

- [x] **127-A: Knowledge & Memory Schema Setup**
  - Buat folder `core/mcp-unified/agents/profiles/legal/config/`.
  - Simpan `doctrine_memory.yaml` dan `precedent_memory.yaml`.
- [x] **127-B: Dimension Analysis Implementation & Dynamic Prompt Builder**
  - Implementasikan `dimension_analysis_impl.py` di `agents/profiles/legal/processors/`.
  - Integrasikan adapter LLM fallback (Groq / OpenAI / RunPod / Ollama).
  - Hubungkan fungsi ekstraksi teks konsiderans/pasal via `AgentKnowledgeBridge`.
- [x] **127-C: Two-Pass Reasoning Graph & Dimension Router**
  - Implementasikan `dimension_router_node.py` di `agents/profiles/legal/processors/`.
  - Buat node klasifikasi awal (`classify_regulation_node`), router `Send()` fan-out, dan `cross_dimension_consistency_node`.
- [x] **127-D: MCP Tools Integration & SOP Update**
  - Hubungkan engine baru ke `legal_tools.py` (tool `evaluate_regulation_multidimensional`).
  - Perbarui dokumentasi SOP di `.agents/skills/legal-6-dimensions-evaluator/SKILL.md`.
- [x] **127-E: Verifikasi & Uji Validasi (PP 24/2026 Test Case)**
  - Eksekusi pengujian terhadap regulasi sampel (PP No. 24 Tahun 2026).
  - Pastikan terdeteksi potensi *ultra vires* pada Dimensi Konstitusional dan ketiadaan RIA pada Dimensi Ekonomi.

---

## Dependensi

- Depends on: `TASK-120` (LangGraph IDE Integration), `TASK-126` (Cron Monitor BPK)
- Blocks: None

---

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| LLM menghasilkan output teks bebas yang merusak parsing JSON | Terapkan regex extractor fallback dan *vocabulary enforcement* pada `indikator_lemah` |
| Context window overflow pada naskah UU tebal (>100 halaman) | Gunakan *targeted excerpt extraction* (Menimbang, Mengingat, Ketentuan Umum, Pasal Inti) bukan seluruh naskah |
| Latensi ganda akibat Two-Pass Routing | Eksekusi dimensi-dimensi paralel via asynchronous fan-out (`Send` / `asyncio.gather`) |

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-09-02 | IN_PROGRESS | Antigravity AI Agent | Task dibuat dan diaktifkan berdasarkan masukan rancangan memori & reasoning graph |
| 2026-09-02 | COMPLETED | Antigravity AI Agent | Seluruh subtask 127-A s/d 127-E selesai diimplementasikan & diverifikasi sukses pada sampel PP 24/2026 |
