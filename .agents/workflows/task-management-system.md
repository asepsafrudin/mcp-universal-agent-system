---
description: Protokol Verifikasi, Tata Kelola Task, dan Manifestasi Antar-Entitas (WAJIB)
---

# Protokol Manajemen Task & Manifestasi Antar-Entitas (WAJIB DIBACA)

Dokumen ini menetapkan protokol wajib bagi semua AI Agent dalam mengelola task, berinteraksi lintas entitas repositori, dan memverifikasi hasil sebelum menyatakan pekerjaan selesai.

## 🏛️ 1. Matriks Manifestasi Antar-Entitas (Lifecycle-Driven Architecture)

Setiap aksi rekayasa di workspace ini harus mematuhi alur siklus hubungan antar-entitas:

```
[Task Intent: tasks/] ──► [Eksekutor: scripts/ops|cron|etl|maintenance]
           │                                 │
           ▼                                 ▼
[Manifes Mesin: config/ & tasks/] ◄── [Kode Modul: servers/ & shared/]
           │                                 │
           ▼                                 ▼
[Dokumentasi Tri-Tier: docs/]     ◄── [Isolasi Data/Laporan: storage/]
```

### Batasan Tegas Tiap Entitas:
1. **tasks/ (State & Intent)**:
   - `tasks/01_active/`: Hanya untuk tugas yang benar-benar aktif hari ini.
   - `tasks/02_completed/`: Task selesai diverifikasi (read-only reference).
   - `tasks/03_archive/`: Task usang (*superseded/obsolete*) sebagai audit trail.
   - `tasks/tasks_manifest.json`: Manifes mesin otoritatif (Tier 1). Wajib disinkronkan via `python3 scripts/maintenance/sync_tasks_manifest.py` dan divalidasi via `make tasks-check`.
2. **scripts/ (Eksekutor Kanonik)**:
   - Dilarang membuat skrip eksekutif di root `scripts/`. Wajib gunakan subdirektori resmi: `scripts/ops/`, `scripts/cron/`, `scripts/etl/`, atau `scripts/maintenance/`.
3. **servers/ & shared/ (Runtime & Modular MCP v4.4)**:
   - Server berjalan modular via `servers.stdio_runner` berdasarkan `config/modular-servers.json`. Jangan menduplikasi logika backend.
4. **storage/ (Data Isolation - Invariant #14)**:
   - *"Code is Code, Data is Storage"*. Seluruh keluaran biner, laporan, backup, dan state wajib disimpan di `storage/` atau `logs/`, bukan di folder source code.
5. **docs/ (Dokumentasi Tri-Tier - Invariant Hierarchy)**:
   - Tier 0: Kode & tes aktual (`servers/`, `shared/`, `tests/`).
   - Tier 1: Manifes mesin (`config/*.json`, `tasks/tasks_manifest.json`).
   - Tier 2: Rulebook agent & meta (`AGENTS.md`, `.agents/`, `docs/00-meta/`).
   - Tier 3: Pengetahuan sistem & operasional (`docs/`, `tasks/`, `skills/`).

## 🛑 2. LARANGAN KERAS SEBELUM VERIFIKASI

**DILARANG KERAS** menulis ringkasan penyelesaian (walkthrough/summary), mencentang checkbox di file task, atau melaporkan kepada pengguna bahwa task "telah selesai" **SEBELUM** Anda menjalankan langkah-langkah verifikasi faktual di bawah ini. Asumsi bahwa operasi berhasil berdasarkan pesan commit atau log tool tanpa memverifikasi output akhir adalah sebuah **PELANGGARAN PROTOKOL**.

## ✅ 3. Protokol Verifikasi Faktual (Wajib Dijalankan)

Setiap penyelesaian task harus dibuktikan dengan fakta lapangan (faktual):

### A. Bukti Eksistensi & Perubahan File
Jika Anda mengklaim telah membuat, mengubah, atau memindahkan file:
- **WAJIB** kutip output nyata dari perintah seperti `ls -la <path>`, `find`, atau `cat` untuk file kecil, guna membuktikan file benar-benar ada di path yang direncanakan.
- Gunakan tool pencarian atau list_dir untuk memastikan perubahan.

### B. Bukti Operasi Git & Repository
Jika task mewajibkan Anda untuk commit atau push kode:
- **Bukti Commit:** Wajib tunjukkan output dari `git log -1 --oneline` atau `git status` sebagai bukti commit benar-benar berhasil, bukan hanya mengutip pesan rencana commit.
- **Bukti Push:** Wajib tunjukkan output dari perintah `git push` yang mencantumkan status update remote repositori.

### C. Validasi Sintaks, Tes & Gate Deterministik
- Jalankan tes dan gate yang relevan:
  - `make tasks-check` (jika mengubah `tasks/`).
  - `make gate` atau `.venv/bin/pytest tests/` (jika mengubah kode atau aturan).
  - Pastikan exit code 0 tanpa error.

### D. Protokol Task Chunking (<300 Baris Diff) & Anti-Token Exhaustion
- Jika implementasi diperkirakan menyentuh lebih dari 3 berkas atau menghasilkan lebih dari 300 baris diff:
  - Agen **WAJIB** memecah tugas ke dalam sub-fase bernomor (Fase 1, 2, 3) di dalam berkas task.
  - Setiap fase mikro dieksekusi dan diverifikasi secara independen sebelum beralih ke fase berikutnya.
  - Hal ini wajib ditaati untuk mencegah *context window exhaustion* dan kegagalan eksekusi mendadak.

## 📝 4. Format Pelaporan Penyelesaian (Walkthrough)

Setelah verifikasi sukses, tuliskan laporan dengan menyertakan:
1. **Tindakan & Perubahan Riil:** Rangkuman berkas yang dimodifikasi.
2. **Bukti Verifikasi Faktual:** Output pytest/linter/gate asli (exit code 0).
3. **Matriks Cakupan Tanpa Filter (Unfiltered Coverage Matrix):**
   - *Status Teruji Riil:* Fitur/alur yang sudah dieksekusi pada data nyata.
   - *Status Mock/Simulasi:* Fitur yang baru teruji secara sintesis.
   - *Batasan Nyata:* Area yang belum teruji beserta alasannya.

Jika verifikasi ini gagal dilakukan, subtask atau task tersebut **TIDAK BOLEH** dilaporkan selesai.
