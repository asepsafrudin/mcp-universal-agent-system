# TASK-165: Hapus Silent-Success Fallback pada OpenHands Local Runner

**Dibuat:** 2026-10-12
**Status:** COMPLETED ✅
**Priority:** CRITICAL
**Assignee:** TBD
**Parent Epic:** [TASK-164](./TASK-164-fullstack-agentic-coding-readiness-epic.md)

---

## Deskripsi

`integrations/openhands/bridge.py` memiliki **Mode B — Local Autonomous Fallback**. Ketika Docker, registry, atau LLM key tidak tersedia, cabang ini **tidak menjalankan agent apa pun**; ia hanya menambahkan dua langkah sintetis ("Context Initialization", "Task Inspection") lalu menetapkan `status = "SUCCESS"` (`bridge.py:197-218`). Akibatnya, sebuah task coding dapat dilaporkan **berhasil tanpa satu baris kode dieksekusi** — pelanggaran kejujuran status yang persis ditentang oleh pola TASK-143.

## Dampak

- ❌ Laporan palsu "SUCCESS" → trust issue & keputusan salah.
- ❌ Test suite ikut lolos karena hanya meng-assert `status in ("SUCCESS","COMPLETED")`.
- ❌ Menutupi kegagalan konfigurasi (Docker/LLM tak ada) alih-alih menampakkannya.

## Temuan Dokumentasi (Hambatan Implementasi)

Audit silang terhadap `docs/` menemukan hambatan **drift dokumen** (bukan larangan teknis) yang wajib ditangani dalam task ini. Rincian lengkap ada di Epic TASK-164 §Temuan Dokumentasi.

| Kode | Sumber | Lokasi | Dampak pada TASK-165 |
|---|---|---|---|
| D1 | `docs/00-meta/02-agent-operational-rules.md` | `:65` | Menyebut OpenHands "Primary Execution Engine" — kontradiksi baris 15 (MAF) & TASK-132; menghambat keputusan opsi (A) |
| D2 | `docs/03-workflows/openhands-antigravity-bridge.md` | `:9,:29,:72,:85` | Masih menjual "Docker sandbox **atau local runner**"; badge tak memuat `SKIPPED` (status baru opsi B) |
| D3 | `docs/README.md` | `:13,:129` | Mengkanonkan "OpenHands SOP" (basi pasca-TASK-132) |
| D4 | `core/mcp-unified/integrations/openhands/formatter.py` | `:61-63` | Banner `SUCCESS` mengklaim "diverifikasi OpenHands Sandbox" — decepsi yang **tidak** ditutup oleh perbaikan status saja |
| D5 | `docs/00-meta/03-openhands-work-standard.md` | `:34` | Jebakan nama: dokumen mewajibkan `run_coding_task` (subsistem `plugins/oh_integration`), bukan `openhands_run_task` (bridge ini) |
| D6 | `tasks/02_completed/TASK-132...` | 132-D/132-H | Klaim "OpenHands→MAF selesai", tetapi `bridge.py` tak punya import MAF → opsi (A) belum terbukti |

**Keputusan fail-fast:** standar global (TASK-143/TASK-174) mensyaratkan fail-fast **opt-in** dengan default permisif; karena itu implementasi memakai fail-fast di **batas return-value** (`FAILED`/`SKIPPED` + `error_message`), bukan abort proses. Ini konsisten dengan `docs/04-operations/deployment/production-readiness.md` §"Fail Fast, Fail Loud".

## Acceptance Criteria

- [x] Cabang fallback **DILARANG** menetapkan `SUCCESS` tanpa eksekusi nyata.
- [x] Solusi dipilih salah satu (dan didokumentasikan):
  - **(A) Eksekusi nyata:** delegasikan ke `MAFCodeAgent` (`core/agent-framework/code_agent.py`) sebagai runner in-process; atau
  - **(B) Fail-fast:** kembalikan `status="FAILED"`/`"SKIPPED"` + `error_message` eksplisit yang menyebut prasyarat kurang (Docker/LLM key).
