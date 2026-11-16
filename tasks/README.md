# Task Management System — Gerbang Pengetahuan & Siklus Rekayasa

**Versi:** 2.0 (Tri-Tier Aligned)  
**Terakhir Diperbarui:** 2026-11-16  
**Otoritas:** Tier 1 Manifest (`tasks/tasks_manifest.json`) & Tier 3 Knowledge Gateway

---

## 🎯 Tujuan & Peran bagi AI Agent

Folder `tasks/` bukan sekadar daftar antrean (*to-do list*), melainkan **jembatan memori episodik dan rekaman keputusan arsitektur (*Architecture Decision Records - ADR*)** yang menghubungkan intent pengguna dengan realitas basis kode.

Bagi AI Agent (Antigravity, Cline, Cursor, dsb.), direktori ini adalah **Gerbang Pengetahuan Utama (*Knowledge Gateway*)**:
1. **Mencegah Amnesia Sesi**: Saat sesi obrolan di-reset atau berganti agent, membaca folder ini memberikan konteks instan mengenai apa yang sedang aktif dan apa yang sudah selesai.
2. **Prior Art Discovery**: Mengetahui bagaimana suatu modul atau tantangan diselesaikan di masa lalu melalui task di `02_completed/`.
3. **Anti-Pattern Prevention**: Memahami pendekatan mana yang telah ditinggalkan melalui task di `03_archive/`.

---

## 🗺️ Peta Klaster Domain Task

Untuk mempermudah navigasi tanpa perlu membaca seluruh berkas, seluruh task dikelompokkan ke dalam 5 klaster subsistem:

```
┌────────────────────────────────────────────────────────────────────────┐
│                      PETA KLASTER SUBSISTEM TASK                       │
├────────────────────────────────────────────────────────────────────────┤
│ 1. 🏛️ Core & Arsitektur Modular MCP                                    │
│    • TASK-115 : Fondasi modular 8 server awal (COMPLETED)              │
│    • TASK-309 : Shared primitives & refaktorisasi base (COMPLETED)    │
│    • TASK-310 : Penyatuan dualitas arsitektur Modular v4.4 (COMPLETED) │
│    • TASK-311 : Restrukturisasi & tata kelola scripts (COMPLETED)      │
│    • TASK-312 : Konsolidasi docs & hierarki Tri-Tier (COMPLETED)       │
├────────────────────────────────────────────────────────────────────────┤
│ 2. 📜 Ekstraksi & Evaluasi UU 23/2014                                  │
│    • TASK-237 s.d. TASK-244 : Matriks 5/6 Kolom K1–K4 & Rekonsiliasi   │
│    • TASK-256 s.d. TASK-263 : Pembersihan Bagian I & Relokasi Saran    │
│    • TASK-283, 285, 294    : PageModel v2 & Spatial Layout Engine     │
│    • TASK-290 s.d. TASK-295 : Guardrail L3, Callout Merah, Selective   │
│                               OCR Tiers, dan Viewer Tab Teks Gambar    │
├────────────────────────────────────────────────────────────────────────┤
│ 3. 🧠 Memory, Knowledge Base & pgvector                                │
│    • TASK-090 s.d. TASK-103 : RAG hardening, namespace isolation      │
│                               zero-leakage, kuantisasi JSON, dan       │
│                               routing pasal deterministik              │
├────────────────────────────────────────────────────────────────────────┤
│ 4. 🤖 SATRIA Gateway & Komunikasi WhatsApp                             │
│    • TASK-108 : Migrasi rutin WAHA → Baileys Gateway (COMPLETED)      │
│    • TASK-156 s.d. TASK-163 : Session persistence, RBAC, dan kepatuhan │
│                               tata kelola data pribadi (PDP)          │
│    • TASK-303, TASK-304    : Arsitektur hybrid webchat & pendamping   │
├────────────────────────────────────────────────────────────────────────┤
│ 5. 📑 Office & Legal PUU Automation                                    │
│    • TASK-299 : Kurasi taksonomi matriks redline PUU (COMPLETED)       │
│    • TASK-300 : Migrasi storage naskah terproteksi (COMPLETED)         │
│    • TASK-301 : Request whitelist PDF WhatsApp SATRIA (COMPLETED)      │
│    • TASK-302 : Otomatisasi integrasi SIKERJA Kemendagri (ACTIVE)      │
└────────────────────────────────────────────────────────────────────────┘
```

---

## 📁 Struktur Direktori & Siklus Hidup (*Lifecycle*)

```
tasks/
├── 01_active/          # Task yang SEDANG AKTIF dikerjakan hari ini (steril, fokus)
├── 02_completed/       # Task yang SUDAH SELESAI diverifikasi (read-only reference)
├── 03_archive/         # Task yang USANG/SUPERSEDED atau dibatalkan (audit trail)
├── 04_backlog/         # Antrean rencana kerja masa depan
├── 05_status_reports/  # Laporan status verifikasi dinamis per task
├── workspace/          # Scratchpad / artefak per task (jika ada)
├── README.md           # Panduan gerbang pengetahuan ini
└── tasks_manifest.json # Sumber kebenaran manifes mesin (Tier 1)
```

### Alur Siklus Hidup:
```
[04_backlog] ──(Mulai Pengerjaan)──► [01_active] ──(Selesai & Lulus Tes)──► [02_completed]
      │                                    │
      └─────────(Tergantikan/Usang)────────┴───────────────────────────────► [03_archive]
```

---

## 🤖 Protokol Cold-Start bagi AI Agent (30 Detik)

Saat memulai sesi baru tanpa konteks obrolan sebelumnya:
1. **Periksa Posisi Git**:
   ```bash
   git status -sb && git log -n 5 --oneline
   ```
2. **Periksa Task Aktif**:
   Buka `tasks/01_active/` untuk melihat task yang sedang berjalan, atau periksa `tasks/tasks_manifest.json` seksi `active_tasks`.
3. **Patuhi Invariant**:
   Selalu rujuk aturan keselamatan di `AGENTS.md` (no sudo, no destructive git, zero leakage memory, storage isolation).

---

## ⚙️ Manifes Mesin & Gate Anti-Drift

Integritas berkas task di disk dipantau secara ketat oleh gerbang deterministik:
- **Sinkronisasi Manifes**:
  ```bash
  python3 scripts/maintenance/sync_tasks_manifest.py
  ```
- **Verifikasi Gate (CI/CD)**:
  ```bash
  make tasks-check
  ```
  *(Menguji kesesuaian disk `tasks/*/TASK-*.md` dengan `tasks/tasks_manifest.json`. Gate harus selalu keluar dengan status 0).*
