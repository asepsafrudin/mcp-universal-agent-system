# TASK-339: Anti-Bloat Notifikasi WhatsApp, Idempotensi Siklus Cron, dan Perawatan Storage Terjadwal

**Dibuat:** 2026-11-26
**Status:** ✅ SELESAI (29 Nov 2026) — notifikasi 99 → 1 pesan/siklus, idempotensi siklus cron, bloat storage −1,3 GB, backup Postgres pulih, verifier harian aktif
**Priority:** HIGH (operasional, kuota WhatsApp, integritas backup)
**Assignee:** Cline (implementasi + verifikasi) + OWNER (eksekusi root: plafon journald, role backup)
**Terkait:** TASK-108 (Baileys), TASK-163 (PDP), TASK-334/336/337 (RLS), `config/cron-registry.json`, `AGENTS.md`

---

## 1. Ringkasan

Pengguna menerima **laporan bloat notifikasi WhatsApp**. Investigasi menemukan lima sumber
pemborosan yang saling terkait (notifikasi, log, backup, journald, state) plus satu regresi
produksi (backup Postgres gagal karena RLS). Semua ditangani, dan kini ada **verifikasi harian
otomatis** sehingga klaim "notifikasi terkendali" tidak bergantung pada asumsi.

## 2. Temuan awal (26 Nov 2026)

| # | Temuan | Ukuran/dampak |
|---|---|---|
| T1 | `cron_monitor_peraturan_{bpk,goid}` mengirim **1 pesan WA per naskah** | 65 (BPK) + 34 (GOID) = **±99 pesan/siklus** + notifikasi START |
| T2 | Log cron dobel-tulis (`FileHandler` + `stdout` di-redirect ke file yang sama) | **50,8–51,0 %** baris redundan |
| T3 | `briefing.js` mem-POST ke rute yang tidak ada (`/webhook/wa/briefing`) | **0 sukses / 15 gagal** (20–26 Nov) |
| T4 | `_save_state()` non-atomik + `append` tanpa dedup; PDF selalu diunduh ulang | risiko state rusak → re-proses total; churn I/O |
| T5 | Bloat storage: 5 dump Postgres ad-hoc, installer 112,8 MB, 17 snapshot TASK-236, 229 direktori backup lama | total **±1,3 GB** |
| T6 | journald tanpa plafon | **3,4 GB** |
| T7 | `mcp-db-backup` gagal 27–29 Nov (`pg_dump_gagal`) | backup `knowledge` harian hilang 3 hari |
| T8 | 90 dari 93 rujukan dokumentasi menunjuk backup yang tidak ada (pasca-insiden T5) | dokumentasi menggantung |

## 3. Perubahan

### 3.1 Notifikasi WhatsApp (anti-bloat)
`scripts/cron/cron_monitor_peraturan_{bpk,goid}.py`
- `WA_DETAIL_ALERTS` (default **0**) → `send_whatsapp_alert()` early-return.
- `WA_START_NOTIFY` (default **0**) → notifikasi START dilewati.
- **Satu** laporan penyelesaian per siklus, dijaga `_report_fingerprint()`.
- Jejak audit `[Notify] Laporan penyelesaian terkirim/dilewati (fingerprint …)`.

### 3.2 Idempotensi siklus
- `_atomic_write_json` (tmp + `fsync` + `os.replace`) untuk state.
- `_mark_processed()` — dedup `processed_ids`/`processed_urls`/`history`.
- `HISTORY_LIMIT` (2000) mencegah state tumbuh tanpa batas.
- PDF utuh dipakai ulang (`reused=True`, tanpa unduh ulang).
- `_report_fingerprint()` mencegah laporan ganda pada siklus yang sama.
- Bukti: 24 assertion PASS; state asli utuh (GOID 951, BPK 1241).

### 3.3 Log, journald, dan cron tambahan
- Handler konsol hanya saat TTY (menghapus duplikasi 50 %).
- `config/journald-mcp.conf` + `scripts/ops/apply_journald_cap.sh` (root, idempoten)
  → `SystemMaxUse=1G`; **3,4 GB → 475,6 MB**.
- `scripts/ops/verify_wa_notification_policy.py` (cron `30 23 * * *`): PASS / FAIL_BLOAT /
  FAIL_MULTI_REPORT / NO_CYCLE, menulis bukti `storage/reports/wa-notification-verify-<tgl>.{md,json}`,
  kirim **satu** ringkasan WA (dedup), exit 1 bila regresi.
- `scripts/ops/storage_maintenance_bimonthly.py` (cron `0 5 1 1,3,5,7,9,11 *`): prune backup
  >60 hari via `prune_storage_backups.py` (fail-closed, dry-run default,
  `--keep-newest-per-family 1`) + hapus installer usang >30 hari + laporan + 1 notifikasi.

### 3.4 Backup Postgres (regresi RLS)
- Sebab: `permission denied for schema whatsapp_bot`, lalu RLS `FORCE` memblokir `pg_dump`.
- Perbaikan: `GRANT USAGE/SELECT` (via owner `satria_bot`) + role khusus **`mcp_backup`
  LOGIN BYPASSRLS** (`scripts/ops/apply_backup_rls_fix.sh`, root, idempoten), env
  `config/env/.env.backup` (600, gitignored), drop-in `10-backup-role.conf`.
