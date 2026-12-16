# Proposal 29: Lapisan Agentic Task Manager — Dari Gagasan hingga Eksekusi Otonom Terkontrol

**Status:** IMPLEMENTASI SELESAI (Fase 1–3 Lulus Verifikasi Unit & Kontrak)  
**Tanggal:** 2026-12-16  
**Tier Dokumen:** Tier 3 / Proposal Desain (`docs/09-proposals/`)  
**Target Terkait:** `servers/orchestrator`, `servers/decision`, `servers/ula`, `servers/memory`, `servers/knowledge`, `servers/skills`, `services/ai-orchestrator`, `apps/satria-bot`, `apps/scheduler`, `services/librechat`, `config/port-registry.json`

---

## 1. Ringkasan Eksekutif & Tujuan Utama

Ekosistem MCP Unified Hub telah memiliki lapisan **Worker/Tools** (11 server modular di `servers/` serta layanan pendamping seperti `rust-crawler` dan `doctr-worker`) dan lapisan **Orchestrator** (`mcp-orchestrator-server` `:8010` + `mcp-decision-server` `:8009`, serta `services/ai-orchestrator` `:8001` berbasis Microsoft Agent Framework / MAF).

Namun, komponen manajemen pekerjaan jangka panjang masih terfragmentasi per domain (`mcp-ula-server` `:8018` untuk intake/SLA surat dan `apps/scheduler` untuk job teknis/cron). Proposal ini mengusulkan penambahan lapisan **Agentic Task Manager** di atas *Orchestrator* dengan **tiga tujuan inti**:

1. **Siklus Bisnis Sejak Gagasan (*Idea-to-Execution Pipeline*):** Menampung gagasan mentah pengguna (*Stage 0*), melakukan pengayaan konteks (*grounding*) terhadap memori, pengetahuan, skill, dan regulasi, memecahnya menjadi rencana kerja, lalu meminta persetujuan manusia (*Go/No-Go Gate*) sebelum dieksekusi.
2. ***Autonomous Controlling Process* (Pengendalian Proses Otonom):** Mengubah eksekusi dari pola *fire-and-forget* menjadi kendali *closed-loop* (`Plan → Dispatch → Monitor → Suspend/Resume → Re-triage / Escalate`) yang menjaga state lintas hari/minggu.
3. ***Multi-Tasking* Terkontrol (*Controlled Concurrency & Prioritized Backlog*):** Memungkinkan agen menangani banyak tujuan paralel dalam berbagai status (aktif, *suspended* menunggu balasan eksternal, atau *paused* menunggu konfirmasi) dengan batas konkurensi, kuota, dependensi, dan *priority preemption* yang aman.

---

## 2. Latar Belakang & Analisis Celah (*Gap Analysis*)

### 2.1 Posisi Infrastruktur Saat Ini dalam Arsitektur 3 Lapisan

| Lapisan | Peran Ideal | Kondisi di `/home/aseps/MCP` Saat Ini | Celah (*Gap*) |
| :--- | :--- | :--- | :--- |
| **Lapisan Atas: Agentic Task Manager** | Mengelola gagasan, *goal*, backlog jangka panjang, *suspended state*, triase lintas-antrean, & UI visibilitas HITL. | Tersebar di: `mcp-ula-server` (khusus surat/SLA), `apps/scheduler` (khusus cron/job teknis), & `mcp-memory-server` (LTM). | Belum ada *Unified Goal & Task Store*, dekomposer gagasan, triase dinamis antar-antrean, maupun dashboard kontrol tugas. |
| **Lapisan Tengah: Orchestrator** | Routing & koordinasi eksekusi teknis per sesi/tugas (*ephemeral*). | **Matang:** `mcp-orchestrator-server` (`:8010`) + `mcp-decision-server` (`:8009`) + `services/ai-orchestrator` (`:8001`) + `apps/satria-bot` (`:8105`). | `build_plan()` di `servers/orchestrator/executor.py` berorientasi eksekusi langsung per permintaan, belum menyimpan state tertunda lintas hari. |
| **Lapisan Bawah: Worker / Tools** | Eksekusi aksi atomik & domain spesifik. | **Matang:** 11 server MCP modular + `rust-crawler` (`:8110`) + `doctr-worker` (`:8090`) + `whatsapp-bot-ai` (`:3001`). | Sudah siap pakai; cukup dipanggil melalui kontrak MCP/HTTP yang sudah ada. |

### 2.2 Mengapa Orchestrator Saja Tidak Cukup?

