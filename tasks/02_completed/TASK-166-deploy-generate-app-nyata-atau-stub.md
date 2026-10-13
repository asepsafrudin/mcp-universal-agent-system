# TASK-166: Implementasi Nyata atau Deklarasi Eksplisit Stub `generate_app`/`deploy_app`

**Dibuat:** 2026-10-12
**Status:** COMPLETED ✅
**Priority:** HIGH
**Assignee:** TBD
**Parent Epic:** [TASK-164](./TASK-164-fullstack-agentic-coding-readiness-epic.md)

---

## Deskripsi

`integrations/development/tools.py` masih berisi demo TASK-033:

- `generate_app()` menulis satu `app.py` Flask + `requirements.txt` lalu mengembalikan string perintah — dapat dianggap "bisa bikin app", padahal kerangka minimal.
- `deploy_app()` **hanya** mengembalikan `'🚀 ' + app_name + ' deployed to ' + platform` (`tools.py:28`) — **tidak ada deployment nyata**.

Ini memberi kesan "fullstack + deployment" padahal tidak. Task ini memaksa kejujuran: implementasi nyata, atau tandai eksplisit sebagai stub/eksperimental (fail-fast, bukan klaim palsu).

## Dampak

- ❌ Klaim deployment di dokumen/README tidak sesuai realita.
- ❌ Agent/user dapat mempercayai output "deployed" yang menyesatkan.

## Temuan Preflight (2026-10-12)

Audit lebih dalam menemukan bahwa modul development **bukan sekadar stub — ia rusak & dead code**:

- `integrations/development/tools.py` berisi backslash-quote harfiah (`\"`) → **`SyntaxError`**, sehingga tak bisa di-import.
- **Kolateral korupsi identik (4 berkas):** `integrations/development/tools.py`, `domains/development.py`, `services/puu_timeline.py`, `tests/test_task033_end2end.py`.
- `domains/development.py` juga memanggil `await generate_app(...)` padahal `generate_app` sinkron.
- Modul development **tidak teregistrasi** di `core/bootstrap.py` (tidak ada tool MCP aktif).

Keputusan user: **repair + jadikan jujur + fix kolateral** (bukan karantina).

## Acceptance Criteria

- [x] `deploy_app()` **DILARANG** mengembalikan pesan sukses tanpa deployment nyata. Pilih: implementasi nyata (mis. `systemd`/`docker compose`/script deploy) **atau** `raise NotImplementedError("deploy_app belum diimplementasi")`.
- [x] `generate_app()`: naikkan standar menjadi app yang benar-benar dapat dijalankan **dan** memiliki smoke test, **atau** beri label eksplisit "experimental/minimal scaffold" pada docstring + tool description.
- [x] Perbarui deskripsi MCP tool + dokumentasi agar klaim match implementasi.
- [x] Tidak ada pesan sukses statis (`'🚀 ... deployed ...'`) yang tidak didahului verifikasi status nyata.
- [x] Unit test: `deploy_app()` tanpa backend nyata **wajib** gagal/menandai eksplisit (bukan mengembalikan string).
- [x] Repair korupsi `\"` pada 4 berkas (target + kolateral) hingga `ast.parse` lolos.
- [x] `generate_app()` menulis ke `storage/generated_apps/` (storage isolation), bukan root `generated_apps/`.

## Subtasks

- [x] 166-A: Tentukan keputusan (implementasi nyata vs deklarasi stub) bersama user.
- [x] 166-B: Terapkan keputusan pada `generate_app`/`deploy_app`.
- [x] 166-C: Sinkronkan docstring, tool description, dan dokumen terkait.
- [x] 166-D: Tambah unit test untuk kedua fungsi.
- [x] 166-E: Repair korupsi `\"` (4 berkas) + buang `await` pada fungsi sinkron.
- [x] 166-F: Rapikan lint berkas kolateral (`puu_timeline.py`, `test_task033_end2end.py`).

## Dependensi

- Depends on: None
- Related: TASK-152 (production deployment hardening), TASK-164 (G1)
- Blocks: Klaim "fullstack + deploy" pada dokumen

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Ekspektasi user bahwa deploy sudah jalan | Sampaikan perubahan perilaku (fail-fast) di log & catatan rilis |
| Duplikasi dengan TASK-152 | TASK-152 fokus hardening produksi; task ini fokus kejujuran tool di hub — jaga batas |

## Catatan untuk Agent

- File target: `core/mcp-unified/integrations/development/tools.py`.
- Investigasi apakah ada pemanggil `deploy_app`/`generate_app` lain sebelum mengubah signature.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-12 | BACKLOG | Command Code Agent | Task dibuat dari audit Epic TASK-164 (temuan G1) |
| 2026-10-12 | COMPLETED | Command Code Agent | Preflight menemukan korupsi `\"` (4 berkas, dead code). Eksekusi: repair korupsi; `deploy_app`→`NotImplementedError`; `generate_app` eksperimental + storage-isolated; fix `await`; 3 unit test (3/3) + lint bersih. Bukti: `tasks/05_status_reports/TASK-166-status.md` |