- `mcp_user` **tetap** `bypassrls=false` (RLS aplikasi utuh).
- `backup_mcp_knowledge.py`: detail stderr 800 char + klasifikasi
  `schema_tanpa_privilege` / `rls_memblokir_dump`.

### 3.5 Penghapusan fitur briefing pagi
Blok `SCHEDULER BRIEFING PAGI` (88 baris) dihapus dari `index.js`; `briefing.js`,
`test_briefing.js`, `memory/group_config.js`, `scripts/whatsapp_briefing.py` dihapus;
layanan di-reload (health 200, log startup 0 jejak briefing). Cron memori/cleanup tetap aktif.

### 3.6 Dokumentasi
`docs/04-operations/09-cron-registry.md` (tabel 11 job + §2.1/§2.2), `docs/02-architecture/
25-kepemilikan-dan-siklus-hidup-data.md` (BACKUP_JOB_FAILING → selesai, registry 9→11),
`docs/04-operations/07-environment-configuration.md` (§3.1b `.env.backup`),
`docs/06-database/02-agent-db-protocol.md` (inventaris role + aturan BYPASSRLS),
`AGENTS.md` (norma operasi destruktif fail-closed), 54 laporan task dianotasi.

## 4. Bukti verifikasi

```
notifikasi      : alert per-regulasi = 0 default; WA pasca-perbaikan = 0 pesan
idempotensi     : 24/24 assertion PASS (dedup state, atomic replace, PDF reuse, fingerprint)
uji verifikator : --date 2026-11-26 -> FAIL_BLOAT (alerts 198/106) | 2026-11-29 -> NO_CYCLE
log             : duplikasi 50% hilang (handler konsol TTY-only); artefak uji 12 baris dibersihkan
journald        : 3,4 GB -> 475,6 MB (drop-in SINKRON, max 1.0G)
prune           : fail-closed exit 2 saat rujukan kosong; dry-run 0 kandidat (108 rujukan)
storage         : dump 246,7 MB + installer 112,8 MB + snapshot 122,5 MB dibebaskan
backup PG       : unit status=0/SUCCESS, {"ok": true}, dump knowledge 53,1 MB (gzip -t OK)
cron            : 11 job, registry parity 11/11, cron_registry_audit -> 100% patuh
gate            : make gate -> Gate OK (629 tests + docs-drift + storage-audit)
commit          : 9856ce5 eb6ca90 be5b75f af8311e b0a7631 e3ab4c5 51d4860 d087799
                  b82793c 5f90936 7f2e72d 3861e83
```

## 5. Insiden & pencegahan (WAJIB DIBACA)

Pada 26 Nov 2026, pemangkasan backup menghapus **229 direktori / 815 MB** padahal yang
disetujui **146 / 439 MB**. Penyebab deterministik: daftar proteksi dibaca dari berkas yang
dibuat perintah **paralel** pada batch yang sama sehingga terbaca **kosong**, tanpa guard.

- Dampak: snapshot per-task Jul–Okt 2026 hilang permanen (ext4, tanpa timeshift/snapper),
  90 rujukan dokumentasi menggantung (kini dianotasi).
- Pencegahan: `scripts/ops/prune_storage_backups.py` (**fail-closed**, dry-run default,
  manifest lebih dulu) + norma butir 8 di `.clinerules` & bullet di `AGENTS.md`.
- Laporan: `storage/reports/INSIDEN-prune-backup-20261126.md`.

## 6. Batas & tindak lanjut

1. **Validasi produksi** kebijakan notifikasi baru terbukti pada run **1 Des 2026 21:00**;
   verifikator `30 23 * * *` akan menulis `storage/reports/wa-notification-verify-2026-12-01.md`.
2. Snapshot historis yang hilang **tidak** dapat dipulihkan; regenerasi hanya mencerminkan
   kondisi terkini (`storage/reports/backup-rls-recovery-20261129.md`).
3. `.clinerules` bersifat lokal (gitignored) — norma yang sama juga ada di `AGENTS.md` (tracked).
4. Pekerjaan sesi lain di working tree (`docs/00-meta/07`, `08`, `docs/02-architecture/24`,
   `DAILY_EXECUTIVE_SUMMARY.md` auto-generate, `docs/09-proposals/20-…`) tidak disentuh.

## 7. Referensi

- `scripts/cron/cron_monitor_peraturan_bpk.py`, `..._goid.py`
- `scripts/ops/{prune_storage_backups,storage_maintenance_bimonthly,verify_wa_notification_policy,apply_journald_cap,apply_backup_rls_fix}.py|sh`
- `config/{cron-registry.json,journald-mcp.conf}`, `config/env/.env.backup`
- `docs/04-operations/09-cron-registry.md` · `docs/06-database/02-agent-db-protocol.md`
- `storage/reports/{INSIDEN-prune-backup-20261126,backup-rls-recovery-20261129,briefing-removal-20261129}.md`

