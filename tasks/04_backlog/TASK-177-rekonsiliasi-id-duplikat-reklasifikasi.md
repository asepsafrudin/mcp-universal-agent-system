# TASK-177: Rekonsiliasi ID Duplikat, Reklasifikasi Task Stale, & Sinkronisasi Manifest

**Dibuat:** 2026-10-12
**Status:** BACKLOG
**Priority:** HIGH
**Assignee:** Supervisor Agent
**Parent Epic:** -

---

## Deskripsi

Audit tata kelola `tasks/` (dijalankan Supervisor Agent 2026-10-12) menemukan dua kelas masalah struktural yang belum bisa di-auto-fix tanpa keputusan renumerasi:

1. **Tabrakan ID (duplicate IDs).** Sepuluh nomor TASK memiliki ≥2 berkas di folder berbeda, membuat `scripts/task-manager.py` (`get_task_file`) mengembalikan berkas pertama sehingga audit selalu melaporkan mismatch:
   - `TASK-029` (phase8 advanced orchestration + phase8 complete — keduanya di `02_completed`)
   - `TASK-031` (vane ai search integration + archive hybrid vision)
   - `TASK-032` (structure audit + web scraping knowledge bridge)
   - `TASK-033` (multi talent expansion + finalization TODO)
   - `TASK-040` (ocr pipeline hardening + openhands service registry)
   - `TASK-107` (integrasi redis mcp [backlog] + antiban send queue [completed])
   - `TASK-109` (audit dashtu supd ii [active] + deaktivasi waha monitoring [completed])
   - `TASK-115` (modular foundation [active] + pendaftaran mcp custom [completed])
   - `TASK-116` (memforge native integration [completed] + perbaikan mcp unified stdout [completed])
   - `TASK-119` (improve mcp server quality + modular mcp hybrid migration)

2. **Reklasifikasi task stale.** Lima task di `04_backlog/` masih berstatus `BACKLOG`, namun laporan statusnya menunjukkan pekerjaan selesai/implementasi inti selesai:
   - `TASK-138` (patch sandbox path) — laporan: ✅ COMPLETED (22/22 test).
   - `TASK-140` (sanitasi FTS5 & hygiene) — laporan: ✅ COMPLETED (100/100 test).
   - `TASK-156` (SATRIA session persistence) — laporan: implementasi inti selesai, menunggu review/aktivasi.
   - `TASK-157` (MCP tool read_activity_log) — laporan: implementasi inti selesai, menunggu review/aktivasi.
   - `TASK-163` (tata kelola PDP & RBAC) — laporan: implementasi selesai.

## Dampak

- ❌ Audit `task-manager.py` menghasilkan ≥15 false-positive/nyata yang menutupi masalah lain.
- ❌ `get_task_file` dapat membaca berkas yang salah untuk `status`/`verify`.
- ❌ Klaim kelengkapan manifest tidak dapat diverifikasi.

## Acceptance Criteria

- [ ] **Skema renumerasi** ditetapkan untuk 10 ID duplikat (mis. pertahankan nomor lama untuk task yang lebih tua/`COMPLETED`, alokasikan nomor baru `TASK-178+` untuk duplikat), disetujui user sebelum eksekusi.
- [ ] Setiap duplikat direname (`git mv`/`mv`) + `**Status:**` & judul diselaraskan; tidak ada dua berkas bernomor sama di seluruh `tasks/`.
- [ ] Lima task stale direklasifikasi: `TASK-138` & `TASK-140` → `02_completed/` (status `COMPLETED`); `TASK-156`/`TASK-157`/`TASK-163` → status selaras realita (`ACTIVE` atau `COMPLETED`) + folder sesuai.
- [ ] `tasks/tasks_manifest.json` 100% sinkron dengan isi folder riil (tanpa entri duplikat/stale).
- [ ] `python3 scripts/task-manager.py audit` bersih (0 temuan), atau sisa temuan terdokumentasi dengan alasan.
- [ ] Bukti eksekusi (perintah + keluaran) ditulis di `tasks/05_status_reports/TASK-177-status.md`.

## Subtasks

- [ ] 177-A: Inventarisasi final 10 ID duplikat + usulan skema renumerasi.
- [ ] 177-B: [KONFIRMASI] Rename duplikat + selaraskan status/judul.
- [ ] 177-C: [KONFIRMASI] Reklasifikasi 5 task stale (pindah folder + ubah status).
- [ ] 177-D: [KONFIRMASI] Sinkronisasi penuh `tasks_manifest.json`.
- [ ] 177-E: Verifikasi `task-manager.py audit` bersih + tulis laporan.

## Dependensi

- Depends on: None
- Related: TASK-164 (epic fullstack — TASK-165/166 dkk berada di backlog), TASK-135 (lineage hardening)
- Blocks: Kepercayaan pada manifest & audit

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Referensi eksternal menunjuk nomor lama | Cari `grep -r "TASK-NNN"` sebelum rename; sisakan catatan alias di `03_archive` bila perlu |
| Rename masif memutus riwayat git | Gunakan `git mv` untuk berkas yang ter-track; berkas untracked pakai `mv` + catat |
| Salah menilai task "selesai" | Verifikasi bukti test pada laporan; bila ragu → status `ACTIVE` (bukan `COMPLETED`) |

## Catatan untuk Agent

- Manifest bersifat **read-only bagi agent non-supervisor**; perubahan manifest hanya oleh Supervisor Agent (`docs/00-meta/04-supervisor-agent-persona.md`).
- DILARANG menghapus berkas task — hanya pindah folder / arsip.
- Semua operasi pindah folder & tulis manifest **wajib konfirmasi user** lebih dulu.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-12 | BACKLOG | Supervisor Agent | Task dibuat dari audit tata kelola tasks/ (K4 batch) |
