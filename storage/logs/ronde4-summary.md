# Ronde-4 Hotfix Summary

Tanggal: 2026-07-07  
Commit: 0016bdf3  
Status: VERIFIED + REMEDIATED

## Perubahan yang Diterapkan

### 1. README Orchestrator
- Model: `llama-3.1-8b-instant` → `openai/gpt-oss-20b` (router) + `openai/gpt-oss-120b` (complex) + `llama-3.3-70b-versatile` (chat)
- Tools: hapus 4 tools yang sudah dihapus (`set_reminder`, `sync_google_contacts`, `sync_whatsapp_contacts`, `sync_all_contacts`)
- Arsitektur: hapus referensi `SqliteSaver`, ganti dengan `Durable Memory`

### 2. Docstring Cleanup
- `search_ghs_rules`: ~500 → ~300 karakter
- `save_ltm_memory`, `sync_contacts`, `get_backend_status`, `extract_durable_memory`: dipangkas ke 1-2 kalimat
- Separator ganda di `mcp_tools.py` diperbaiki

### 3. Token Observability
- `graph.py`: tambah parameter `conversation_id`
- `main.py`: teruskan `req.request_id` sebagai `conversation_id`
- `token_usage` tabel kini mencatat `task_id` dari `request_id` (bukan sempre "unknown")

### 4. Re-embed NULL Embeddings
- `core/mcp-unified/memory/longterm.py`: fungsi `re_embed_null_entries()` sudah ada
- `services/ai-orchestrator/mcp_tools.py`: tool baru `re_embed_null_memories` (superadmin only)
- `services/ai-orchestrator/graph.py`: tool didaftarkan untuk superadmin
- `infrastructure/systemd/mcp-reembed.service`: oneshot job
- `infrastructure/systemd/mcp-reembed.timer`: daily 04:00 WIB

### 5. Docstring [REVIEWER] Leak Fix
- `core/mcp-unified/memory/longterm.py`: komentar `[REVIEWER]` dipindah ke code comment (bukan docstring)
- Mencegah bocornya teks internal ke client MCP via tool schema

### 6. Smoke Test Documentation
- `docs/verifikasi-hotfix-ronde-4.md`: bukti runtime lengkap
  - Import graph di venv bersih ✓
  - 1 pesan kompleks (extract_durable_memory) ✓
  - `token_usage` terisi ✓

## Sisa Item

- Systemd timer perlu di-activate manual:
  ```bash
  sudo cp infrastructure/systemd/mcp-reembed.service infrastructure/systemd/mcp-reembed.timer /etc/systemd/system/
  sudo systemctl daemon-reload
  sudo systemctl enable --now /etc/systemd/system/mcp-reembed.timer
  ```

## File Berubah

- services/ai-orchestrator/README.md
- services/ai-orchestrator/mcp_tools.py
- services/ai-orchestrator/graph.py
- services/ai-orchestrator/main.py
- core/mcp-unified/memory/longterm.py
- docs/verifikasi-hotfix-ronde-4.md
- infrastructure/systemd/mcp-reembed.service (new)
- infrastructure/systemd/mcp-reembed.timer (new)