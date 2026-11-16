# TASK-311: Restrukturisasi & Tata Kelola Skrip (Lifecycle-Driven Script Governance)

**Dibuat:** 2026-11-16  
**Status:** COMPLETED  
**Priority:** CRITICAL  
**Assignee:** Antigravity (Google DeepMind)  
**Terkait:** TASK-307, TASK-309, TASK-310

---

## Deskripsi

Restrukturisasi menyeluruh dan tata kelola direktori `scripts/` untuk menghapus antipattern *flat-sprawl* (183 skrip tanpa kategori di root `scripts/`). Seluruh skrip diklasifikasikan secara ketat berdasarkan siklus hidup (*lifecycle-driven taxonomy*), rujukan konsumen diperbarui, kompatibilitas symlink diselesaikan, dan katalog resmi diterbitkan.

## Acceptance Criteria

- [x] Klasifikasi dan relokasi 46 skrip kanonik aktif ke subdirektori operasional:
  - `scripts/ops/`: Utilitas operasional ad-hoc, runner, launcher, dan tool bridges (24 skrip).
  - `scripts/cron/`: Rutinitas terjadwal crontab/systemd timer (11 skrip).
  - `scripts/etl/`: Pipeline sinkronisasi data & ingest batch (7 skrip).
  - `scripts/maintenance/`: Pemeliharaan basis data, vacuum, backup, dan manifest sync (4 skrip).
- [x] Relokasi 137 skrip ad-hoc dan task satu kali:
  - `scripts/archive/tests/`: 75 skrip tes ad-hoc non-pytest.
  - `scripts/archive/tasks/`: 62 skrip eksekusi task spesifik masa lalu.
- [x] Pembaruan seluruh konsumen otoritatif:
  - `Makefile` (target `test`, `health`, `lint`, `gate`, `backup`, dll.).
  - `config/cron-registry.json` dan crontab aktif (`crontab -l`).
  - `.mcp.json` dan konfigurasi IDE agent.
  - Systemd service generator dan unit files.
- [x] Fase transisi symlink:
  - 57 symlink kompatibilitas dibuat saat fase transisi, lalu dicabut bersih setelah verifikasi.
- [x] Penerbitan katalog tata kelola dan rulebook `scripts/README.md`.
- [x] Pembaruan lintas entitas (rulebook kanonik `AGENTS.md`, `README.md`, `config/global/GEMINI.md`, `~/.gemini/GEMINI.md`, `docs/generated/mcp-stack.md`).
- [x] Verifikasi zero-regression: Seluruh 68 tes unit/integrasi lulus 100%.

## Log Penyelesaian (Fase 1–5)

| Fase | Commit | Deskripsi |
|---|---|---|
| Fase 1–2 | `73705bb` | Relokasi 46 skrip kanonik aktif dan pembuatan 57 symlink kompatibilitas |
| Fase 3 | `9fccd7c` | Pembaruan konsumen otoritatif (`Makefile`, `cron-registry.json`, `crontab -l`, IDE config) |
| Fase 4 | `d33a11c`, `32e84fc` | Pengarsipan 75 skrip tes dan 62 skrip task ad-hoc ke `scripts/archive/` |
| Fase 5 | `8f56758` | Pencabutan 57 symlink sementara dan penerbitan katalog `scripts/README.md` |
| Alignment | `b915a6d` | Penyelarasan rujukan rulebook, panduan, dan skrip ke arsitektur taksonomi baru |

---
**Hasil Verifikasi:** Lulus penuh tanpa regresi. Baseline test suite (68 tests) passed.
