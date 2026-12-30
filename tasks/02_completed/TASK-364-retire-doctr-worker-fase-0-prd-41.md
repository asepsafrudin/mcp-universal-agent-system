# TASK-364: Retire `doctr-worker` — Eksekusi Fase 0 PRD 41 (Migrasi Komponen Berat RAM ke Rust)

**Dibuat:** 2026-12-29
**Status:** COMPLETED
**Priority:** HIGH
**Assignee:** Zed Agent
**Terkait:** [`PRD 41 Fase 0`](../../docs/09-proposals/41-prd-migrasi-komponen-berat-ram-ke-rust.md), [`Proposal 33`](../../docs/09-proposals/33-adopsi-oar-ocr-rust.md), `storage/reports/benchmark-oar-ocr-vs-doctr.md`

---

## Deskripsi

Mengeksekusi Fase 0 PRD 41: menghentikan ketergantungan pada daemon `doctr-ocr.service` (Python + PyTorch, ~427 MiB RSS permanen) karena backend OCR lokal Rust `services/ocr-worker` (`oar-ocr`) sudah menjadi jalur utama dan dinyatakan GO pada Proposal 33.

## Acceptance Criteria

- [x] AC-01: Tidak ada proses `doctr_server.py` berjalan setelah unit dinonaktifkan; RSS host turun ≥ 400 MiB (~427–437 MiB dari proses docTR).
- [x] AC-02: Semua test OCR lulus; mode `vision`/`handwriting` tetap punya jalur VLM yang jelas (error terstruktur `vlm_unavailable` bila model belum ada).
- [x] AC-03: Bila `oar-worker` gagal/tidak tersedia, respons error terstruktur dan tidak menggantung; fallback docTR nonaktif secara default (`OCR_ALLOW_DOCTR_FALLBACK=false`).
- [x] AC-04: Unit `doctr-ocr.service` dinonaktifkan dari startup (disable), dengan jalur rollback terdokumentasi.
- [x] AC-05: Registry/dokumentasi (port 8090, worker registry, panduan OCR) mencerminkan status retired.

## Subtasks

- [x] 364-A: Tambah flag & fallback terstruktur di `servers/document/tools/ocr_client.py` (+ test unit).
- [x] 364-B: Gate fallback docTR pada konsumen lain (`apps/satria-bot`, `services/ai-orchestrator`, `services/satria-mcp`) dan perbaiki health check agar memeriksa `oar-worker`.
- [x] 364-C: Nonaktifkan `doctr-ocr.service` (user systemd) dan verifikasi proses/RAM.
- [x] 364-D: Verifikasi mode OCR (`fast`/`standard`/`deep`/`structured`/`vision`/`handwriting`) dan health endpoint.
- [x] 364-E: Perbarui registry, dokumentasi, status PRD, lalu luluskan task.

## Dependensi

- Depends on: Proposal 33 (sudah GO), PRD 41 (disetujui untuk Fase 0)
- Blocks: TASK Fase 1 (Gelombang 1 server MCP Rust)

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Konsumen lain masih memanggil `:8090` langsung | Gating `OCR_ALLOW_DOCTR_FALLBACK=false` di semua konsumen terdeteksi + fallback tier berikutnya (Tesseract/GCV/VLM) tetap ada |
| Mode `vision`/`handwriting` gagal | Jalur VLM Ollama tidak bergantung pada docTR; error terstruktur `vlm_unavailable` dipertahankan |
| Rollback dibutuhkan | Unit tidak dihapus, hanya di-disable: `systemctl --user enable --now doctr-ocr.service` + `OCR_ALLOW_DOCTR_FALLBACK=true` |

---

## Hasil Eksekusi (2026-12-29)

### Perubahan Kode & Konfigurasi

