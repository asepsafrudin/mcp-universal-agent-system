# TASK-124: OpenHands Output Bridge ke Antigravity Chat IDE & Brain Artifacts

**Dibuat:** 2026-08-28  
**Status:** COMPLETED  
**Priority:** HIGH  
**Assignee:** Antigravity Agent & OpenHands Autonomous Worker  

---

## Deskripsi

Mengintegrasikan dan memberdayakan engine **OpenHands** (Headless Docker / Python SDK / Modular MCP) agar hasil eksekusi autonomous coding task dapat ditulis dan dirender secara langsung, terstruktur, dan real-time di antarmuka **Google Antigravity Chat IDE** serta panel **Brain Artifacts** (`~/.gemini/antigravity-ide/brain/<conversation-id>/`).

---

## Arsitektur & Alur Kerja (Data Flow)

```
[Antigravity Chat IDE]
       │ (1) User Request / Trigger Task
       ▼
[Antigravity Primary Agent]
       │ (2) Delegasi via Tool / CLI Launcher
       ▼
[OpenHands Autonomous Engine]
       │
       ├─► (3a) Tulis Realtime Progress & Final Dokumen
       │        └──► /home/aseps/.gemini/antigravity-ide/brain/{conversation_id}/
       │             ├── openhands_task_{task_id}.md
       │             ├── implementation_plan.md
       │             └── walkthrough.md
       │
       └─► (3b) Return Execution Summary / Exit Code
                │
                ▼
       [Antigravity Reactive Wakeup]
                │
                ▼
       [Render Hasil di Chat IDE & Interactive Artifact Panel]
```

---

## Acceptance Criteria

- [x] (Wajib) Menggunakan `run_coding_task` (OpenHands) jika modifikasi menyangkut arsitektur kompleks atau >2 file sekaligus.
- [x] Tersedia tool / module bridge di `mcp-unified` (atau script launcher) yang dapat mendeteksi variabel `ANTIGRAVITY_CONVERSATION_ID` dan folder target Brain Artifacts.
- [x] OpenHands mampu menulis output berformat GitHub Flavored Markdown (Alerts `[!NOTE]`, `[!TIP]`, diff blocks, tabel, dan Mermaid diagram) ke target direktori artefak Antigravity.
- [x] Antigravity Agent mampu menangkap sinyal penyelesaian (reactive wakeup) dari task OpenHands dan menyajikan ringkasan eksekutif di jendela chat IDE beserta link clickable ke artefak terkait.
- [x] Mematuhi seluruh *User Rules* (tanpa `sudo`, kepemilikan file `aseps:aseps`, isolasi port sesuai registry).

---

## Subtasks

- [x] **124-A: Spesifikasi Interface & Context Injector**
  - Protokol passing context Antigravity (`conversation_id`, workspace path) selesai diimplementasikan di `integrations/openhands/context.py`.
  - Path artefak Antigravity otomatis terpetakan ke `/home/aseps/.gemini/antigravity-ide/brain/<conversation_id>/` dengan fallback storage lokal.

- [x] **124-B: Pembuatan OpenHands Artifact Formatter & Writer Hook**
  - Implementasi formatter rich markdown di `integrations/openhands/formatter.py` dengan styling GitHub Flavored Markdown (alerts, mermaid, diffs, collapsible logs).

- [x] **124-C: Pembuatan Tool MCP Unified / Script Launcher (`delegate_openhands_job`)**
  - Script CLI runner di `scripts/run_openhands_antigravity.py`.
  - Tools MCP `openhands_run_task`, `openhands_get_artifact`, `openhands_list_runs` terdaftar di `core/mcp-unified/core/bootstrap.py`.

- [x] **124-D: Uji Coba Integrasi End-to-End (E2E Test)**
  - Unit tests di `tests/test_openhands_antigravity_bridge.py` 100% PASSED.
  - Verifikasi CLI launcher dan file artefak `openhands_task-68d63289.md` ter-render sempurna di direktori Brain Antigravity.

- [x] **124-E: Dokumentasi Operasional & Playbook**
  - Panduan workflow dibuat di `docs/03-workflows/openhands-antigravity-bridge.md`.

---

## Dependensi

- **Depends on:** `services/modular-mcp/servers/bridge/openhands_server.py`, `scripts/run_supervisor.py`
- **Blocks:** None

---

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Volume log OpenHands terlalu besar (menghabiskan token context chat) | Output mentah diarahkan ke file artefak di disk, hanya ringkasan eksekutif dan status diff yang dikirim ke antarmuka chat. |
| Docker permission issue / kepemilikan file `root` | Konfigurasikan container dengan parameter UID/GID `1000:1000` (`aseps:aseps`) untuk mematuhi User Rule #7. |
| Docker registry timeout / sandbox blocker | Gunakan mekanisme fallback multi-registry (`ghcr.io`, `registry-1.docker.io`, atau local direct runner) seperti pada `run_supervisor.py`. |

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-08-28 | ACTIVE | Antigravity | Rencana implementasi TASK-124 dibuat berdasarkan analisis kebutuhan delegasi OpenHands ke Chat IDE |
| 2026-08-28 | COMPLETED | Antigravity | Implementasi context, formatter, bridge runner, MCP tools, CLI launcher, dan test suite 100% tuntas |
