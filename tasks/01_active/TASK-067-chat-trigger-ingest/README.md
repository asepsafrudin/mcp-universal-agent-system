# TASK-067: Chat-Triggered Ingestion Pipeline (Superadmin Only)

**Dibuat:** 2026-07-09
**Status:** 🟢 COMPLETED
**Priority:** MEDIUM (Opsi 3 dari TASK-064 follow-up)
**Assignee:** 🤖 Cline Agent (Cline IDE)

---

## 🎯 Tujuan

Superadmin bisa men-trigger ingest dokumen ke `knowledge_documents` via chat (WhatsApp/Telegram), tanpa SSH/CLI.

## 🔧 Solusi

### Tool baru di `mcp_tools.py`

1. **`ingest_knowledge(...)`** — UPSERT 1 dokumen + embedding nomic-embed-text 768-dim
   - Args: content (wajib), namespace, doc_id, title, pasal, regulation_type, year, source_file
   - Namespace whitelist: legal_regulations, arsip_knowledge, docs_rag, archive_2025, mcp-format-standard, surat_masuk, default
   - Auto-generate doc_id dari hash jika kosong
   - Validasi dimensi embedding = 768

2. **`list_knowledge_namespaces()`** — daftar namespace + count dokumen

### Wiring di `graph.py`
- Kedua tool ditambahkan ke superadmin-only tools list di `complex_task_node`

## ✅ Verifikasi E2E

```
list_knowledge_namespaces → 9 namespace, 4160 dokumen
ingest_knowledge(pasal=999, test content) → ✅ embedding_dims=768, UPSERT OK
search_mcp_knowledge("UU 23 Pasal 999") → Dokumen 1 Pasal 999 (boost bekerja)
cleanup test doc → deleted
```

## 📂 File

| File | Status |
|------|--------|
| `services/ai-orchestrator/mcp_tools.py` | MODIFIED (+ingest_knowledge, +list_knowledge_namespaces) |
| `services/ai-orchestrator/graph.py` | MODIFIED (import + superadmin tools) |

## ⚠️ Limitasi

- Single-document ingest (bukan batch file/folder)
- Tidak ada OCR — content harus plain text dari chat
- Superadmin only (RBAC segment check di graph.py)

---

*Status: 🟢 COMPLETED*
