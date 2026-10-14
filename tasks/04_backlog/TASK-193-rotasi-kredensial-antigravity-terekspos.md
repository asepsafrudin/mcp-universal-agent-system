# TASK-193: Rotasi Kredensial Terekspos dari Config Antigravity (RunPod/GitHub/Supabase/PG-Legacy)

**Dibuat:** 2026-10-14  
**Status:** BACKLOG  
**Priority:** HIGH  
**Assignee:** Pemilik Repo (manual) — perencanaan oleh Command Code Agent

---

## Deskripsi

Sanitasi config (TASK-191/TASK-192) hanya **menghapus/menyembunyikan** kredensial;
`.clinerules §6` & `docs/00-meta/04-project-conventions.md §Aturan Operasi Kredensial`
menyatakan kredensial yang bocor **WAJIB dirotasi**. Beberapa nilai asli tertangkap
plaintext di file config Antigravity (sebagian di luar repo), sehingga harus dianggap
**pernah terekspos**.

Task ini mencatat insiden + daftar kunci terdampak dan melacak rotasi (aksi manual
oleh pemilik di dashboard masing-masing). Merupakan residual lanjutan tema
TASK-136 (rotasi/purge kredensial) & TASK-188 (residual jujur).

> **Runbook + skrip verifikasi sudah disiapkan** (2026-10-14): lihat §Runbook Rotasi dan
> `scripts/check_credential_residue.py`. Eksekusi rotasi tetap menunggu pemilik.

## Acceptance Criteria

- [ ] Daftar kunci terdampak tercatat (nama kunci saja): `RUNPOD_API_KEY` (`rpa_…`), `GITHUB_PAT`/`github_pat_…`, token Supabase (`sbp_…`), Cloudflare `cfat_…` (residual TASK-136), `POSTGRES_PASSWORD` legacy (`…<redacted-stale-pw>`, sudah stale).
- [ ] Pemilik merotasi/revoke di dashboard masing-masing (RunPod, GitHub, Supabase, Cloudflare; PG sudah dirotasi via TASK-136).
- [ ] Sumber tunggal diperbarui di `config/env/.env.<domain>` (mode `600`) — **tanpa** mencetak nilai.
- [ ] Verifikasi pasca-rotasi: `python3 scripts/check_credential_residue.py` → exit `0` (bersih).
- [ ] Laporan insiden (nama kunci + masked preview saja) tercatat; baris residual di `## Log Perubahan` bila belum tuntas.

## Subtasks

- [ ] TASK-193-A: **Inventaris kunci terdampak** — jalankan `python3 scripts/check_env_health_v2.py` (masked), catat nama kunci + masked preview + PASS/FAIL.
- [ ] TASK-193-B: **Rotasi manual oleh pemilik** di dashboard tiap penyedia (lihat §Runbook).
- [ ] TASK-193-C: **Perbarui sumber tunggal** `config/env/.env.<domain>` (mode 600), hindari duplikasi kunci lintas file.
- [ ] TASK-193-D: **Verifikasi pasca-rotasi** (`python3 scripts/check_credential_residue.py` exit 0) + laporan insiden.

## Runbook Rotasi (manual, pemilik)

**Skrip verifikasi residu:** `python3 scripts/check_credential_residue.py`
(exit `0` = bersih; `--include-sanctioned` untuk positive-control store kanonik; `--json` untuk otomasi).
Default memindai `~/.gemini` + repo `config/`, mengecualikan direktori noise (brain/log/conversations/tmp)
dan store kanonik `config/env/.env.*`.

| Provider | Kunci (nama saja) | Sumber tunggal | Aksi di dashboard |
|----------|-------------------|----------------|-------------------|
| RunPod | `RUNPOD_API_KEY` (`rpa_…`) | `config/env/.env.cloud` | Revoke/reissue → update env |
| GitHub | `GITHUB_PAT` (`github_pat_…`, len 93) | `config/env/.env.integrations` | Regenerate token → update env |
| Supabase | `sbp_…` (token pat lama; file backup sudah dipurge) | `config/env` bila masih dipakai | Revoke di Supabase dashboard |
| Cloudflare | `cfat_…` (residual TASK-136) | `config/env/.env.cloud` | Rotasi di Cloudflare dashboard |
| Postgres | `POSTGRES_PASSWORD` legacy (`…<redacted-stale-pw>`) | sudah dirotasi (TASK-136) | tak perlu aksi |

**Langkah:**
1. Jalankan `python3 scripts/check_env_health_v2.py` (masked) → catat kunci PASS/FAIL.
2. Untuk tiap kunci di tabel: rotasi/revoke di dashboard penyedia terkait.
3. Update **satu** tempat saja: `config/env/.env.<domain>` (mode `600`); jangan duplikasi ke file/env lain.
4. Verifikasi: `python3 scripts/check_credential_residue.py` → harus exit `0`.
5. Catat hasil (nama kunci + masked preview) di status report; tandai `[PENDING USER]` bila belum tuntas.

## Dependensi

- Depends on: TASK-191
- Depends on: TASK-192
- Blocks: None

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Rotasi belum dilakukan → kredensial tetap valid & terekspos. | Task boleh ditutup `COMPLETED` dengan blok **Catatan Residual** menandai `[PENDING USER]` (pola TASK-136/188); rotasi tetap wajib. |
| Duplikasi kunci lintas file env (root `.env` meng-override) → nilai basi menang. | Satu kunci, satu tempat; verifikasi dengan `check_env_health_v2.py`. |
| Nilai rahasia bocor lagi ke laporan/transkrip. | Sebut nama kunci + masked preview saja; dilarang `cat`/`grep` mentah tanpa redaksi. |
| Rotasi memutus integrasi yang bergantung kunci lama. | Update store kanonik dulu, lalu verifikasi fungsional (mis. `check_credential_residue.py` + health terkait). |

## Catatan

- **Dilarang `sudo`**. **Jangan cetak nilai rahasia** ke stdout/log/commit/laporan.
- Inilah satu-satunya bagian dari rangkaian ini yang **tidak bisa** diselesaikan agen sendiri (butuh akses dashboard penyedia).
- Finding tambahan (di luar scope `~/.gemini`): `config/backups/cline-sync-20260819-193050/cline-cli.json` (gitignored) memuat token `ghp_…` lama — kandidat purge/rotasi.
- Referensi: `.clinerules` §6; `docs/00-meta/04-project-conventions.md`; TASK-136 `## Catatan Residual`.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-14 | BACKLOG | Command Code Agent | Task dibuat dari verifikasi audit config Antigravity; rotasi menunggu aksi pemilik. |
| 2026-10-14 | BACKLOG | Command Code Agent | **Persiapan**: runbook rotasi + `scripts/check_credential_residue.py` dibuat & diuji (default BERSIH exit 0; positive-control masked OK). Eksekusi rotasi tetap menunggu pemilik. |
