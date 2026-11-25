# TASK-314: Pulihkan atau Pensiunkan Legacy MCP Server SSE `:8000`

**Dibuat:** 2026-11-25  
**Status:** COMPLETED  
**Priority:** HIGH  
**Assignee:** Cline

---

## Deskripsi

`bash scripts/ops/mcp_health_check.sh` melaporkan `[3/12] ❌ MCP Server SSE - TIDAK BERJALAN`, padahal unit `mcp-unified.service` berada pada `auto-restart`. Port `:8000` tidak merespons. Roadmap Fase 0 menetapkan kebijakan `retire_after_migration`: jalur legacy tidak boleh dimatikan/dihapus sebelum konsumen tersisa diinventarisasi dan diverifikasi.

Tugas ini menutup ambiguitas tersebut: **pulihkan** layanan bila masih ada konsumen, atau **pensiunkan** beserta pembaruan health check dan dokumentasi konsumen.

## Konteks & Bukti Baseline

| Bukti | Perintah | Hasil |
|---|---|---|
| Health check gagal pada SSE | `bash scripts/ops/mcp_health_check.sh` | `❌ MCP Server SSE - TIDAK BERJALAN` |
| Tidak ada listener | `ss -ltnp \| grep ':8000'` | (kosong) |
| Unit ada | `systemctl status mcp-unified.service` | (isi sesuai kondisi aktual) |
| Referensi legacy | `grep -rn ':8000' --include=*.md --include=*.json --include=*.sh .` | Perlu inventaris |

## Acceptance Criteria

- [x] Inventaris konsumen `:8000` selesai: `.kimi-code/mcp.json`/`.mcp.json.full` (disabled), `scripts/ops/run_mcp_unified_stdio.py`, unit `whatsapp-briefing.service` & `mcp-reembed.service`, unit terpasang `korespondensi-server.service`, skill legacy `sse_handshake.py`.
- [x] Keputusan dicatat: **retire** — kode `core/mcp-unified/` sudah tidak ada sehingga restore tidak mungkin; profil modular kanonik menggantikannya.
- [x] (Retire) Port `:8000` ditandai `deprecated: true` pada `config/port-registry.json`; health check melaporkan `ℹ️ RETIRED`, bukan `ERROR` (`mcp_health_check.sh` exit `0`).
- [x] Konsumen runtime dimigrasikan: `.kimi-code/mcp.json` kini mencerminkan `.mcp.json` (13 server modular), entri SSE `:8000` dihapus dari `.kimi-code/mcp.json.full`, shim `run_mcp_unified_stdio.py` meneruskan ke `servers.stdio_runner`, `PYTHONPATH`/`Wants` monolit dihapus dari unit repo.
- [x] Tidak ada perubahan database, tidak ada `sudo` dari agen, tidak ada port baru dibuka.
- [x] `README.md`, `docs/02-architecture/01-system-overview.md`, `docs/03-development/02-config-precedence.md`, dan roadmap Fase 0 diperbarui.

**Bukti penutupan (dijalankan manusia dengan `sudo`):**

- Unit legacy dihentikan dan di-disable: `is-active=inactive`, `is-enabled=disabled`, `NRestarts=0`, `Result=success` (crash-loop `status=200/CHDIR` berhenti).
- `korespondensi-server.service` diedit penuh (`systemctl edit --full`): `Wants=` kosong dan `After=network.target` (tanpa `mcp-unified`); layanan tetap `active`.
  - Catatan penting: drop-in `override.conf` dengan `Wants=`/`After=` kosong **tidak** me-reset dependency pada systemd 255 (diuji empiris dengan unit user sekali-pakai), sehingga edit penuh adalah jalur yang benar.


## Subtasks

- [x] 314-A: Inventaris konsumen dan klasifikasi (aktif / historis / mati).
- [x] 314-B: Putuskan restore vs retire — **retire** (kode monolit sudah dihapus).
- [x] 314-C: Terapkan keputusan (registry `deprecated`, konsumen dimigrasikan, health check `RETIRED`).
- [x] 314-D: Perbarui dokumentasi (README, arsitektur, config-precedence, roadmap).
- [x] 314-E: **Manusia** menjalankan `sudo systemctl stop/disable mcp-unified.service` + menghapus `Wants=mcp-unified` pada unit terpasang.
- [x] 314-F: Verifikasi penutupan — `mcp-unified` `inactive`/`disabled`/`NRestarts=0`; `korespondensi-server` `Wants=` kosong, `After=….mount basic.target system.slice network.target sysinit.target`, tetap `active`.

**Sisa pembersihan unit terpasang (opsional, butuh `sudo`):**

| Unit (`/etc/systemd/system/`) | Kondisi | Tindakan |
|---|---|---|
| `whatsapp-briefing.service` | inactive/disabled; masih `Wants`/`After`/`PYTHONPATH` monolit | repo sudah diperbaiki → `sudo cp /home/aseps/MCP/infrastructure/systemd/whatsapp-briefing.service /etc/systemd/system/` |
| `mcp-reembed.service` + `.timer` | ✅ **selesai** — timer `disabled`/`inactive`, tidak ada jadwal berikutnya (`list-timers` bersih). Job memang mustahil sukses karena fungsinya sudah tidak ada | (opsional) `sudo systemctl reset-failed mcp-reembed.service` untuk membersihkan status `failed` historis |
| `mcp-telegram-bot.service` | inactive/disabled; seluruh `ExecStart`/`WorkingDirectory` menunjuk kode monolit yang dihapus | arsipkan/hapus berkas unit + `sudo systemctl daemon-reload` |
| `extractor-scheduler.service` | inactive/disabled; `PYTHONPATH=/home/aseps/MCP/mcp-unified/...` (path tidak ada) | perbaiki/arsipkan unit |

`sudo systemctl daemon-reload` setelah perubahan berkas unit.


## Dependensi

- Depends on: keputusan pemilik layanan (manusia).
- Blocks: `TASK-316` (port registry) bila keputusan retire mengubah daftar port aktif.

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Mematikan jalur yang masih dipakai agen/klien | Inventaris 314-A wajib selesai sebelum perubahan unit |
| Health check tetap merah karena item legacy | Klasifikasikan dengan alasan eksplisit; jangan sekadar menghapus cek |
| Port bentrok saat restore | Konsultasi `config/port-registry.json` sebelum start |

## Catatan

Dilarang `sudo` dari agen. Jika restore memerlukan unit system, siapkan perintah untuk dijalankan manusia dan catat hasilnya di log perubahan.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-11-25 | BACKLOG | Cline | Task dibuat dari temuan health check Fase 3 |
| 2026-11-25 | IN_PROGRESS | Cline | Retire diterapkan: registry `deprecated`, konsumen dimigrasikan, health check `RETIRED`, `mcp_health_check.sh` exit 0. Sisa: `sudo` stop/disable unit + `Wants` korespondensi. |
| 2026-11-25 | COMPLETED | Manusia + Cline | Unit `mcp-unified` stop/disable (`NRestarts=0`), `korespondensi-server` bersih dari dependency legacy dan tetap active. `mcp-reembed.timer` di-disable (kegagalan harian 04:00 berhenti). Sisa opsional: 3 unit terpasang lain (whatsapp-briefing, mcp-telegram-bot, extractor-scheduler). |