1. **Memori Pengetahuan $\neq$ State Eksekusi Tertunda:** `mcp-memory-server` menyimpan fakta masa lalu, tetapi tidak menyimpan *suspended workflow state* generik (misalnya: *"tunggu balasan email/WA klien maksimal 3 hari; jika belum ada respons, bangun dan kirim pengingat"*).
2. **Triase Masih *Stateless* per Permintaan:** `mcp-decision-server` menilai `risk_level` dan `priority_band` untuk satu tugas yang sedang masuk, bukan membandingkan seluruh backlog yang mengantre untuk menjadwalkan ulang prioritas (*dynamic re-prioritization*).
3. **Visibilitas & Kontrol Manusia Masih Terfragmentasi:** Persetujuan HITL saat ini tersebar di chat linear (`apps/satria-bot` `/api/v1/sandbox/confirm`, notifikasi WA/Telegram) atau log file (`storage/reports/`), belum ada satu panel kendali yang menjawab: *"Apa yang sedang dikerjakan AI saat ini, apa yang tertunda, dan apa yang menunggu persetujuan saya?"*

---

## 3. Arsitektur Usulan

```
┌─────────────────────────────────────────────────────────────────────────┐
│  KANAL MASUKAN & KONTROL MANUSIA (LibreChat :3080 / WA / Telegram / UI) │
└───────────────────────────────┬─────────────────────────────────────────┘
                                ▼
┌─────────────────────────────────────────────────────────────────────────┐
│  LAPISAN ATAS: AGENTIC TASK MANAGER (Proposal #29)                      │
│  ┌──────────────┐  ┌───────────────────┐  ┌──────────────────────────┐  │
│  │ Idea Inbox & │→ │ Grounding & Goal  │→ │ Unified Backlog & State  │  │
│  │ HITL Gate    │  │ Decomposer        │  │ Store (PostgreSQL)       │  │
│  └──────────────┘  └───────────────────┘  └────────────┬─────────────┘  │
│  ┌─────────────────────────────────────────────────────▼─────────────┐  │
│  │ Closed-Loop Controller & Controlled Multi-Tasking Pool            │  │
│  │ (Concurrency Limit · Priority Preemption · Event Resume Trigger)  │  │
│  └──────────────────────────────┬────────────────────────────────────┘  │
└─────────────────────────────────┼───────────────────────────────────────┘
                                  ▼
┌─────────────────────────────────────────────────────────────────────────┐
│  LAPISAN TENGAH: ORCHESTRATOR (Sudah Ada)                               │
│  • mcp-decision-server (:8009) — ML routing, risk & priority triage     │
│  • mcp-orchestrator-server (:8010) — Multi-server plan, retry, fallback │
│  • services/ai-orchestrator (:8001) & apps/satria-bot (:8105) — MAF     │
│  • apps/scheduler — Redis hot queue & cron daemon                       │
└─────────────────────────────────┬───────────────────────────────────────┘
                                  ▼
┌─────────────────────────────────────────────────────────────────────────┐
│  LAPISAN BAWAH: WORKER & MCP TOOLS (Sudah Ada)                          │
│  core · memory · knowledge · skills · document · bridge · office · ula  │
│  legal · rust-crawler (:8110) · doctr-worker (:8090) · Baileys (:3001)  │
└─────────────────────────────────────────────────────────────────────────┘
```

### 3.1 Siklus Hidup Entitas: Dari Gagasan ke Eksekusi (*Stage 0 → Done*)

1. **Stage 0 — `IDEA` (Penangkapan Gagasan):**
   - Pengguna mengirim ide mentah dari kanal mana pun (WA, Telegram, LibreChat, atau IDE).
   - Disimpan sebagai *draft goal* dengan status `idea` tanpa langsung menjalankan tool berefek samping.
2. **Stage 1 — `GROUNDING` (Validasi Konteks & Kelayakan):**
   - Task Manager membaca konteks dari `mcp-knowledge-server` (RAG), `mcp-memory-server` (LTM), `mcp-skills-server` (SOP tersedia), dan `mcp-legal-server`/`mcp-ula-server` (bila menyentuh aturan/SLA kedinasan).
   - Hasilnya: ringkasan konteks, daftar prasyarat yang kurang, dan deteksi tumpang tindih dengan tugas aktif lain.
3. **Stage 2 — `PLANNED` & `AWAITING_APPROVAL` (Dekomposisi & Gerbang HITL):**
   - Gagasan dipecah menjadi pohon `Goal → Sub-tasks` dengan `depends_on` yang jelas.
   - Setiap sub-tugas dinilai oleh `mcp-decision-server` (`risk_level`, `requires_human_review`).
   - Manusia meninjau rencana lalu memilih: **Approve** (masuk antrean eksekusi), **Revise**, atau **Park** (simpan di backlog).
