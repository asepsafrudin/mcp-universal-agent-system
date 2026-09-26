# 03-tool-priority-guide — Panduan Prioritas Tool

> Referensi cepat penggunaan tool MCP Unified berdasarkan kebutuhan tugas.

---

## 🛠️ Layanan Prioritas (Priority Services)

### 1. Semantic Code Analysis (Serena Tools) — WAJIB
Gunakan *secara wajib* sebelum melakukan modifikasi pada *codebase* atau *file* sumber (>100 baris) agar agen mendapatkan gambaran struktural yang akurat dan menghemat token konteks.
- **Analisis Struktural**: `semantic_analyze_file(filepath)`
- **Konteks Spesifik**: `get_code_context(filepath, line_number)`
- **Referensi Dependensi**: `find_references(filepath, symbol_name)`
- **Analisis Berbasis AI**: `ai_semantic_analyze(filepath)`

### 2. Operasi Scheduler (21 Templates)
Gunakan untuk monitoring kesehatan sistem dan tugas otomatis.
- **Monitoring**: `scheduler_get_status()` → `scheduler_list_jobs()`
- **Backup**: `scheduler_create_job(template='backup_full')`
- **Alerts**: `scheduler_run_job_now('telegram_watcher')`

### 3. Knowledge RAG (15 Namespaces)
Gunakan untuk mencari referensi dokumen dan data historis.
- **Korespondensi**: `knowledge_search(query, namespace='korespondensi_internal_puu')`
- **Legal Docs**: `knowledge_search(query, namespace='legal_regulations')`

### 4. Komunikasi & Workflow
- **Sync**: `tool_sync_communications(ctx='all')`
- **WhatsApp/Gmail**: `whatsapp_get_messages(chat_id)` atau `gmail_list_messages()`
- **Action**: `whatsapp_send_message()` atau `gmail_send_message()`

### 5. Processing Dokumen (OCR)
- **Ekstraksi**: `ocr/extract_text(image_path, mode='structured')`
- **Parsing**: `ocr/parse_document(file_path)`
- **Ingest**: `knowledge_ingest_text(content, doc_id='surat_xxx')`

### 6. Microsoft Agent Framework (MAF Core Engine)
- **Orkestrasi Task**: `MAFCodeAgent(workspace).execute_task(prompt)`
- **Bidirectional Server**: `agent.as_mcp_server()` untuk expose sub-agen ke IDE/klien eksternal
- **Multi-Channel**: `MultiChannelRouter.dispatch(message)` untuk perutean lintas Telegram, WhatsApp, Web

---

## 🧠 Pola Rantai Tool (Tool Chaining)

Sistem didesain untuk eksekusi paralel dan berurutan secara efisien.

### Pola 1: Perencanaan & Eksekusi
```python
create_plan(request) ➔ [memory_search, knowledge_search] ➔ memory_save(key='result')
```

### Pola 2: Riset & Sintesis (Vane AI)
```python
vane_search(query) ➔ analyze_code_structure() ➔ save_plan_experience()
```

### Pola 3: Automasi Admin (Gemini Enhanced)
```python
sync_semua_surat() ➔ gemini-pro "summarize" ➔ auto-notify ➔ scheduler_create_job()
```

### Pola 4: Analisis Kode Sebelum Edit (Serena)
```python
semantic_analyze_file(filepath) ➔ get_code_context(filepath, line) ➔ replace_file_content()
```

---

## ⚠️ Aturan Parameter Wajib

1.  **Namespace**: WAJIB digunakan pada `memory_*`, `knowledge_*`, dan `scheduler_*`. Gunakan nama folder proyek sebagai namespace.
2.  **Parallel Execution**: Selalu pertimbangkan pemanggilan tool secara paralel (jika tidak ada dependensi data) untuk efisiensi maksimum.
3.  **LTM Integration**: Simpan hasil penting ke `memory_save` agar agent di masa depan memiliki konteks.

---

## 🔗 Dokumen Terkait

- [Agent Operational Rules (WAJIB patuhi)](./02-agent-operational-rules.md) — terutama § Definisi Agent Persona + Tiered Source of Truth
- [Documentation Standards](./01-documentation-standards.md) — format markdown & kebab-case
- [Project Conventions](./04-project-conventions.md) — storage isolation + env variables
- [TASK-132: MAF Migration Plan](../../tasks/01_active/TASK-132-maf-migration-openhands-replacement.md) — arsitektur MAF

---

*Versi: 2.0 | Terakhir Diperbarui: 2026-09-24 (Integrasi Microsoft Agent Framework / MAF Core)*

