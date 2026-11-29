# TASK-340: Higiene Secret Lintas-Proyek (Baseline Pemindai Kredensial)

**Dibuat:** 2026-11-29
**Status:** OPEN — baseline ditetapkan; remediasi per temuan belum dikerjakan
**Priority:** HIGH
**Assignee:** manusia (rotasi kredensial) + agent (pembersihan source)
**Terkait:** TASK-302, `.clinerules` §2.6, `config/secret-scan-baseline.json`,
`scripts/ops/scan_secrets.py`, `storage/reports/sikerja-secret-exposure-manifest-2026-11-29.md`

---

## 1. Latar

Fase 1 modul laporan SIKERJA menambahkan pemindai kredensial hardcoded ke
`make lint` (`scripts/ops/scan_secrets.py`). Pemindaian pertama pada seluruh
berkas terlacak Git menemukan **9 klaster utang keamanan** di luar modul SIKERJA.
Semuanya dicatat di `config/secret-scan-baseline.json` agar gate tetap hijau,
tetapi **tidak boleh dibiarkan**:

- Temuan **baru** langsung memblokir `make lint` (fail-closed).
- Entri baseline hanya boleh dihapus setelah kredensial dirotasi **dan** literal
  dihapus dari source.

---

## 2. Daftar Temuan

| # | Berkas | Aturan | Nama | Severity | Tindakan |
|---|--------|--------|------|----------|----------|
| 1 | `workspace/korespondensi-server/start_puu_tunnel.sh:14` | SECRET_LITERAL | TUNNEL_TOKEN | CRITICAL | Rotasi token di dashboard Cloudflare, lalu baca dari `config/env/.env.cloud` |
| 2 | `workspace/korespondensi-server/src/database.py:15` | ENV_FALLBACK | PG_PASSWORD | HIGH | Hapus default, fail-closed bila env kosong |
| 3 | `workspace/korespondensi-server/src/routers/webhook.py:17` | ENV_FALLBACK | WEBHOOK_SECRET | HIGH | Hapus default, wajibkan secret dari env |
| 4 | `scripts/export_and_send_satria.py:27` | SECRET_LITERAL | WEBHOOK_SECRET | HIGH | Pindahkan ke env loader |
| 5 | `scripts/enrich_dim_citations.py:129` | ENV_FALLBACK | POSTGRES_PASSWORD | MEDIUM | Hapus default `postgres` |
| 6 | `scripts/ingest_dim_to_postgres.py:17` | ENV_FALLBACK | POSTGRES_PASSWORD | MEDIUM | Hapus default `postgres` |
| 7 | `scripts/sync_exact_gdrive_links_from_master_index.py:137` | ENV_FALLBACK | POSTGRES_PASSWORD | MEDIUM | Hapus default |
| 8 | `services/telegram-bot/tests/conftest.py:16` | ENV_FALLBACK | TEST_TELEGRAM_BOT_TOKEN | LOW | Ganti fixture dengan string dummy non-token |
| 9 | `services/telegram-bot/tests/test_config.py:53,64` | ENV_FALLBACK | BOT_TOKEN | LOW | Ganti fixture dengan string dummy |

---

## 3. Acceptance Criteria

- [ ] Kredensial #1 dirotasi (bukti: token lama ditolak Cloudflare) dan dibaca dari env.
- [ ] Tidak ada lagi literal kredensial pada 9 temuan di atas.
- [ ] `config/secret-scan-baseline.json` menyusut menjadi `"entries": []`.
- [ ] `make secret-scan` tetap exit 0 dengan baseline kosong (mode `--no-baseline` juga 0).

---

## 3a. Pengingat Tertunda (atas permintaan pengguna, 2026-11-29)

Dua rotasi kredensial **sengaja ditunda** dan hanya dicatat sebagai pengingat.
Tidak ada pekerjaan otomatis yang menunggu; cukup dijadwalkan manual.

| # | Item | Status | Pemilik | Catatan |
|---|------|--------|---------|---------|
| R-1 | Rotasi password SSO SIKERJA (`SIKERJA_USER_ASEP`) | ⏸️ DITUNDA | manusia | Literal sudah dihapus dari kode & dokumentasi, tetapi nilai lama masih ada di riwayat Git `757e2b4`. Wajib rotasi sebelum dianggap tuntas. |
| R-2 | Rotasi token Cloudflare tunnel (`TUNNEL_TOKEN`) | ⏸️ DITUNDA | manusia | Token JWT tertanam di `workspace/korespondensi-server/start_puu_tunnel.sh:14`. Rotasi di dashboard Cloudflare, lalu pindahkan ke `config/env/.env.cloud`. |

**Cara mengaktifkan kembali:** buka kembali task ini, kerjakan R-1/R-2, lalu hapus
entri terkait dari `config/secret-scan-baseline.json` dan jalankan
`make secret-scan --no-baseline` (harus 0 temuan).

---

## 4. Catatan

Riwayat Git masih memuat kredensial SIKERJA pada commit `757e2b4`. Penulisan
ulang riwayat **tidak** dilakukan otomatis (operasi destruktif); rotasi
kredensial adalah mitigasi utamanya. Bila pembersihan riwayat diperlukan,
rencanakan terpisah bersama pemilik repo.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-11-29 | OPEN | Cline | Task dibuat dari hasil pemindaian Fase 1 modul SIKERJA; baseline 9 entri ditetapkan |
