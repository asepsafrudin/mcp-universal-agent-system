# TASK-333: Rencana Implementasi RBAC & Isolasi LTM Satria (WhatsApp + LibreChat)

**Dibuat:** 2026-11-26
**Status:** ACTIVE
**Priority:** HIGH
**Assignee:** Cline (kode & verifikasi) + OWNER (kredensial/restart) + DBA (hak & konfigurasi PostgreSQL)
**Terkait:** `docs/09-proposals/22-rencana-implementasi-rbac-dan-ltm-satria.md` (rencana induk), `docs/09-proposals/19-arsitektur-rbac-lintas-kanal-wa-librechat-srikandi-resilience.md` (blueprint), `docs/09-proposals/18-librechat-gemini-ux-audit-dan-rencana-implementasi.md`, TASK-318 (postur PostgreSQL), TASK-324 (namespace legacy)

---

## Deskripsi

Menindaklanjuti audit RBAC & akses LTM database (26 November 2026) yang menemukan: kebocoran memori lintas-pengguna pada Satria Bot WhatsApp, `mcp-office`/`mcp-ula` terekspos ke seluruh akun LibreChat, otorisasi ULA fail-open, fragmentasi 3 konvensi namespace LTM, dan `db_select` yang membuka kolom PII.

Task ini mengeksekusi 31 langkah dalam 4 fase sebagaimana dokumen rencana induk. **Setiap langkah hanya boleh ditandai selesai bila perintah verifikasi dan ambang lulusnya terbukti** (bukti disimpan di `storage/reports/rbac-ltm/`).

## Acceptance Criteria

- [ ] Gerbang G0 lulus 6/6: `:5432` hanya loopback, token server memori aktif (POST tanpa token = 401), registrasi tertutup, 0 server internal global, secret webhook ≠ admin, snapshot baseline tercatat.
- [ ] Gerbang G1 lulus: ULA fail-closed 6/6 kasus, capability per tool, `PUBLIC_RETAIL` 403 pada 3 alat office internal, spoof identitas 403, 0 endpoint gateway tanpa auth, 0 CORS wildcard, admin hanya `SUPERADMIN`, tanpa email = FREE, tanpa tenant = 400.
- [ ] Gerbang G2 lulus: 0 kebocoran pada 6 skenario isolasi, 1 konvensi namespace (`puu:satria:memory`), 0 baris `default`/`bot:satria:memory`, cakupan tool ≥ 95 %, otorisasi namespace 4/4, 0 JID mentah pada log baru, health LTM jujur.
- [ ] Gerbang G3 lulus: RLS 6/6 tabel sensitif, 7/7 kolom PII ditolak `db_select`, 3 role DB dengan grant minimum, audit log aktif, `make gate` exit 0 dengan pertambahan ≥ 37 test, runbook tersedia.
- [ ] `make tasks-check` dan `make gate` exit 0; `git status -sb` bersih; commit atomik per langkah.
- [ ] Tidak ada `sudo` dari agen; tidak ada penghapusan data tanpa backup terverifikasi.

## Subtasks

- [ ] TASK-333-A: Fase 0 — Containment (S0-1…S0-6) + gerbang G0
- [ ] TASK-333-B: Fase 1a — ULA & office (S1-1…S1-3)
- [ ] TASK-333-C: Fase 1b — Identitas & tier satria-mcp (S1-4, S1-9…S1-11)
- [ ] TASK-333-D: Fase 1c — Gateway WhatsApp & LibreChat (S1-5…S1-8, S1-12) + gerbang G1
- [ ] TASK-333-E: Fase 2a — Resolver namespace, migrasi data, filter isolasi (S2-1…S2-3)
- [ ] TASK-333-F: Fase 2b — Otorisasi namespace, redaksi PII, health (S2-4…S2-7) + gerbang G2
- [ ] TASK-333-G: Fase 3a — RLS, role DB, denylist PII, audit (S3-1…S3-4)
- [ ] TASK-333-H: Fase 3b — Gate regresi, 6 kelompok test baru, runbook (S3-5, S3-6) + gerbang G3

## Dependensi

- Depends on: TASK-318 (backup PostgreSQL terverifikasi sebagai prasyarat rollback data)
- Blocks: improvisasi fitur Satria WhatsApp & LibreChat (tidak ada fitur baru sebelum G1 lulus)

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| RLS memutus kueri aplikasi | `SET LOCAL app.namespace` di semua jalur koneksi; uji DB salinan; rollback `DISABLE ROW LEVEL SECURITY` |
| Migrasi namespace kehilangan baris | `--dry-run` wajib, backup S0-6, idempoten, verifikasi total baris sebelum = sesudah |
| Rotasi token memutus klien | jendela dual-token 24 jam; restart berurutan; monitor 401 |
| Perubahan `listen_addresses` memutus layanan | maintenance terjadwal; `pg_isready` + koneksi aplikasi diverifikasi |
| Perluasan gate flaky/lambat | pisahkan target `test-extended`; perbaiki flake sebelum masuk `gate` |
| LibreChat tidak punya ACL per-user | gate di sisi MCP (entitlement + capability), bukan UI |

## Catatan

- Rencana induk memuat perintah verifikasi, ambang lulus, rollback, PIC, dan estimasi per langkah: [`docs/09-proposals/22-rencana-implementasi-rbac-dan-ltm-satria.md`](../../docs/09-proposals/22-rencana-implementasi-rbac-dan-ltm-satria.md).
- Baseline metrik (M1–M12) diukur 26 November 2026; setiap gerbang wajib menjalankan ulang `scripts/ops/rbac_ltm_metrics.py` (dibuat pada S0-6).
- Perubahan hak/parameter PostgreSQL dikerjakan `OWNER`/`DBA`; agen hanya memverifikasi dan mencatat bukti.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-11-26 | ACTIVE | Cline | Task dibuat dari audit RBAC & LTM; Fase 0 siap dijalankan, menunggu eksekusi OWNER/DBA untuk S0-1/S0-3 |