4. **Stage 3 — `RUNNING` / `SUSPENDED` / `WAITING_HUMAN` (*Autonomous Controlling Process*):**
   - Sub-tugas yang siap dikirim ke `mcp-orchestrator-server` atau `apps/scheduler`.
   - Jika menunggu kejadian eksternal (balasan WA/email, tenggat waktu, atau persetujuan langkah berisiko), tugas masuk ke status `suspended` dengan `resume_trigger` (event webhook atau *timer*), tanpa menahan *worker slot*.
5. **Stage 4 — `COMPLETED` / `ARCHIVED`:**
   - Hasil akhir dirangkum ke pengguna dan pembelajaran penting (bukan data mentah) dicatat ke `mcp-memory-server` sesuai aturan isolasi namespace.

### 3.2 Mekanisme *Multi-Tasking* Terkontrol

Agar beberapa *goal* dapat berjalan bersamaan secara aman:
- **Concurrency Pool per Kategori:** Memisahkan batas paralelisme untuk tugas *I/O-bound* (crawling/riset), *LLM/GPU-bound*, dan *external-channel* (WA/email agar patuh kebijakan anti-blokir).
- **Dependency Graph:** Sub-tugas `B` yang bergantung pada `A` otomatis ditahan (`blocked`) hingga `A` berstatus `done`.
- **Priority Preemption & Re-Triage:** Tugas baru berprioritas `critical` dapat menunda tugas `low` yang belum berjalan atau menjeda di titik aman (*checkpoint*).
- **Budget & Cost Guard:** Mengawasi batas pemanggilan LLM berbayar/GPU per *goal* (selaras dengan Invariant pengendalian biaya pada `.agents/AGENTS.md`).

---

## 4. Prinsip Integrasi Non-Destruktif & Keamanan

1. **Tidak Mengganti Sistem Domain yang Sudah Berjalan:**
   - `mcp-ula-server` (`:8018`) tetap menjadi *source of truth* untuk administrasi persuratan/SRIKANDI. Task Manager cukup bertindak sebagai *meta-tracker* atau adaptor bila pengguna memiliki tujuan lintas-domain.
   - `apps/scheduler` tetap menjalankan cron dan job pemeliharaan sistem terjadwal.
2. **Batas Scope dengan Agentic IDE & `tasks/` *(Disetujui 2026-12-16)*:**
   - **`apps/task_manager` melayani Agentic IDE sebagai konsumen MCP** untuk kontinuitas lintas-kanal (gagasan dari WA/LibreChat diambil di IDE via `task_list`) dan pekerjaan teknis lintas-hari (`suspended`/`waiting_human`).
   - **Tugas mikro 1 sesi coding** tetap ditangani oleh *session harness* bawaan IDE (`update_steps`, subagent, `/swarm`), tidak dicatat ke `tm_goals`.
   - **`tasks/` (`TASK-NNN` + `tasks_manifest.json`)** tetap menjadi *source of truth* dokumentasi & histori proyek di Git (`make tasks-check`), bukan digantikan oleh database runtime `tm_*`.
3. **Kepatuhan Invariant `.agents/AGENTS.md`:**
   - **RBAC & Identitas:** Setiap *goal* dan *task* membawa `owner_id` dan `namespace` (dilarang memakai namespace `default`). Persetujuan aksi berisiko tinggi wajib diverifikasi terhadap identitas superadmin/pemilik.
   - **Prompt Injection Defense:** Data eksternal dari web/email/dokumen yang memicu *resume* tugas diperlakukan murni sebagai **data pasif**, tidak pernah boleh mengubah definisi *goal* atau mengeksekusi perintah secara langsung.
   - **Port & Registry:** Bila layanan/UI baru membutuhkan port, wajib didaftarkan terlebih dahulu di `config/port-registry.json`.

---

## 5. Rencana Implementasi Bertahap

### Fase 1 — Fondasi Data & *Idea-to-Plan* Minimal *(Selesai 2026-12-16)*
- [x] Desain skema PostgreSQL terisolasi untuk `tm_goals`, `tm_tasks`, `tm_task_dependencies`, `tm_task_events`, dan `tm_approval_requests` (`apps/task_manager/schema.sql`, `store.py` dengan dukungan SQLite & PostgreSQL).
- [x] Bangun modul *Idea Capture & Grounding* (`apps/task_manager/grounding.py`, `service.py`) yang menghubungkan input teks ke `mcp-knowledge-server`, `mcp-memory-server`, `mcp-skills-server`, dan `mcp-decision-server`.
- [x] Sediakan kontrak tool MCP dasar (`goal_capture`, `goal_plan`, `task_list`, `task_approve`) di `servers/orchestrator/tools/task_manager_tools.py`.
- **Gate Fase 1:** Gagasan dapat ditangkap, diperkaya konteksnya, dipecah menjadi sub-tugas terstruktur, dan menunggu persetujuan tanpa memicu eksekusi liar. *(Lulus: unit test Fase 1 + orchestrator + manifest & contract check hijau)*