- [x] Hapus langkah sintetis yang tidak merepresentasikan pekerjaan nyata.
- [x] Perbarui test agar **anti-deception**: assert bahwa `SUCCESS` hanya muncul bila ada bukti eksekusi (diff/perubahan berkas/log proses) — bukan sekadar field status.
- [x] Tambahkan test regresi: mode fallback tanpa prasyarat **wajib** berstatus non-SUCCESS.
- [x] Konsisten dengan pola fail-fast TASK-143.
- [x] **Banner formatter non-deceptive (G12/D4):** `formatter.py` **DILARANG** mengklaim "diverifikasi OpenHands Sandbox" bila eksekusi tidak benar-benar terjadi; klaim verifikasi hanya muncul saat ada bukti eksekusi.
- [x] `SKIPPED` ditambahkan ke daftar status resmi dan dirender dengan badge yang sesuai (bukan fall-through ⚪).
- [x] **Rekonsiliasi dokumen (G13/D1–D3):** perbaiki kontradiksi `docs/00-meta/02-agent-operational-rules.md`, selaraskan `docs/03-workflows/openhands-antigravity-bridge.md` (hapus klaim "local runner", tambah badge `SKIPPED`), dan `docs/README.md`.
- [x] Perubahan perilaku (status non-SUCCESS pada fallback) diberi **peringatan breaking-change** eksplisit sesuai aturan backward-compatibility.

## Subtasks

- [x] 165-A: Inventarisasi seluruh jalur yang menyetel `status="SUCCESS"` di `bridge.py`.
- [x] 165-B: Implementasi opsi (A) atau (B) pada cabang Mode B.
- [x] 165-C: Perbarui/ tambah test anti-deception (`tests/test_openhands_antigravity_bridge.py` dan sejenisnya).
- [x] 165-D: Dokumentasikan perilaku prasyarat di docstring/README modul.
- [x] 165-E: Perbaiki banner decepsi di `formatter.py` (:61-63) + tambah `SKIPPED` ke badge/daftar status.
- [x] 165-F: Rekonsiliasi drift dokumen — `02-agent-operational-rules.md`, `03-workflows/openhands-antigravity-bridge.md`, `docs/README.md` — dalam sesi yang sama (aturan doc-sync).

## Dependensi

- Depends on: None
- Related: TASK-143 (silent dummy mock orchestrator), TASK-132 (migrasi OpenHands→MAF)
- Blocks: TASK-172

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Perubahan status memutus konsumen hilir yang mengandalkan `SUCCESS` | Telusuri pemanggil `bridge` lebih dulu; sediakan status baru yang informatif (`SKIPPED`) dan tangani di pemanggil |
| MAF runner belum siap di lingkungan tanpa GPU/LLM | Prioritaskan opsi (B) fail-fast bila (A) belum matang |
| Opsi (A) diklaim selesai (TASK-132) tetapi `bridge.py` tanpa wiring MAF (D6) | Verifikasi `MAFCodeAgent.execute_task` lebih dulu; bila belum terwujud → pilih (B) |
| Perubahan status = breaking change bagi konsumen | Umumkan peringatan; pertahankan `SUCCESS` hanya saat eksekusi nyata; pertimbangkan escape hatch `ALLOW_MOCK_FALLBACK=1` (default off, pola TASK-143) |
| Fail-fast global bertentangan dengan default permisif | Fail-fast hanya di batas return-value bridge, bukan abort proses; sediakan health reporting |

## Catatan untuk Agent

- File target: `core/mcp-unified/integrations/openhands/bridge.py` (fokus baris ~197-218).
- **WAJIB** baca berkas via `semantic_analyze_file` sebelum memodifikasi (aturan template).
- Jangan mengubah perilaku Mode A (Docker) yang sudah benar.
- **Jebakan nama (D5):** jangan tertukar dengan `run_coding_task` milik `plugins/oh_integration/`; bridge ini mengekspos `openhands_run_task` di `integrations/openhands/`.
- Pemeriksaan prasyarat (Docker/LLM key) bisa salah simpul karena root `.env` menimpa `config/env/` tanpa peringatan dan sandbox vs host env dapat berbeda (lihat `docs/00-meta/04-project-conventions.md`, `docs/06-database/04-startup-matrix.md`).
- Dokumen wajib diperbarui pada sesi yang sama (`docs/00-meta/01-documentation-standards.md` §3) — jangan hanya ubah kode.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-12 | BACKLOG | Command Code Agent | Task dibuat dari audit Epic TASK-164 (temuan G2) |
| 2026-10-12 | BACKLOG | Command Code Agent | Uji kematangan vs `docs/`: ditambah temuan D1–D6, subtask 165-E (banner formatter) & 165-F (rekonsiliasi dokumen), plus AC & risiko terkait |
| 2026-10-12 | COMPLETED | Command Code Agent | Implementasi P1–P5: Mode B → MAF in-process + fail-fast `SKIPPED`, formatter anti-deception + badge `SKIPPED`, 6 test anti-deception (6/6 pass), rekonsiliasi 3 dokumen. Bukti: `tasks/05_status_reports/TASK-165-status.md` |
