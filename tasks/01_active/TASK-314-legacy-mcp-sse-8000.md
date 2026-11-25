# TASK-314: Pulihkan atau Pensiunkan Legacy MCP Server SSE `:8000`

**Dibuat:** 2026-11-25  
**Status:** BACKLOG  
**Priority:** HIGH  
**Assignee:** TBD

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

- [ ] Inventaris konsumen `:8000` (skrip, unit, template, dokumen, `core/mcp-unified/tools/**`) tercatat di tabel: pemilik, jenis pemakaian, jalur pengganti.
- [ ] Keputusan eksplisit dicatat: **restore** (dengan alasan + bukti konsumen masih aktif) atau **retire** (dengan rencana transisi).
- [ ] Jika restore: `bash scripts/ops/mcp_health_check.sh` menampilkan `✅ MCP Server SSE - running`, dan `curl -s http://localhost:8000/health` mengembalikan JSON valid.
- [ ] Jika retire: health check tidak lagi menandai `:8000` sebagai `ERROR` (diklasifikasikan sebagai retired/skip dengan alasan), dan tidak ada referensi aktif yang menunjuk endpoint tersebut.
- [ ] Tidak ada perubahan database, tidak menjalankan `sudo`, tidak membuka port baru.
- [ ] Roadmap `docs/09-proposals/21-...md` Fase 0/3 diperbarui dengan keputusan akhir.

## Subtasks

- [ ] 314-A: Inventaris konsumen dan klasifikasi (aktif / historis / mati).
- [ ] 314-B: Putuskan restore vs retire bersama pemilik layanan.
- [ ] 314-C: Terapkan keputusan (unit/port atau klasifikasi health check) + verifikasi.
- [ ] 314-D: Perbarui dokumentasi dan health check.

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
