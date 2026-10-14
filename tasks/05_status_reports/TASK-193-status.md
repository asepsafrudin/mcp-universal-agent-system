# TASK-193 Status

**Task:** [TASK-193: Rotasi Kredensial Terekspos dari Config Antigravity (RunPod/GitHub/Supabase/PG-Legacy)](../04_backlog/TASK-193-rotasi-kredensial-antigravity-terekspos.md)  
**Last Updated:** 2026-10-14 09:30  
**Updated By:** Command Code Agent

---

## Current Status: BACKLOG

Rotasi **menunggu aksi pemilik** (di luar jangkauan agen). Checklist/runbook + skrip
verifikasi sudah **disiapkan** agar eksekusi & verifikasinya cepat dan aman.

## Kesiapan (sudah beres)

- [x] **Runbook rotasi** ditulis di task file (§Runbook Rotasi) — tabel provider/kunci/sumber/aksi.
- [x] **Skrip verifikasi** `scripts/check_credential_residue.py` dibuat & diuji.
- [x] Positive-control: skrip mendeteksi store kanonik `config/env/.env.*` (masked) tanpa membocorkan nilai.
- [x] Verifikasi baseline: `~/.gemini` + repo `config/` (non-sanctioned) = **BERSIH** pasca TASK-192.

## Progress Checklist

- [ ] TASK-193-A: Inventaris kunci terdampak (`check_env_health_v2.py` masked).
- [ ] TASK-193-B: **Rotasi manual oleh pemilik** (RunPod/GitHub/Supabase/Cloudflare).
- [ ] TASK-193-C: Perbarui sumber tunggal `config/env/.env.<domain>` (600).
- [ ] TASK-193-D: Verifikasi pasca-rotasi + laporan insiden.

## Verification

| Aspek | Status | Detail |
|-------|--------|--------|
| Skrip verifikasi | ✅ | `check_credential_residue.py` — default BERSIH (exit 0); `--include-sanctioned` deteksi store (masked) |
| Residu non-sanctioned | ✅ | `~/.gemini` + repo `config/` = 0 (pasca TASK-192) |
| Rotasi kunci | ⏳ | **PENDING USER** — butuh dashboard provider |
| Store kanonik (600) | ✅ | `config/env/.env.*` memuat kunci aktif (masked), mode 600 |

## Blockers

- **PENDING USER**: akses dashboard RunPod/GitHub/Supabase/Cloudflare untuk revoke/reissue.

## Next Steps

1. Pemilik menjalankan §Runbook Rotasi (task file), mulai dari `check_env_health_v2.py`.
2. Verifikasi: `python3 scripts/check_credential_residue.py` → exit `0`.
3. Bila belum tuntas, tutup dengan **Catatan Residual `[PENDING USER]`** (pola TASK-136/188).
