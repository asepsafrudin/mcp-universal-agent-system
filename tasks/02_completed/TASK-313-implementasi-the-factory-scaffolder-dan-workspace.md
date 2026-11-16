# TASK-313: Implementasi The Factory — Scaffolder Otomatis, Katalog Arketipe, dan Standardisasi Kontrak Workspace

**Dibuat:** 2026-11-16  
**Status:** COMPLETED  
**Priority:** HIGH  
**Assignee:** Antigravity (Google DeepMind)  
**Dokumen Arsitektur Terkait:** `docs/02-architecture/23-the-factory-architecture-dan-ekosistem-workspace.md`

---

## Deskripsi

Membangun fondasi eksekutif **The Factory** (mesin pemroduksi perangkat lunak otonom) yang mampu melahirkan, mengonfigurasi, dan menstandarisasi proyek-proyek di dalam `workspace/` secara cerdas (*smart*), efisien, dan ramah token (*token friendly* $\le 300$ token per eksekusi).

Tugas ini menyelesaikan ambiguitas penamaan entitas `tasks/workspace/`, menyediakan katalog arketipe modern (React 19/Vite 6 dan FastAPI/Python), mengimplementasikan skrip smart generator `scaffold_project.py`, dan menerbitkan kontrak akta kelahiran `PROJECT.md` pada proyek-proyek domain yang sudah hidup di `workspace/`.

## Acceptance Criteria

- [x] **Fase 1**: Relokasi 109 folder scratch lawas dari `tasks/workspace/` ke `storage/archive/tasks_scratch/` agar entitas `workspace/` di root bersifat unik dan definitif.
- [x] **Fase 2**: Penyediaan cetakan arketipe dasar di `templates/archetypes/`:
  - `templates/archetypes/dashboard-react-ts`: React 19 + Vite 6 + TailwindCSS v4 + tema Bangda yang lulus uji `frontend_detect`.
  - `templates/archetypes/service-fastapi-py`: Python 3.12 + FastAPI + SQLite WAL + Pydantic v2 + endpoint `/health`.
- [x] **Fase 3**: Implementasi skrip generator satu perintah `scripts/ops/scaffold_project.py`:
  - Menyalin arketipe tanpa membebani prompt LLM (*off-prompt scaffolding*).
  - Alokasi otomatis port jaringan yang belum terpakai dari `config/port-registry.json`.
  - Pembuatan symlink storage: `workspace/<project>/storage -> ../storage`.
  - Penerbitan otomatis akta kelahiran `PROJECT.md` di root proyek.
- [x] **Fase 4**: Backfill akta kelahiran `PROJECT.md` pada 5 proyek aktif utama:
  - `workspace/evaluasi-uu23-2014/PROJECT.md`
  - `workspace/landingpage/PROJECT.md`
  - `workspace/satria-bot/PROJECT.md`
  - `workspace/DASHTU-SUPD-II/PROJECT.md`
  - `workspace/sikerja_kemendagri/PROJECT.md`
- [x] **Fase 5**: Uji verifikasi, sinkronisasi manifes `tasks/tasks_manifest.json`, dan kelulusan penuh gate `make tasks-check` & `make gate`.

## Subtasks

- [x] 313-A: (Fase 1) Relokasi `tasks/workspace/` ke `storage/archive/tasks_scratch/` dan bersihkan git status.
- [x] 313-B: (Fase 2) Bangun cetakan arketipe `templates/archetypes/dashboard-react-ts/` dan `service-fastapi-py/`.
- [x] 313-C: (Fase 3) Tulis skrip generator `scripts/ops/scaffold_project.py` dan uji coba mode dry-run.
- [x] 313-D: (Fase 4) Terbitkan `PROJECT.md` pada 5 proyek aktif di `workspace/`.
- [x] 313-E: (Fase 5) Sinkronisasi manifes task, uji semua test suite, dan selesaikan commit atomik.
