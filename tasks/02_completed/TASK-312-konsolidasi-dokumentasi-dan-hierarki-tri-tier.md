# TASK-312: Konsolidasi Dokumentasi & Peta Hierarki Otoritas (Tri-Tier Documentation Architecture)

**Dibuat:** 2026-11-16  
**Status:** COMPLETED  
**Priority:** HIGH  
**Assignee:** Antigravity (Google DeepMind)  
**Terkait:** TASK-308, TASK-311

---

## Deskripsi

Restrukturisasi dan konsolidasi dokumentasi proyek di direktori `docs/` untuk mengatasi fragmentasi informasi, pencemaran sesi LTM mentah, dan ketidakjelasan hierarki kebenaran. Diterapkan arsitektur dokumentasi bertingkat (*Tri-Tier Documentation Architecture*) yang memandu manusia maupun AI agent dalam menavigasi sumber kebenaran secara deterministik.

## Acceptance Criteria

- [x] Pembersihan direktori `docs/` dari berkas sesi mentah dan TODO usang:
  - 14 log sesi LTM direlokasi ke `docs/archive/sessions_2026/`.
  - 7 berkas TODO usang direlokasi ke `docs/archive/tasks_archive/`.
- [x] Unifikasi folder arsip yang terfragmentasi:
  - Menggabungkan `03-archive/`, `04-ops/`, `105-summary/`, dan `99-archive/` ke dalam satu folder kanonik `docs/archive/`.
- [x] Perumusan dan penerbitan Arsitektur Otoritas Bertingkat (*Tiered Source of Truth*) di `docs/README.md`:
  - **Tier 0: Kode Sumber & Tes Aktual** (`servers/`, `shared/`, `core/`, `tests/`)
  - **Tier 1: Manifest Otoritatif Mesin** (`config/modular-servers.json`, `tasks/tasks_manifest.json`, `config/port-registry.json`, `config/cron-registry.json`)
  - **Tier 2: Aturan Kanonik Agent & Meta** (`AGENTS.md`, `.agents/AGENTS.md`, `docs/00-meta/`)
  - **Tier 3: Pengetahuan Operasional & Dokumentasi Sistem** (`docs/`, `tasks/`, `skills/`)
- [x] Peta navigasi terpadu: Menyediakan panduan navigasi cepat bagi agen cold-start untuk menemukan spesifikasi modul tanpa brute-force search.
- [x] Verifikasi zero-regression: Semua tes validasi frontmatter dan konfigurasi global lulus.

## Log Penyelesaian (Fase A–C)

| Fase | Commit | Deskripsi |
|---|---|---|
| Fase A | `800e38d` | Pembersihan berkas sesi LTM, TODO usang, dan unifikasi arsip ke `docs/archive/` |
| Fase B & C | `dfe0d27` | Perumusan Tri-Tier Source of Truth dan penerbitan peta navigasi di `docs/README.md` |

---
**Hasil Verifikasi:** `docs/README.md` aktif sebagai gerbang navigasi utama.
