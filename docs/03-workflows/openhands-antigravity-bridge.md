# 🤖 Workflow: OpenHands Antigravity Bridge & Output Integration

> Panduan operasional integrasi runner coding otonom (OpenHands Docker sandbox / MAF in-process) dengan Google Antigravity Chat IDE dan Brain Artifacts.
>
> ⚠️ **Pembaruan TASK-165:** integrasi OpenHands telah di-*deprecate* (TASK-132). Jalur fallback **DILARANG** melaporkan `SUCCESS` tanpa eksekusi nyata — bila prasyarat (Docker/registry/LLM key) tidak terpenuhi dan MAF tak tersedia, status adalah `SKIPPED` (bukan sukses palsu).

---

## 📌 Ringkasan

Workflow ini memungkinkan Antigravity Agent mendelegasikan tugas pengkodean otonom (multi-file refactoring, analisis arsitektur, implementasi modul baru) ke engine runner coding (**OpenHands** Docker sandbox bila prasyarat tersedia; jika tidak, **MAF** in-process; jika keduanya tidak tersedia → status **SKIPPED** yang jujur, bukan sukses palsu), serta secara otomatis:
1. Menghasilkan artefak Markdown interaktif di direktori Antigravity Brain (`~/.gemini/antigravity-ide/brain/<conversation-id>/`).
2. Menampilkan ringkasan eksekutif, status badge, daftar file terdampak, dan tautan clickable langsung di jendela Chat IDE.
3. Menyinkronkan perubahan ke `walkthrough.md` untuk transparansi audit.

---

## 🏛️ Arsitektur Integrasi

```mermaid
sequenceDiagram
    autonumber
    actor User as Pengguna di IDE
    participant AGY as Antigravity Agent
    participant MCP as MCP Unified Server
    participant OH as Coding Engine (OpenHands/MAF)
    participant Brain as Brain Artifacts Panel

    User->>AGY: Berikan instruksi tugas coding
    AGY->>MCP: Panggil tool openhands_run_task()
    MCP->>OH: Jalankan runner (Docker → MAF → SKIPPED)
    OH->>Brain: Tulis openhands_{task_id}.md & walkthrough.md
    OH-->>MCP: Kembalikan eksekusi status & diff
    MCP-->>AGY: Kembalikan chat_summary & artifact_path
    AGY->>User: Render respon chat dengan tautan artefak
```

---

## 🛠️ Cara Penggunaan

### 1. Pemanggilan via MCP Tool di Antigravity Agent
Agent Antigravity dapat langsung memanggil tool MCP berikut:

```python
# Contoh pemanggilan tool via MCP Unified
result = await openhands_run_task(
    prompt="Refactor parser XML agar mendukung streaming chunk dan buatkan unit testnya",
    title="Refactor XML Parser",
    timeout_seconds=600,
    sync_to_walkthrough=True
)
```

### 2. Pemanggilan via CLI Launcher
Anda juga dapat memicu tugas dari terminal tanpa membuka server:

```bash
# Menjalankan tugas otonom via CLI
python scripts/run_openhands_antigravity.py \
    --prompt "Buatkan script validasi schema JSON di scripts/validate_schema.py" \
    --title "JSON Schema Validator" \
    --sync-walkthrough
```

---

## 📂 Struktur Output & Artefak

Setiap tugas yang dieksekusi akan menghasilkan file artefak di:
`~/.gemini/antigravity-ide/brain/<conversation_id>/openhands_{task_id}.md`

Dokumen ini memuat:
* **Badge Status:** `🟢 COMPLETED`, `🟡 IN PROGRESS`, `🔴 FAILED`, `🟠 TIMEOUT`, `⚪ SKIPPED` (prasyarat tak terpenuhi — bukan sukses palsu).
* **Execution Metrics:** Waktu eksekusi, durasi, total langkah.
* **File Changes:** Tabel interaktif file yang dibuat dan diubah dengan link clickable `file://`.
* **Code Diff:** Syntax highlighted diff block untuk review cepat.
* **Mermaid Workflow:** Diagram alur eksekusi tugas.
* **Collapsible Raw Logs:** Log terminal lengkap tanpa mengotori ruang chat utama.

---

## 🛡️ Guardrails & Kepatuhan Aturan Workspace

1. **User Rule #7 (Larangan Sudo):** Seluruh proses OpenHands di lingkungan lokal berjalan di bawah kepemilikan user `aseps:aseps`.
2. **Context Preservation:** Log mentah berukuran besar diisolasi di file artefak disk, menjaga token context window Antigravity Chat tetap hemat dan responsif.
3. **Multi-Registry Fallback:** Docker image OpenHands otomatis mencari endpoint yang reachable (`ghcr.io`, `registry-1.docker.io`, `docker.all-hands.dev`).

---

*Versi: 1.1 | Terakhir Diperbarui: 2026-10-12 | Dokumen Terkait: TASK-124, TASK-132 (deprecate OpenHands), TASK-165 (anti-deception)*
