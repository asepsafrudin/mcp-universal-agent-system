# 03-tool-priority-guide — Panduan Prioritas Tool

> Referensi cepat penggunaan suite tools MCP Unified berdasarkan taksonomi dan domain tugas.  
> Mendukung ±145 tools aktif dalam 16 domain kapabilitas di `/home/aseps/MCP`.

---

## 🛠️ Layanan Prioritas (Priority Services)

### 1. Code Intelligence & Symbol Navigation (Native MCP Unified — Pengganti Serena)
Gunakan sebelum memodifikasi berkas sumber atau navigasi simbol kode untuk pemahaman AST yang presisi dan hemat token konteks:
- **Navigasi Simbol**: `symbol_search(query)` — Mencari definisi fungsi, kelas, atau variabel dalam repositori.
- **Definisi & Konteks**: `symbol_get_definition(symbol_name, filepath)` & `get_symbol_info(symbol_name)`.
- **Indeks Pustaka**: `symbol_index_library(path)` — Mengindeks dependensi atau pustaka internal.
- **Audit & Self-Review**: `analyze_code(path)`, `self_review(path)`, `self_review_batch(paths)`.

### 2. Agentic Long Term Memory (MemForge Native Suite — TASK-116)
Penyimpanan dan temu-balik memori jangka panjang dengan kuantisasi semantik JSON padat dan embedding hybrid (PostgreSQL pgvector / SQLite-vec):
- **Simpan Observasi**: `agent_remember(observation, namespace, importance=0.85, agent_id)` — Menyimpan ringkasan berbobot (teks disanitasi maks 2.000 karakter).
- **Temu-Balik Hybrid**: `agent_recall(query, namespace, token_budget=2000)` — Cosine similarity + heuristic importance + fallback kata kunci.
- **Pembersihan Memori**: `agent_forget(memory_id, namespace)` — Menghapus memori spesifik.
- **Statistik Memori**: `agent_memory_stats(namespace)` — Monitoring agregasi dan distribusi memori per domain.
- **Zero-Leakage Policy**: **WAJIB** menggunakan namespace resmi `puu:{domain}:{agent}` (`puu:regulasi:pencari`, `puu:legal:analyst`, `puu:naskah:penyusun`, `puu:korespondensi:koordinator`) atau `shared_legal`. **DILARANG** menggunakan `default` atau `legal_research_deep`.

### 3. AI Web & Legal Research (Vane Answering Engine — TASK-155)
Mesin riset live-web terpadu (upstream Vane API + SearxNG port 8091 + 3-tier synthesis Groq/RunPod/Ollama):
- **Pencarian Cepat**: `vane_search(query, mode="speed"|"balanced"|"quality")`.
- **Riset Hukum Mendalam**: `vane_deep_research(main_query, sub_queries, namespace, save_to_kb=True)`.
- **Konteks Regulasi Spesifik**: `vane_legal_search(query, regulation="UU 23/2014")`.
- **Pengisian Gap Urusan**: `vane_gap_fill(sub_urusan, bidang)` — Khusus pemetaan lampiran kewenangan UU 23/2014.
- **Analisis 7 Pilar DIM v2.0**: `vane_7pillars_analyze(title, draft_content, context, save_to_kb)` — Evaluasi legislasi Track A Ditjen PP & Ditjen Bangda dengan output Matriks Disposisi DIM (`APPROVED`, `PARKING_LOT`, dll).

### 4. Yuridis & Legal Governance Suite (16 Tools — BPHN & DIM)
Evaluasi produk hukum, uji keselarasan, dan audit naskah regulasi:
- **Analisis 6 Dimensi BPHN**: `legal_evaluate_doctrine`, `legal_comprehensive_audit`, `legal_ingest_document`, `legal_visualize_radar`.
- **Uji Statuta & Hierarki**: `legal_verify_statutory`, `legal_verify_hierarchy`, `legal_verify_jurisdiction`, `legal_mandate_check`.
- **Matriks Disposisi DIM & AST**: `legal_disposition_matrix`, `legal_ast_parse`, `legal_patch_clause`, `legal_transform_clause`.
- **SPM & Verifikasi Deontik**: `legal_verify_spm`, `legal_deontic_verify`, `legal_anatomy_validate`.
- **Naskah Akademik & Kontrak**: `legal_naskah_akademik_generate`, `legal_contract_vetting`, `legal_opinion_irac`.

### 5. Office Suite & Document Generation (42 Tools DOCX/XLSX/PDF/PPTX)
Manipulasi dokumen perkantoran tanpa instalasi Microsoft Office:
- **Pengolahan DOCX**: `read_docx`, `write_docx`, `edit_docx`, `search_replace_docx`, `render_docx_template`, `merge_table_cells_docx`, `modify_table_structure_docx`.
- **Pengolahan XLSX**: `read_xlsx`, `write_xlsx`, `edit_xlsx`, `format_xlsx`, `create_pivot_xlsx`, `add_chart_xlsx`, `calculate_formulas_xlsx`.
- **Pengolahan PDF**: `convert_to_pdf`, `extract_text_pdf`, `get_pdf_info`.
- **Presentasi PPTX**: `read_pptx`, `write_pptx`, `extract_text_pptx`, `add_slide_pptx`.

