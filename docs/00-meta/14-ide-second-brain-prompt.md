# 🤖 IDE Second-Brain Prompt Template

**Versi:** 1.0  
**Tanggal:** 2026-08-21  
**Scope:** Cline/Kimi IDE Agent & Cursor IDE  
**Tujuan:** Memandu Agentic IDE untuk memanggil `run_ide_agent` (LangGraph Hybrid Router) sebagai "otak kedua" untuk task multi-step.

---

## Kapan Harus Memanggil `run_ide_agent`

Panggil tool `run_ide_agent` **sebagai langkah pertama** jika task user memenuhi **salah satu** kriteria berikut:

1. **Multi-step reasoning**: Butuh lebih dari 3 langkah berurutan (mis.: research → analisis → generate code → test → fix).
2. **Butuh RAG / Knowledge Base**: Task menyebut regulasi, dokumen, surat, arsip, atau membutuhkan pencarian informasi tersimpan.
3. **Butuh Memory (LTM/STM)**: Task menyebut "ingatkan", "simpan pengalaman", "resume task", atau memerlukan konteks historis.
4. **Butuh Web / External data**: Task meminta mencari informasi eksternal, cuaca, jam, tanggal, kontak, atau integrasi WhatsApp/Gmail/GDrive.
5. **Coding kompleks**: Refactor besar, scaffolding, atau perubahan lintas banyak file.
6. **Ambiguitas tinggi**: Task user tidak jelas dan butuh klasifikasi sebelum eksekusi.

Jika task sederhana (satu file, satu edit kecil, satu perintah shell), lanjutkan eksekusi langsung tanpa memanggil router.

---

## Format Panggilan Tool

```python
run_ide_agent(
    task="<deskripsi task user dalam bahasa yang jelas dan lengkap>",
    context="<konteks tambahan: file aktif, error log, snippet kode, riwayat singkat>",
    user_id="<identifier user/session>",
    conversation_id="<uuid atau id percakapan>"
)
```

**Parameter:**

| Parameter | Wajib | Keterangan |
|-----------|-------|------------|
| `task` | Ya | Inti permintaan user. Jangan dipendekkan; sertakan semua detail penting. |
| `context` | Tidak | Informasi tambahan yang membantu router memahami konteks. Default `""`. |
| `user_id` | Tidak | Identifier user atau session. Default `"ide-agent"`. |
| `conversation_id` | Tidak | UUID untuk tracing. Default di-generate otomatis. |

---

## Cara Mem-parse Respons

Respons dari `run_ide_agent` mengikuti schema `IDEResponse`:

```json
{
  "status": "ok",
  "mode": "local_tools | orchestrator | general_chat | error",
  "answer": "<jawaban akhir untuk user>",
  "tool_calls": [
    {"tool": "<nama tool>", "arguments": {}, "result": "<ringkasan>", "success": true}
  ],
  "token_usage": {},
  "request_id": "<uuid>",
  "error": ""
}
```

**Cara menggunakan:**

1. Jika `status == "ok"` dan `answer` tidak kosong → sampaikan `answer` ke user sebagai jawaban utama.
2. Jika `mode == "local_tools"` → router sudah menjalankan tools lokal; Anda tinggal menyampaikan hasil.
3. Jika `mode == "orchestrator"` → router mendelegasikan ke `services/ai-orchestrator`; jawaban sudah final.
4. Jika `status == "error"` → laporkan error ke user dan tanyakan apakah ingin retry atau jalankan manual.
5. Jangan memanggil tool tambahan secara berlebihan setelah respons OK; hindari double delegation.

---

## Contoh Prompt per Mode

### Mode `local_tools` — File / Kode / Shell

**User:** "refactor file `core/mcp-unified/intelligence/ide_router.py` supaya klasifikasi pakai LLM, bukan keyword heuristic"

**Panggilan:**

```python
run_ide_agent(
    task="Refactor core/mcp-unified/intelligence/ide_router.py: ganti klasifikasi task dari keyword heuristic menjadi LLM-based classifier. Pertahankan struktur LangGraph dan response schema IDEResponse.",
    context="File sedang dibuka di editor. Task berasal dari permintaan user untuk meningkatkan akurasi router.",
    user_id="ide-agent",
    conversation_id="<session-uuid>"
)
```

### Mode `orchestrator` — RAG / Memory / Web / Integrasi

**User:** "cari peraturan terbaru tentang desa dan ringkas"

**Panggilan:**

```python
run_ide_agent(
    task="Cari peraturan terbaru tentang desa di knowledge base dan buatkan ringkasan dalam Bahasa Indonesia.",
    context="User sedang mengerjakan tugas legal/administrasi. Tidak ada file aktif yang relevan.",
    user_id="ide-agent",
    conversation_id="<session-uuid>"
)
```

### Mode `general_chat` — Penjelasan / Sapaan

**User:** "jelaskan apa itu LangGraph dan kapan dipakai"

**Panggilan:**

```python
run_ide_agent(
    task="Jelaskan apa itu LangGraph dan kapan sebaiknya digunakan dalam arsitektur AI agent.",
    context="User bertanya konsep umum, tidak ada file aktif.",
    user_id="ide-agent",
    conversation_id="<session-uuid>"
)
```

---

## Prompt Sistem untuk IDE (Copy-Paste)

Berikut adalah prompt sistem yang bisa disematkan ke `.clinerules` atau `.cursorrules`:

```markdown
## 🧠 Second-Brain / IDE Hybrid Router

Untuk task yang memenuhi salah satu kriteria di bawah, **panggil `run_ide_agent` sebagai langkah pertama**:
- Task multi-step (>3 langkah berurutan).
- Butuh RAG/knowledge base, memory/LTM, web, kontak, atau integrasi WhatsApp/Gmail/GDrive.
- Coding kompleks (refactor/scaffolding lintas file).
- Task ambigu dan perlu klasifikasi.

**Panggilan:**
```python
run_ide_agent(
    task="<deskripsi lengkap task user>",
    context="<konteks file/error/riwayat>",
    user_id="ide-agent",
    conversation_id="<session-uuid>"
)
```

**Setelah respons:**
- Jika `status == "ok"`, sampaikan `answer` ke user.
- Jika `status == "error"`, laporkan error dan tanyakan retry/manual.
- Hindari double delegation setelah respons OK.

Lihat panduan lengkap di `docs/00-meta/14-ide-second-brain-prompt.md`.
```

---

## Referensi

- Arsitektur router: [`docs/02-architecture/05-ide-langgraph-agent.md`](../02-architecture/05-ide-langgraph-agent.md)
- Implementasi: `core/mcp-unified/intelligence/ide_router.py`
- State/response schema: `core/mcp-unified/intelligence/ide_agent_state.py`
- Endpoint HTTP: `POST /api/v1/agent` di `core/mcp-unified/mcp_server_sse.py`
- Registrasi MCP tool: `core/mcp-unified/core/bootstrap.py`
