# Materi Pengujian & Checklist Operasional Fase 3 (Konsolidasi Server — Observasi 2 Minggu)

**Rujukan:** [`PRD v3.1`](../09-proposals/PRD%20v3.1%20Konsolidasi%20Bertahap%20MCP%20Universal%20Agent%20System.md) §5 Fase 3 · [`TASK-358`](../../tasks/01_active/TASK-358-konsolidasi-bertahap-mcp-universal-agent-system.md) · [`DEPENDENCIES.md`](./DEPENDENCIES.md)
**Jendela Observasi Target:** `2026-12-16` s.d. `2026-12-30` (minimal **14 hari kalender** penuh)
**Alat Audit Read-Only:** [`scripts/ops/report_tool_telemetry.py`](../../scripts/ops/report_tool_telemetry.py)

---

## 0. Prasyarat Hari-0 (Wajib Sebelum Mulai Menghitung 14 Hari)

Telemetri [`append_tool_call_log`](../../servers/security_primitives.py#L169-L198) diaktifkan pada commit `6127c41f` (`2026-12-15 15:20 WIB`) untuk mencatat pemanggilan lintas **stdio** dan **HTTP/SSE** ke `logs/mcp-tool-calls.jsonl` (terpisah dari `logs/mcp-tool-calls-pytest.jsonl`). Proses `servers.stdio_runner` yang masih aktif sejak sebelum commit tersebut **belum** memuat pencatat baru.

- [ ] **Reload / restart klien MCP IDE** (`Antigravity` / `Command Code` / `Cline`) agar seluruh proses `servers.stdio_runner` memakai kode pasca-`6127c41f`.
- [ ] **Uji rekam `stdio` nyata (1x):** Jalankan 1 panggilan tool read-only lewat agen (mis. `mcp-core-server` atau `mcp-memory-server`), lalu pastikan muncul baris baru bertanda `"transport":"stdio"` di `logs/mcp-tool-calls.jsonl`.
- [ ] **Verifikasi seluruh daemon HTTP/SSE:** Jalankan `bash scripts/ops/mcp_health_check.sh` (`11/11` server modular `ready`).
- [ ] **Simpan baseline snapshot Hari-0:**
  ```bash
  /home/aseps/MCP/.venv/bin/python scripts/ops/report_tool_telemetry.py \
    --out storage/reports/fase3_telemetry_day00.md
  ss -tnp | grep -E "80(02|04|05|06|07|08|09|10|17|18|19)|8107|3080" \
    > storage/reports/fase3_sockets_day00.txt || true
  ```

---

## 1. Objek Uji Fase 3 (5 Keputusan Arsitektur Berbasis Data)

Tidak ada perubahan [`config/modular-servers.json`](../../config/modular-servers.json), `.mcp.json`, maupun [`config/port-registry.json`](../../config/port-registry.json) sebelum bukti ≥ 14 hari dikumpulkan dan disetujui pemilik (`HITL`).

| Objek Uji (Port & Tool) | Konsumen Terdaftar Saat Ini ([`DEPENDENCIES.md`](./DEPENDENCIES.md)) | Kriteria Keputusan di Akhir Hari-14 |
|---|---|---|
| **`document` (`:8007`, 2 tool) vs `office` (`:8017`, 26 tool)** | `.mcp.json`, profil `gdrive-index`, health monitor (`office` dipakai SSE LibreChat `:3080`) | Gabung `document` → `office` **hanya jika** tidak ada pemanggil berbeda di luar pengguna `office` dan GDrive/OCR tetap lancar. |
| **`decision` (`:8009`, 6 tool) & `orchestrator` (`:8010`, 5 tool, `depends_on: decision`)** | `.mcp.json`, `jev_url` & `maf_url` di `services/satria-mcp/src/config.py:40-41` | Arsipkan **hanya jika** `0` panggilan di log selama ≥ 14 hari **dan** `satria-mcp` tidak memakai fallback `:8009`/`:8010`. |
| **`bridge` (`:8008`, 17 tool)** | `.mcp.json` (`bridge_status`, `gemini_generate`, `telegram_*`, `gmail_*`, `vision_ocr`, `mikrotik_*`) | Evaluasi **per tool**: pertahankan tool yang aktif dipakai, tandai tool `0 calls` untuk dipangkas/diarsipkan. |
| **`legal` (`:8019`, 12 tool, SSE+HTTP)** | `.mcp.json`, `satria_kantor`, `services/satria-mcp`, CORS terdaftar | Dipertahankan beserta endpoint SSE/HTTP-nya selama ada konsumen aktif atau CORS terdaftar. |
| **SSE pada `office` (`:8017/sse`) & `ula` (`:8018/sse`)** | `services/librechat/librechat.yaml:47-48,155,169` (`:3080`, `satria.supd2.net`) | SSE **dilarang dihapus** jika terdeteksi koneksi `/sse` / `/messages` atau log `"transport":"http"` dari konsumen SSE. |

---

## 2. Jadwal Pengujian Terstruktur (Hari 1–14)

### A. Rutin Harian / 2 Hari Sekali (~2 menit)
- [ ] Bekerja seperti biasa di seluruh kanal produksi (agen IDE, LibreChat, WhatsApp Satria/Hasanah, ULA, notulensi/rapat, GDrive index) — hindari panggilan artifisial hanya untuk menaikkan angka.
- [ ] Cek jumlah baris dan ringkasan cepat:
  ```bash
  /home/aseps/MCP/.venv/bin/python scripts/ops/report_tool_telemetry.py
  ```
- [ ] Bila muncul entri `Error Tercatat` (`"success":false`), catat penyebabnya (izin, auth, timeout, atau argumen).

### B. Skenario Kerja Nyata per Domain (Hari 2–10 — Cegah *False Zero*)
Pastikan **minimal 1x** selama 2 minggu setiap alur bisnis nyata di bawah benar-benar dijalankan (bila memang dipakai operasional), supaya angka `0 calls` pada Hari-14 mencerminkan ketidakbutuhan nyata — bukan fitur yang kebetulan belum tersentuh:

- [ ] **1) Jalur `office` + `document`:** Jalankan alur penyusunan/baca naskah dinas atau ekstraksi/kompresi PDF via `mcp-office-server`, serta uji OCR dokumen pindaian bila ada kebutuhan nyata (`mcp-document-server` vs `office`).
- [ ] **2) Jalur LibreChat (`:3080`) → SSE `office` (`:8017`) & `ula` (`:8018`):** Buka LibreChat, jalankan minimal 1 percakapan yang memanggil tool **ULA** dan 1 percakapan tool **Office**, lalu cek apakah `/sse` dan `/messages` tercatat pada log server oleh skrip audit.
- [ ] **3) Jalur Satria (`:8107` `satria-mcp` + WhatsApp `:3001`/`:8105`/`:8001`):** Kirim kueri regulasi/dokumen hukum nyata lewat Satria WA atau klien SSE sehingga `satria-mcp` aktif, lalu cek panggilan masuk di `legal` (`:8019`), `decision` (`:8009`), dan `orchestrator` (`:8010`).
- [ ] **4) Jalur `bridge` (`:8008`):** Jalankan tugas operasional nyata yang biasa memakai Gmail, Telegram, MikroTik, Gemini, atau `vision_ocr` agar terlihat mana saja dari 17 tool `bridge` yang aktif di produksi.
- [ ] **5) Jalur Dev / Knowledge / Skills (`core`, `memory`, `knowledge`, `skills`):** Gunakan kerja harian IDE & refresh indeks `apps/gdrive-index/` agar proporsi pemakaian 4 server inti ikut terekam.
- [ ] **6) Jalur `decision` & `orchestrator`:** Verifikasi tidak ada skrip cron atau pipeline yang diam-diam memanggil `:8009`/`:8010`. Jika dalam operasi normal memang tidak pernah disentuh selama 14 hari, biarkan tetap `0`.

