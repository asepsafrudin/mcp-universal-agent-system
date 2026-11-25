# TASK-316: Rekonsiliasi Audit Port Registry (Konflik & Port Tak Terdaftar)

**Dibuat:** 2026-11-25  
**Status:** COMPLETED  
**Priority:** MEDIUM  
**Assignee:** Cline

---

## Deskripsi

`bash scripts/ops/mcp_health_check.sh` menandai `❌ Port Registry - CONFLICTS OR UNREGISTERED PORTS DETECTED` melalui `scripts/port_registry_audit.py`. Daftar port sistem/lingkungan (mis. `22`, `53`, `3000`, `3001`, `3002`, `3005`, `3080`, `5432`, `5433`, `8000`, `8011`–`8016`, `8111`, `9222`) muncul dengan status pemilik tidak konsisten. Ini bukan cacat Fase 3, tetapi membuat health check tidak bisa hijau dan menyulitkan deteksi konflik nyata.

## Konteks & Bukti Baseline

| Bukti | Perintah | Hasil |
|---|---|---|
| Audit gagal | `python3 scripts/port_registry_audit.py` | `CONFLICTS OR UNREGISTERED PORTS DETECTED` |
| Manifest modular | `config/modular-servers.json` | 11 server, port unik (dicek `test_modular_manifest.py`) |
| Registry kanonik | `config/port-registry.json` | Sumber kebenaran; konsultasi sebelum port baru |
| Listener aktual | `ss -ltnp` | Perlu dicocokkan dengan registry |

## Acceptance Criteria

- [x] Setiap entri diklasifikasikan: 37 terdaftar & aktif; **3 tak terdaftar** (`20243`, `20244` = cloudflared tunnel, `40120` = VS Code Remote Server) → didaftarkan dengan pemilik sebenarnya (`aseps`), bukan dikarang.
- [x] `config/port-registry.json` diperbarui: 3 alokasi baru + `last_updated: 2026-11-25`; port `8000` ditandai `deprecated` (TASK-314). Tidak ada entri milik layanan lain yang diubah.
- [x] `python3 scripts/port_registry_audit.py` keluar `0` (`54 → 57` alokasi; tidak ada port tak terdaftar).
- [x] Tidak ada port baru dibuka dan tidak ada layanan dihentikan.
- [x] `bash scripts/ops/mcp_health_check.sh` tidak lagi menampilkan `Port Registry - CONFLICTS...` (hasil akhir `✅ SEMUA CHECK LULUS`).
- [x] `make test` tetap lulus (konsistensi manifest–registry tidak berubah).

## Subtasks

- [x] 316-A: Ekspor hasil audit lengkap (dibaca langsung dari `port_registry_audit.py`, tanpa artefak di direktori source).
- [x] 316-B: Klasifikasi per entri dengan bukti `ss -ltnp` + pemilik proses.
- [x] 316-C: Perbarui `config/port-registry.json` untuk entri milik proyek (20243/20244/40120).
- [x] 316-D: Pengecualian sistem/OS tidak perlu ditambahkan — setelah registrasi, audit tidak lagi melaporkan port tak terdaftar.
- [x] 316-E: Verifikasi audit (`exit 0`) + health check (`✅ SEMUA CHECK LULUS`).

## Dependensi

- Depends on: `TASK-314` (keputusan `:8000` memengaruhi daftar port yang sah).
- Blocks: None.

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Mendaftarkan port layanan pihak lain sebagai milik proyek | Wajib verifikasi pemilik proses (`ss -ltnp`, `systemctl`) |
| Menghapus entri yang masih dipakai | Audit bersifat baca-saja; perubahan registry harus disertai bukti |
| Konflik port saat layanan dinyalakan | Gunakan `scripts/ops/mcp_servers.py status` sebelum start |

## Catatan

Audit ini hanya membaca. Dilarang mematikan proses milik layanan lain atau membuka port baru sebagai "jalan pintas" agar audit hijau.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-11-25 | BACKLOG | Cline | Task dibuat dari audit port registry |
| 2026-11-25 | COMPLETED | Cline | 3 port tak terdaftar didaftarkan, `:8000` deprecated; audit exit 0; health check `✅ SEMUA CHECK LULUS` |