- `servers/document/tools/ocr_client.py`: tambah `_env_flag`, `DOCTR_FALLBACK_ENABLED` (default `false`), `_doctr_allowed()`, `_is_doctr_http_available()`, `is_service_available()` memilih backend aktif, `call_service()` gagal-terstruktur saat oar gagal/tidak tersedia/mode tak didukung, `describe_backends()` melaporkan `ocr_local_backend`, `oar_worker`, `doctr_service.enabled`.
- `servers/tests/test_document_ocr_backend.py`: 7 unit test baru (fallback nonaktif, oar gagal, mode tak didukung, fallback opt-in, availability, describe_backends).
- `apps/satria-bot/src/handlers/ocr_handler.py`: `_doctr_fallback_enabled()`, health check memeriksa `oar_worker_available`, tier docTR di-gate.
- `services/ai-orchestrator/document_intelligence.py`: `_doctr_fallback_enabled()`, jalur docTR di-gate pada ekstraksi PDF & gambar.
- `services/satria-mcp/src/upstream_bridge.py`: `_call_doctr_raw()` mengembalikan error terstruktur bila fallback nonaktif.
- `config/env/.env.core`, `config/env/.env.satria-mcp`: `OCR_LOCAL_BACKEND=oar`, `OCR_ALLOW_DOCTR_FALLBACK=false`.
- Registry & dokumentasi: `config/port-registry.json`, `config/worker-registry.json`, `docs/04-operations/08-port-registry.md`, `docs/05-integrations/ocr-technical/ocr-deployment-guide.md`, `docs/09-proposals/33-...`, `docs/09-proposals/41-...`.

### Unit Systemd

- `systemctl --user disable --now doctr-ocr.service` → `is-enabled: disabled`, `is-active: inactive`.
- Proses `doctr_server.py` tidak ada; port `8090` tertutup (`ss`).
- Rollback: `systemctl --user enable --now doctr-ocr.service` lalu set `OCR_ALLOW_DOCTR_FALLBACK=true` (unit tidak dihapus).

### Verifikasi Test

- `servers/tests/test_document_ocr_backend.py`: **7 passed**.
- `servers/tests/test_golden_calls_readonly.py` + `servers/tests/test_gdrive_ocr_tools.py`: **6 passed**.
- `services/ai-orchestrator/tests/test_document_intelligence_ocr.py`: **1 passed, 1 skipped** (sampel tidak tersedia).
- `document` server di-restart (`/home/aseps/MCP/.venv/bin/python3 scripts/ops/mcp_servers.py restart document`), `/backends` → `ocr_local_backend: oar`, `oar_worker.available: true`, `doctr_service.enabled: false`, `doctr_service.available: false`.

### Verifikasi Enam Mode OCR (`ocr_extract_text._run_sync`, `fallback=True`)

Sampel: `storage/tmp_probe_2024/pages/1539_L_-_ULA_Bangda_p1.png` dan `storage/tmp_probe_2024/0201_L - Agenda ULABangda.pdf`.

| Mode | Engine | Hasil | Karakter |
|---|---|---|---:|
| `fast` | `oar-ocr:pp-ocrv5_mobile` | sukses, 1.77 dtk | 1.052 |
| `standard` | `oar-ocr:pp-ocrv5_mobile` | sukses, 1.61 dtk | 1.052 |
| `deep` | `oar-ocr:pp-doclayout+slanet_plus` | sukses, 3.14 dtk | 1.522 |
| `structured` | `oar-ocr:pp-doclayout+slanet_plus` | sukses, 2.78 dtk | 1.522 |
| PDF `standard` | `oar-ocr:pp-ocrv5_mobile` | sukses, 24.66 dtk | 12.875 |
| PDF `structured` | `oar-ocr:pp-doclayout+slanet_plus` | sukses, 38.62 dtk | 13.884 |
| `vision` | — | gagal terstruktur `vlm_unavailable` (model `minicpm-v:8b` belum terpasang di Ollama) | — |
| `handwriting` | — | gagal terstruktur `vlm_unavailable` (idem) | — |

Catatan operasional: layanan `ai-orchestrator`, `satria-mcp`, dan `satria-bot` yang sudah berjalan perlu restart pada jendela pemeliharaan berikutnya agar memuat gating `OCR_ALLOW_DOCTR_FALLBACK` (sebelum restart, jalur docTR akan gagal koneksi cepat lalu jatuh ke tier berikutnya/VLM tanpa menggantung karena port 8090 sudah tertutup).

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-12-29 | ACTIVE | Zed Agent | Task dibuat untuk Fase 0 PRD 41 |
| 2026-12-29 | COMPLETED | Zed Agent | `doctr-ocr.service` di-disable; gating fallback + test + verifikasi 6 mode OCR lulus |
