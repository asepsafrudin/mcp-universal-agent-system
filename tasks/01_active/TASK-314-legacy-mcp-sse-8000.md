# TASK-314: Pulihkan atau Pensiunkan Legacy MCP Server SSE `:8000`

**Dibuat:** 2026-11-25  
**Status:** IN_PROGRESS (sisa langkah `sudo` oleh manusia)  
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

**Sisa langkah manusia (butuh `sudo`, belum dijalankan agen):**

```bash
# Hentikan unit legacy yang masih crash-loop (status=200/CHDIR, >21.000 restart)
sudo systemctl stop mcp-unified.service
sudo systemctl disable mcp-unified.service
systemctl is-active mcp-unified.service      # harapan: inactive

# Hapus dependensi mati pada unit terpasang
sudo systemctl edit korespondensi-server.service   # hapus baris Wants=mcp-unified.service
sudo systemctl daemon-reload
```


## Subtasks

- [x] 314-A: Inventaris konsumen dan klasifikasi (aktif / historis / mati).
- [x] 314-B: Putuskan restore vs retire — **retire** (kode monolit sudah dihapus).
- [x] 314-C: Terapkan keputusan (registry `deprecated`, konsumen dimigrasikan, health check `RETIRED`).
- [x] 314-D: Perbarui dokumentasi (README, arsitektur, config-precedence, roadmap).
- [ ] 314-E: **Manusia** menjalankan `sudo systemctl stop/disable mcp-unified.service` + hapus `Wants=` pada unit terpasang.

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