### Fase 2 — *Autonomous Controlling Process* & *Controlled Multi-Tasking* *(Selesai 2026-12-16)*
- [x] Implementasi *Closed-Loop Controller* dengan *concurrency pool* (`ConcurrencyLimits` total & per kategori), *dependency resolver*, *priority preemption*, dan *crash recovery* (`apps/task_manager/controller.py`).
- [x] Hubungkan *dispatcher* (`OrchestratorHTTPDispatcher`) ke `mcp-orchestrator-server` (`:8010`) serta kontrak tool MCP (`goal_dispatch`, `task_resume`) di `servers/orchestrator/tools/task_manager_tools.py`.
- [x] Implementasi `suspended` state & *event-driven resume* (timer tenggat waktu `resume_at` + event webhook `whatsapp_reply`/`human_approval`).
- **Gate Fase 2:** Minimal 2 *goal* paralel berjalan bersamaan dengan batas konkurensi terjaga, 1 tugas dapat *suspend* dan otomatis *resume* saat pemicu datang, serta lolos uji *crash recovery*. *(Lulus: 9 unit test `apps/task_manager` + `make lint` + `make contract-check` 24 passed)*

### Fase 3 — Dashboard Visibilitas & HITL Control Plane *(Selesai 2026-12-16)*
- [x] Bangun panel UI ringan (`apps/task_manager/board.html`) dan API FastAPI (`apps/task_manager/api.py`, terdaftar di `config/port-registry.json` port `8112`) yang menampilkan:
  - *Idea Inbox* & rencana yang menunggu persetujuan (*Go/No-Go*),
  - *Active & Suspended Tasks* secara *real-time*,
  - *HITL Approval Queue* untuk aksi berisiko tinggi,
  - Kontrol ubah prioritas / *pause* / *cancel* / *dispatch*.
- [x] Sinkronisasi notifikasi ringkas ke WhatsApp (`apps/task_manager/notifier.py` — `AntiBloatNotifier` dengan filter event kritis + deduplikasi per `(goal_id, event_kind)`).
- **Gate Fase 3:** Pengguna dapat memantau, menyetujui, menunda, dan mengubah prioritas tugas dari satu antarmuka terpadu; seluruh gate proyek (`make lint`, `pytest`, `make contract-check`) hijau. *(Lulus: 12 unit test `apps/task_manager` + `make lint`)*

---

## 6. Keputusan Desain yang Disetujui *(2026-12-16)*

1. **Penempatan Layanan — Dipisah sebagai `apps/task-manager/` + Tool MCP Tipis:**
   - Dijalankan sebagai *app* mandiri (`apps/task_manager/`, mengikuti pola `apps/scheduler` & `apps/satria-bot`) dengan kontrak tool MCP tipis di `servers/orchestrator` untuk konsumen IDE/LibreChat.
   - Menjaga isolasi *fault*, mencegah `ai-orchestrator` (`:8001`) atau `mcp-orchestrator-server` (`:8010`) membengkak menjadi monolit, dan dapat berbagi PostgreSQL/Redis dengan `apps/scheduler`.

2. **Prioritas Antarmuka Awal — Kanal Aktif Lebih Dulu, Lalu Web Task Board:**
   - Tahap awal memanfaatkan kanal harian yang sudah aktif: persetujuan/notifikasi ringkas via WhatsApp `satria-bot` dan ringkasan status di LibreChat (`:3080`).
   - Panel Web Task Board ringan dibangun di Fase 3 setelah skema state (`idea → planned → suspended → done`) teruji di produksi.

3. **Kasus Uji Pertama (*Pilot Workflow*) — Riset Regulasi & Draf Naskah Dinas Multi-Tahap:**
   - Dimulai dari gagasan topik → *grounding* via `mcp-legal-server` / `mcp-knowledge-server` / `rust-crawler` → dekomposisi → *HITL Approval* → penyusunan dokumen via `mcp-office-server`.
   - Menguji seluruh siklus inti Task Manager (*grounding*, *autonomous closed-loop*, *suspended/resume*, dan *multi-tasking* riset paralel) di atas server MCP yang sudah matang.
