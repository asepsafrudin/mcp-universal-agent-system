# TASK-139: Sandbox untuk Tool yang Menerima Path Absolut Bebas

**Dibuat:** 2026-09-28
**Status:** COMPLETED ✅
**Priority:** HIGH
**Assignee:** Cline IDE Agent

---

## Deskripsi

Lima tool MCP menerima path dari klien tanpa melalui `SafePath`, sehingga dapat membaca berkas di luar `ALLOWED_DIRECTORIES`. Dua di antaranya juga **mengirim isi berkas ke layanan eksternal**, sehingga jalur ini berfungsi sebagai kanal eksfiltrasi data.

> **Catatan lokasi:** target sebenarnya berada di repo publik **`asepsafrudin/multiple-mcp-server-by-kimi`** (clone lokal `/home/aseps/reviews/multiple-mcp-server-by-kimi`). `services/modular-mcp/` di hub adalah **gitignored** dan sebagian kedaluwarsa (tanpa `servers/document/`; versi `vision_server.py` lebih lama). Perubahan diterapkan pada checkout yang **lebih baru** (clone) agar tidak meregresi.

## Acceptance Criteria

- [~] Menjalankan `semantic_analyze_file` sebelum memodifikasi berkas >100 baris — **disubstitusi** dengan pembacaan penuh berkas target sebelum penyuntingan (tool Serena tidak dipakai).
- [x] Kelima tool menolak path di luar `ALLOWED_DIRECTORIES` dengan pesan error jelas (memakai helper TASK-138 / `SafePath`).
- [x] `knowledge_index` dengan `root` di luar allowed ditolak **sebelum** proses harvesting dimulai.
- [x] Harvester melewati berkas kredensial: `*credential*`, `*secret*`, `*token*`, `*.pem`, `*.key`, `service-account*`, `config/credentials/`.
- [x] Test regresi membuktikan penolakan path di luar allowed pada kelima tool.
- [x] Basis pengetahuan diaudit: `knowledge_chunks` **0** `file_path` berindikasi kredensial → tidak ada kontaminasi.
- [x] Hasil verifikasi dilaporkan di `tasks/05_status_reports/TASK-139-status.md`.

## Subtasks

- [x] 139-A: Helper validasi path terpusat (`shared/security.py` `SafePath`) dipakai di `knowledge/server.py`.
- [x] 139-B: Validasi pada `skills/server.py` (`skill_load_registry`) dan `document/server.py` (kedua tool).
- [x] 139-C: Validasi pada `bridge/vision_server.py` **sebelum** `read_bytes()` & pemanggilan API eksternal.
- [x] 139-D: Perluas skip berkas kredensial pada `servers/knowledge/harvester.py` (+ unit test).
- [x] 139-E: Audit `knowledge_v2.db` untuk `file_path` berindikasi kredensial.

## Dependensi

- Depends on: TASK-138 (helper validasi path yang benar) — **selesai**
- Blocks: None

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Pembatasan path memutus harvesting sah | `WORKSPACE_ROOT` + `/tmp` tetap allowed via `ALLOWED_DIRECTORIES` |
| Menghapus chunk berisiko | Audit lebih dulu — ternyata **0** kontaminasi |
| `vision_ocr` dipakai alur produksi | Diuji dengan berkas di `allowed_dir` sebelum batasan aktif |

## Catatan

`SafePath` sudah tersedia (TASK-138) dan dipakai dengan benar; pekerjaan ini memperluas pemakaiannya ke seluruh tool pembaca berkas.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-09-28 | BACKLOG | Cline IDE Agent | Task dibuat dari review lineage (TASK-135) |
| 2026-10-13 | COMPLETED | Command Code Agent | Validasi `SafePath` pada 5 tool (knowledge/skills/document×2/vision) + skip berkas kredensial di harvester + test regresi. Diterapkan & di-push ke repo publik `multiple-mcp-server-by-kimi` (commit `bbf8092`); suite 153 passed (kegagalan sisa = `memory/test_engine.py` pra-existing/PG). |