### C. Evaluasi Tengah Jalan — Hari ke-7 (`~2026-12-23`)
- [ ] Jalankan audit minggu pertama & simpan snapshot sementara ke `storage/`:
  ```bash
  /home/aseps/MCP/.venv/bin/python scripts/ops/report_tool_telemetry.py \
    --out storage/reports/fase3_telemetry_day07.md
  ```
- [ ] Verifikasi kedua transport (`stdio` **dan** `http`) muncul di laporan. Jika `stdio` masih `0`, ulangi langkah Hari-0 (reload MCP IDE).
- [ ] Pastikan 6 skenario kerja nyata di Bagian **B** sudah dijalankan minimal 1x.

### D. Evaluasi Akhir & Gerbang Keputusan Fase 3 — Hari ke-14 (`~2026-12-30`)
- [ ] Pastikan rentang observasi memenuhi ambang `>= 14` hari (`exit 0` dari `--check-window`):
  ```bash
  /home/aseps/MCP/.venv/bin/python scripts/ops/report_tool_telemetry.py \
    --min-days 14 --check-window \
    --out storage/reports/fase3_telemetry_14hari.md
  ss -tnp | grep -E "80(02|04|05|06|07|08|09|10|17|18|19)|8107|3080" \
    > storage/reports/fase3_sockets_day14.txt || true
  ```
- [ ] Review laporan akhir [`storage/reports/fase3_telemetry_14hari.md`](../../storage/reports/) bersama pemilik untuk menentukan keputusan per objek di Tabel §1 (`Gabung` / `Arsipkan` / `Pertahankan`).
- [ ] Hanya setelah persetujuan eksplisit pemilik:
  1. Perbarui `config/modular-servers.json`, `.mcp.json` (bila perlu), dan `config/port-registry.json`.
  2. Regenerasi unit systemd: `python3 scripts/ops/generate_systemd_units.py`.
  3. Verifikasi penuh: `pytest servers/tests/test_modular_manifest.py`, `make contract-check`, `make docs-drift-check`, `make migrate-gate`, dan `bash scripts/ops/mcp_health_check.sh`.