### 6. Tata Persuratan & Srikandi Bridge
Integrasi sistem korespondensi resmi pemerintah:
- **Status & Profil**: `srikandi_list_profiles()`, `srikandi_check_session()`.
- **Akuisisi Surat**: `srikandi_fetch_surat()`, `srikandi_download_surat()`.
- **Sinkronisasi DB**: `srikandi_sync_database()`.

### 7. Operasi Scheduler & Monitoring Sistem (21 Templates)
Manajemen cron job terpusat dan monitoring kesehatan:
- **Monitoring**: `scheduler_get_status()` → `scheduler_list_jobs()`.
- **Eksekusi & Template**: `scheduler_run_job_now(job_id)`, `scheduler_list_templates()`.
- **Riwayat & Audit**: `scheduler_get_execution_history()`.

### 8. Vision, OCR & Media Processing
Ekstraksi dokumen pindaian dan aset visual:
- **OCR Dokumen**: `ocr_extract_text`, `ocr_parse_document`, `docai_extract_tables`.
- **Analisis Citra**: `analyze_image`, `analyze_pdf_pages`, `query_vision_recent`.
- **Aset Grafis**: `search_unsplash_image`, `download_unsplash_image`, `search_pexels_image`, `upload_canva_asset`.

### 9. Microsoft Agent Framework (MAF Core Engine)
Orkestrasi multi-agen dan eksekusi tugas otonom:
- **Eksekutor Tugas**: `MAFCodeAgent(workspace).execute_task(prompt)`.
- **Bidirectional Hub**: `agent.as_mcp_server()`.
- **Multi-Channel Dispatcher**: `MultiChannelRouter.dispatch(message)` (Telegram, WhatsApp, Web).

---

## 🧠 Pola Rantai Tool (Tool Chaining Patterns)

### Pola 1: Riset Hukum & Harmonisasi Naskah Legislatif
```
[vane_legal_search / vane_7pillars_analyze] 
   ➔ legal_verify_hierarchy 
   ➔ legal_disposition_matrix 
   ➔ render_docx_template 
   ➔ agent_remember(namespace="puu:regulasi:pencari")
```

### Pola 2: Investigasi & Modifikasi Kode Aman
```
symbol_search(target) 
   ➔ symbol_get_definition(filepath) 
   ➔ replace_file_content(target_file) 
   ➔ self_review(filepath)
```

### Pola 3: Persuratan & Komunikasi Lintas Kanal
```
srikandi_fetch_surat() 
   ➔ ocr_parse_document() 
   ➔ agent_remember(namespace="puu:korespondensi:koordinator") 
   ➔ whatsapp_send_message() / gmail_send_message()
```

### Pola 4: Continuous Knowledge & Experience Retention
```
agent_recall(query, namespace) 
   ➔ execute_task() 
   ➔ agent_remember(observation, namespace, importance=0.85)
```

---

## ⚠️ Aturan Parameter & Guardrails Wajib

1. **Namespace MemForge & Zero-Leakage**: Selalu sertakan namespace resmi (`puu:{domain}:{agent}` atau `shared_legal`) pada semua pemanggilan `agent_remember` dan `agent_recall`.
2. **Storage Isolation**: Semua dokumen output, laporan, dan hasil ekspor wajib diarahkan ke `storage/` (misal: `storage/reports/`, `storage/admin_data/`). DILARANG menulis artefak ke akar proyek atau direktori source code.
3. **Non-Blocking I/O**: Semua integrasi eksternal (Vane, Srikandi, AI APIs) wajib dijalankan via `httpx.AsyncClient` tanpa memblokir event-loop.
4. **Zero-Sudo Policy**: Semua operasi dieksekusi sebagai user `aseps:aseps` tanpa memanggil perintah `sudo`.

---

## 🔗 Dokumen Terkait

- [Agent Operational Rules (WAJIB patuhi)](./02-agent-operational-rules.md) — Aturan perilaku agent dan protokol Blackbox
- [Documentation Standards](./01-documentation-standards.md) — Standar dokumentasi markdown & kebab-case
- [Project Conventions](./04-project-conventions.md) — Storage isolation & environment variables
- [Port Registry Guide](../04-operations/08-port-registry.md) — Peta port jaringan lokal
- [Cron Registry Guide](../04-operations/09-cron-registry.md) — Jadwal tugas berkala

---

*Versi: 2.5 | Terakhir Diperbarui: 2026-10-01 (TASK-155: Sinkronisasi Penuh Stack MCP Unified, Symbol Indexer, MemForge Native, Office 42 Tools, Legal 16 Tools, dan Vane 7 Pilar DIM v2.0)*
