# TASK-310: Penyatuan Dualitas Arsitektur Modular MCP & Higiene Ruang Kerja

**Dibuat:** 2026-11-16  
**Status:** COMPLETED  
**Priority:** CRITICAL  
**Assignee:** Antigravity AI  
**Tindak Lanjut Dari:** [TASK-309](file:///home/aseps/MCP/tasks/01_active/TASK-309-refactoring-modular-mcp-shared-primitives.md)  

---

## 1. Deskripsi & Latar Belakang

Berdasarkan hasil inspeksi komprehensif repositori `/home/aseps/MCP`, ditemukan dualitas arsitektur dan redundansi direktori yang berpotensi membingungkan AI Agent dan pengembang manusia:

1. **Dualitas Arsitektur Modular (`servers/` vs `services/modular-mcp/`)**:
   - `servers/` (di root) adalah implementasi resmi berbasis FastAPI / SSE / Systemd (Port `8002`–`8017`).
   - `services/modular-mcp/` adalah repositori *git clone* terpisah (`multiple-mcp-server-by-kimi`) berbasis Stdio yang didaftarkan ke Antigravity IDE (`~/.gemini/config/mcp_config.json`).
   - Akibatnya: modifikasi kode pada `servers/` tidak berefek ke runtime Stdio IDE, memicu kebingungan dan *code drift*.
2. **Dual Database Memori**:
   - `data/memory_v2.db` (12 MB, aktif termutakhir) vs `storage/admin_data/memory_v2.db` (11 MB, versi lama).
3. **Folder Redundan & Kembar**:
   - `configs/` menduplikasi `config/`.
   - `backups/` di root menduplikasi `storage/backups/`.
   - `src/document_management/` adalah kode usang (Juli 2026) yang tidak lagi diimpor oleh modul mana pun.
   - Symlink berulang di root (`.agent`, `.blackboxrules`, `AGENT_RULES.md`).

---

## 2. Sasaran & Desain Arsitektur Terpadu (Unified Dual-Transport)

Menjadikan **[`servers/`](file:///home/aseps/MCP/servers/)** sebagai **Single Source of Truth (SSOT)** untuk seluruh layanan MCP dengan mendukung dua jenis protokol transport dari basis kode yang sama:

```text
                                  ┌─────────────────────────────┐
                                  │      servers/ (SSOT)        │
                                  │   (Logika Bisnis & Tools)   │
                                  └──────────────┬──────────────┘
                                                 │
                        ┌────────────────────────┴────────────────────────┐
                        ▼                                                 ▼
             JALUR A: SSE / HTTP                               JALUR B: Stdio
            (servers/<domain>/main.py)                    (servers/stdio_runner.py)
                        │                                                 │
             Port 8002-8017 via Systemd                         Handshake JSON-RPC Stdio
                        │                                                 │
             • LibreChat Web                                   • Antigravity IDE
             • Satria Bot Gateway                              • Claude Code / Cursor
             • Background Workers
```

---

## 3. Acceptance Criteria

- [x] (Wajib) Tercipta `servers/stdio_runner.py` generik berbasis `servers.base` yang mampu mengekspos domain apa pun (`memory`, `knowledge`, `skills`, `core`, `bridge`, `office`) via Stdio JSON-RPC.
- [x] (Wajib) Pengujian handshake Stdio untuk seluruh modul modular lulus 100%.
- [x] (Wajib) Berkas `~/.gemini/config/mcp_config.json` dimutakhirkan:
  - `PYTHONPATH` mengarah ke `/home/aseps/MCP`.
  - Runner Stdio (`mcp-memory-server`, `mcp-knowledge-server`, `mcp-skills-server`, `mcp-core-server`, `mcp-bridge-server`, `mcp-office-server`) beralih ke `servers/stdio_runner.py`.
- [x] Database memori dikonsolidasikan ke jalur kanonik `storage/admin_data/memory_v2.db` (menggunakan basis data terupdate 611 entri) dan referensi path diselaraskan dengan symlink.
- [x] Folder `services/modular-mcp/` dipindahkan dan diarsipkan ke `storage/archive/legacy_modular_mcp/`.
- [x] Folder `configs/` disatukan ke `config/` dan direktori fisik `configs/` diganti symlink kompatibilitas.
- [x] Kode mati `src/document_management/` dipindahkan ke `storage/archive/legacy_src_document_management/`.
- [x] Symlink ganda di root dibersihkan (`.agent`, `.blackboxrules`, `AGENT_RULES.md`).
- [x] Seluruh automated test (`pytest servers/tests/ shared/office/tests/`) lulus hijau 100% tanpa regresi (48 passed).

---

## 4. Rencana Tahapan Eksekusi (Roadmap Bernomor)

### Fase 1: Pembuatan Generic Stdio Runner di `servers/`
- [x] **310-A**: Rancang dan implementasikan `servers/stdio_runner.py` menggunakan pustaka `mcp` resmi dan discovery registry dari `servers.base`.
- [x] **310-B**: Buat test suite pengujian handshake Stdio di `servers/tests/test_stdio_runner.py`.
- [x] **310-C**: Verifikasi modul `memory`, `knowledge`, `skills`, `office`, dan `core` dapat dijalankan via perintah:
  ```bash
  .venv/bin/python -m servers.stdio_runner <module_name>
  ```
- **Commit**: `feat(servers): implementasikan generic stdio_runner untuk unifikasi modular mcp`

### Fase 2: Konsolidasi Database Memori & Higiene Folder Config
- [x] **310-D**: Sinkronkan `data/memory_v2.db` (611 memori) ke `storage/admin_data/memory_v2.db`, backup versi lama, dan pasang symlink `data/memory_v2.db -> ../storage/admin_data/memory_v2.db`.
- [x] **310-E**: Pindahkan isi `configs/bidang_mapping.json` dan `configs/inject_payloads/` ke dalam `config/`, mutakhirkan skrip pipeline, dan buat symlink `configs -> config`.
- [x] **310-F**: Hapus direktori fisik duplikat `configs/`.
- **Commit**: `refactor(storage,config): konsolidasikan database memori dan satukan folder config`

### Fase 3: Migrasi Konfigurasi Antigravity IDE (`mcp_config.json`)
- [x] **310-G**: Backup berkas `~/.gemini/config/mcp_config.json` ke `~/.gemini/config/mcp_config.json.backup_task310`.
- [x] **310-H**: Perbarui definisi server modular di `mcp_config.json` agar menggunakan runner kanonik:
  - `command`: `/home/aseps/MCP/.venv/bin/python`
  - `args`: `["-m", "servers.stdio_runner", "<domain>"]`
  - `env.PYTHONPATH`: `/home/aseps/MCP`
- [x] **310-I**: Verifikasi ketersediaan dan respon tool via Antigravity session (5 server teruji: core, memory, knowledge, skills, office).
- **Commit**: `chore(config): mutakhirkan mcp_config.json IDE ke runner kanonik servers/`

### Fase 4: Pembersihan Kode Usang & Pengarsipan `services/modular-mcp/`
- [x] **310-J**: Pindahkan `services/modular-mcp/` ke `storage/archive/legacy_modular_mcp/`.
- [x] **310-K**: Pindahkan `src/document_management/` ke `storage/archive/legacy_src_document_management/`.
- [x] **310-L**: Pindahkan `brain/whatsapp_memory.sqlite` ke `storage/archive/legacy_brain_db/` dan bersihkan direktori `brain/` di root.
- [x] **310-M**: Bersihkan symlink redundan di root (`.agent`, `.blackboxrules`, `AGENT_RULES.md`).
- **Commit**: `chore(archive): arsipkan modul modular-mcp usang dan rapikan struktur root`

### Fase 5: Verifikasi Penuh & Pembaruan Dokumentasi Arsitektur
- [x] **310-N**: Jalankan rangkaian tes menyeluruh:
  ```bash
  .venv/bin/pytest servers/tests/
  .venv/bin/pytest shared/office/tests/
  ```
- [x] **310-O**: Perbarui dokumen arsitektur [`docs/02-architecture/`](file:///home/aseps/MCP/docs/02-architecture/) dan `config/modular-servers.json`.
- [x] **310-P**: Perbarui status di `tasks/tasks_manifest.json` ke COMPLETED.
- **Commit**: `docs(architecture): dokumentasikan unifikasi arsitektur dual-transport modular mcp`

---

## 5. Analisis Risiko & Mitigasi

| Risiko | Dampak | Mitigasi |
|---|---|---|
| **IDE MCP Client Gagal Handshake** saat runner dialihkan | Tool MCP IDE tidak terdeteksi | Runner wajib mengalihkan `sys.stdout = sys.stderr` sebelum inisialisasi agar stream JSON-RPC Stdio tidak terkorupsi oleh log print. |
| **Data Memori Timpa-Menimpa** saat konsolidasi DB | Kehilangan ingatan agent terbaru | Buat backup timestamped `storage/backups/memory_pre_consolidation.db` sebelum menimpa berkas lama. |
| **Dependensi Tersembunyi pada `services/modular-mcp`** | Skrip utilitas gagal import | Sebelum memindahkan folder, lakukan grep pencarian import `services.modular_mcp` di seluruh pohon proyek. |

---

## 6. Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---|---|---|---|
| 2026-11-16 | ACTIVE | Antigravity AI | Dokumen task dibuat berdasarkan persetujuan rekomendasi arsitektur penyatuan modular MCP. |
| 2026-11-16 | IN_PROGRESS | Antigravity AI | Fase 1 selesai: servers/stdio_runner.py dan test suite berhasil diuji (handshake JSON-RPC Stdio 100% hijau). |
| 2026-11-16 | IN_PROGRESS | Antigravity AI | Fase 2 selesai: memory_v2.db dikonsolidasi (611 memori), configs/ disatukan ke config/ dengan symlink kompatibilitas. |
| 2026-11-16 | IN_PROGRESS | Antigravity AI | Fase 3 selesai: mcp_config.json IDE berhasil dialihkan ke servers.stdio_runner (core, memory, knowledge, skills, office). |
| 2026-11-16 | IN_PROGRESS | Antigravity AI | Fase 4 selesai: services/modular-mcp, src/document_management, dan brain/ diarsipkan ke storage/archive/; symlink ganda dibersihkan. |
| 2026-11-16 | COMPLETED | Antigravity AI | Fase 5 selesai: seluruh pengujian (48 tests) lulus hijau 100%, lineage arsitektur dimutakhirkan, dan manifest tugas diselesaikan. |

<!-- prune-backup-note-20261126 -->
> **Catatan pemangkasan (26 Nov 2026):** sebagian rujukan `storage/backups/...` pada
> dokumen ini sudah dipangkas saat pembersihan backup. Jejak lengkap (nama, ukuran,
> umur) ada di `storage/reports/prune-backups-20261126.txt`; kronologi dan alasannya di
> `storage/reports/INSIDEN-prune-backup-20261126.md`.
