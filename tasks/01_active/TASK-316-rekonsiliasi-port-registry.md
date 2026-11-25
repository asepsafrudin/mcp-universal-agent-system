# TASK-316: Rekonsiliasi Audit Port Registry (Konflik & Port Tak Terdaftar)

**Dibuat:** 2026-11-25  
**Status:** BACKLOG  
**Priority:** MEDIUM  
**Assignee:** TBD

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

- [ ] Setiap entri yang dilaporkan audit diklasifikasikan: **terdaftar & benar**, **terdaftar tapi metadata usang**, **tak terdaftar tapi sah (sistem/OS)**, atau **tak terdaftar & harus didaftarkan/dimatikan**.
- [ ] `config/port-registry.json` diperbarui **hanya** untuk entri yang memang dimiliki proyek (tanpa mengarang pemilik).
- [ ] `python3 scripts/port_registry_audit.py` keluar `0`, atau sisa pengecualian terdokumentasi eksplisit beserta alasannya.
- [ ] Tidak ada port baru dibuka dan tidak ada layanan dihentikan tanpa persetujuan pemilik.
- [ ] `bash scripts/ops/mcp_health_check.sh` tidak lagi menampilkan `Port Registry - CONFLICTS...`.
- [ ] `make test` tetap lulus (manifest–registry konsisten).

## Subtasks

- [ ] 316-A: Ekspor hasil audit lengkap ke `storage/` (bukan ke direktori source).
- [ ] 316-B: Klasifikasi per entri dengan bukti `ss -ltnp` + pemilik proses.
- [ ] 316-C: Perbarui `config/port-registry.json` untuk entri milik proyek.
- [ ] 316-D: Dokumentasikan pengecualian sistem/OS yang sah pada registry atau catatan audit.
- [ ] 316-E: Verifikasi audit + health check + `make test`.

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
