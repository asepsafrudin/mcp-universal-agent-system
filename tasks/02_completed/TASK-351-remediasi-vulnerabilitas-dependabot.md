# TASK-351: Remediasi Kerentanan Dependabot (Repo Privat, Tanpa Biaya)

**Dibuat:** 2026-12-08
**Status:** SELESAI 2026-12-08 — **alert Dependabot 90 → 0** (`fixed: 90`, `open: 0`, `auto_dismissed: 0`, `dismissed: 0`) setelah PR #2 di-merge (fast-forward `main` = `d0684f68`)
**Priority:** HIGH (3 kritis, 35 tinggi) — namun tidak memblokir merge
**Terkait:** TASK-350 (pengaman mode privat), TASK-347 (lingkup CI), `requirements-ci.txt`

---

## 1. Latar

Saat mengeraskan repositori (TASK-350, Opsi C) Dependabot **vulnerability alerts**
diaktifkan (gratis, tanpa GitHub Pro):

```
PUT /repos/asepsafrudin/mcp-universal-agent-system/vulnerability-alerts  → HTTP 204
```

Begitu aktif, GitHub melaporkan pada branch `main`:

> **90 vulnerabilities** — 3 critical · 35 high · 47 moderate · 5 low

Angka ini **belum ditriase**: bisa jadi sebagian berasal dari manifest yang tidak
dipakai produksi (mis. dependensi `workspace/*` eksperimental) dan sebagian nyata
pada jalur yang berjalan (server MCP, runner CI).

### Hasil triase (2026-12-08) — SELESAI

Metode: `gh api .../dependabot/alerts?state=open&severity={critical,high}` +
verifikasi silang `npm audit --json` + klasifikasi terhadap manifest Tier-1.
Laporan penuh: `storage/reports/triage-dependabot-20261208.md`.

| Manifest | Kelas | DD (crit/high) | `npm audit` | Prioritas |
|---|---|---|---|---|
| `workspace/korespondensi-server/frontend/package-lock.json` | **PRODUKSI** (`port-registry`: `korespondensi-frontend`) | 19 (1/18) | 12 (1 crit, 8 high) | **P1 — wajib** |
| ~~`services/redis-mcp/package-lock.json`~~ | **DIHAPUS 2026-12-08 (B2)** — tidak terdaftar di `modular-servers.json`; tak dirujuk deployment | 17 (2/15) — total 51 semua severity | 10 (2 crit, 5 high) | ✅ selesai |
| ~~`sql-server/package-lock.json`~~ | **DIHAPUS 2026-12-08 (B2)** — legacy; SDK `0.6.0` | 2 (0/2) — total 3 semua severity | 2 high | ✅ selesai |

Fakta kunci:

- **Nol** alert critical/high pada manifest **Python** (`requirements*.txt`, `pyproject.toml`).
- Critical produksi: **`proxy-addr` < 2.0.8** (CVSS **9.1**, IP spoofing via IPv4-mapped
  IPv6 trust subnet) — transitif `express`; relevan karena frontend dilayani via proxy.
- Critical lainnya: `cross-spawn` < 7.1.0 (command injection, **Windows-only**) di `redis-mcp`.
- High produksi yang **non-breaking**: `axios`→1.20.0, `follow-redirects`→1.16.2,
  `react-router`→7.18.5, `vite`→6.4.4, `ws`→8.23.0, `body-parser`→1.20.9,
  `source-map-js`→1.2.2. Satu **semver-major**: `pdfjs-dist` 5.6.x → 6.2.108.

## 2. Yang TIDAK boleh dilakukan

- Jangan menaikkan versi massal tanpa menjalankan `make gate` (risiko regresi besar).
- Jangan menonaktifkan alerts agar laporan "bersih" — itu menyembunyikan risiko.
- Jangan menyalin token/DSN ke tempat baru saat memperbaiki konfigurasi.

## 3. Langkah kerja (usulan)

1. **[SELESAI 2026-12-08] Triase** (read-only):
   ```bash
   gh api --paginate "repos/<owner>/<repo>/dependabot/alerts?state=open&severity=critical&per_page=100"
   gh api --paginate "repos/<owner>/<repo>/dependabot/alerts?state=open&severity=high&per_page=100"
   ```
   Verifikasi silang: `npm audit --json` pada tiap direktori manifest.
2. **[SELESAI 2026-12-08] Pisahkan** manifest produksi vs eksperimental memakai
   manifest Tier-1 (`config/modular-servers.json`, `config/port-registry.json`) +
   penelusuran rujukan deployment. Hasil: 1 produksi (frontend), 2 tak terpakai
   (`redis-mcp`, `sql-server`), 0 pada Python.
3. **Perbaiki bertahap** per manifest, satu commit per kelompok; setiap langkah
   diakhiri `make gate` (dan `make test-ci` bila menyentuh dependensi CI).
4. Perbarui `requirements-ci.txt` hanya bila parity dibutuhkan
   (`make requirements-check` menjadi gerbangnya).
5. Catat pengecualian yang disengaja (mis. dependensi dev yang tidak dapat naik)
   beserta alasan + tanggal tinjau ulang.

### Batch yang diusulkan (belum dieksekusi)

| Batch | Cakupan | Isi | Gerbang |
|---|---|---|---|
| **B1** | frontend **produksi** (P1) | **[SELESAI 2026-12-08]** `npm audit fix` (non-breaking) lalu **B1b**: hapus dua dependensi mati (`pdfjs-dist`, `express` + `@types/express`) → **`npm audit` = 0 kerentanan** (dari 12) | `npm run build` **exit 0** · `tsc --noEmit` **exit 0** · `make gate` **Gate OK** |
| **B2** | `redis-mcp` + `sql-server` (P3) | **[SELESAI 2026-12-08 — opsi (a) hapus+arsip]** Arsip `git archive` → verifikasi entri non-kosong (4 & 9) + `sha256sum -c` → `git rm -r` + `rm -rf` sisa (`node_modules/`, `build/`) → bersihkan rujukan (`pyrightconfig.json`, `docs/00-meta/agents-behavior-tests.md`, `docs/03-development/backlogs/todo-sql-mcp.md`, `config/local/blackbox_mcp_settings.json`, `scratch/`) → TASK-107 diarsipkan (DIBATALKAN). Arsip: `storage/archive/legacy_mcp_unused_20261208/` → **−54 alert (90 → 36)** | `make gate` **exit 0** |
| **B3** | Python | **[SEBAGIAN 2026-12-08]** `python-dotenv` `1.0.1` → `1.2.2` di `services/ai-orchestrator/requirements.txt` (GHSA-mf9w-mj56-hr94, `< 1.2.2`; dampak hanya `set_key()`, sedangkan repo hanya memakai `load_dotenv` — 0 rujukan `set_key`). Bukti: hub venv **sudah** terpasang 1.2.2 → pin diselaraskan dengan runtime. **Aritmetika alert 90 = 4 manifest saja** (frontend 35 + redis-mcp 51 + sql-server 3 + ai-orchestrator 1); keempatnya tuntas di branch ini → **proyeksi pasca-merge: 90 → 0** | `make requirements-check` 5 passed · `make gate` Gate OK |

## 4. Acceptance Criteria

- [x] (Wajib) Daftar alert critical/high pada **manifest produksi** = 0. → `open: 0` (90 `fixed`), terverifikasi 2026-12-08 pasca-merge
- [x] (Wajib) Setiap perubahan dependensi melewati `make gate` (exit 0). → B1, B1b, B2, B3a semuanya `Gate OK`
- [x] (Wajib) `make requirements-check` hijau (parity CI ↔ lokal). → 5 passed
- [x] (Boleh) Alert pada manifest eksperimental/arsip didokumentasikan sebagai
      utang dengan alasan, bukan dibiarkan tanpa catatan. → dua manifest mati **dihapus+diarsipkan** (B2), bukan diutang

## 5. Risiko & mitigasi

| Risiko | Mitigasi |
|---|---|
| Upgrade memutus server MCP | Satu kelompok per commit + `make gate` + `make contract-check` |
| Waktu habis pada 90 alert | Fokus critical/high pada manifest produksi lebih dulu |
| Dependabot PR membanjiri repo | Aktifkan per manifest setelah triase, bukan semuanya sekaligus |

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-12-08 | BACKLOG | Cline | Dibuat setelah alert Dependabot aktif (TASK-350): 90 kerentanan (3 critical, 35 high, 47 moderate, 5 low) pada `main`; belum ditriase |
| 2026-12-08 | TRIASE SELESAI | Cline | 38 alert critical+high, **seluruhnya Node.js**, **0 di Python**. Produksi: `korespondensi-frontend` (1 critical `proxy-addr` CVSS 9.1 + 18 high; 11 dari 12 non-breaking, `pdfjs-dist` semver-major). Tak terpakai: `redis-mcp` (2 critical/15 high) & `sql-server` (2 high) — 0 kemunculan di `config/modular-servers.json` dan tak dirujuk `deployments/`. Laporan: `storage/reports/triage-dependabot-20261208.md`. Batch B1/B2/B3 diusulkan, **belum dieksekusi** |
| 2026-12-08 | SELESAI — merge + verifikasi 0 alert | Cline | PR #2 di-merge **fast-forward** (`main` = `d0684f68`, `mergedAt 2026-12-08T08:47:28Z`). `gh pr merge --rebase` ditolak GitHub (405, branch memuat merge commit internal), sehingga jalur fast-forward sejati dipakai: `git push origin ci/task-347-validation:main` setelah `git merge-base --is-ancestor` terbukti. Gerbang: `make pr-gate PR=2` **LULUS** (lint+tests, actionlint, validasi workflow). **Verifikasi Dependabot pasca-rescan: `open: 0`, `fixed: 90`, `auto_dismissed: 0`, `dismissed: 0`** — tidak ada alert yang dibisukan. Health check pasca-merge: 3 temuan **pra-merge** yang tak terkait dependensi (`CLAIMED_BY_AGENT.md` stale sejak 2026-11-25, 2 cron `workspace/ghs-keuangan` tak terdaftar, port host Vite/WA-bot/runpod/lightpanda/vscode) → di luar cakupan task ini |
| 2026-12-08 | B3 SEBAGIAN — `python-dotenv` dipatch | Cline | `1.0.1` → `1.2.2` di `services/ai-orchestrator/requirements.txt` (GHSA-mf9w-mj56-hr94, patched `< 1.2.2`). Analisis dampak: advisory menyasar `dotenv.set_key()`; repo hanya `load_dotenv` (8 rujukan, 0 `set_key`) → risiko riil nol. Bukti risiko nol: venv hub sudah 1.2.2 (`pip index`: INSTALLED 1.2.2) sehingga pin hanya diselaraskan. `python-dotenv` tidak ada di `requirements-ci.txt` → parity CI tak terpengaruh (`make requirements-check` 5 passed). Gerbang: `make gate` **Gate OK**. **Setelah PR #2 merge: seluruh 90 alert tertutup → 0** (critical 3 = frontend 1 + redis-mcp 2; high 35 = frontend 18 + redis-mcp 15 + sql-server 2; medium 47 = frontend 15 + redis-mcp 30 + sql-server 1 + ai-orchestrator 1; low 5 = frontend 1 + redis-mcp 4 — semuanya berasal dari 4 manifest yang kini tuntas) |
| 2026-12-08 | B2 SELESAI — karantina 2 manifest mati | Cline | **Opsi (a) hapus+arsip** disetujui pemilik. Urutan fail-closed: `git archive` → verifikasi entri **non-kosong** (redis-mcp **4**, sql-server **9**) → `sha256sum -c` OK → `git rm -r` → `rm -rf` sisa untracked. Arsip di `storage/archive/legacy_mcp_unused_20261208/` + `manifest.json` (sha256, restore command). Rujukan dibersihkan: `pyrightconfig.json`, `docs/00-meta/agents-behavior-tests.md` (seed tabel uji → `psql`), `docs/03-development/backlogs/todo-sql-mcp.md`, `config/local/blackbox_mcp_settings.json` & `scratch/mcp_config_new.json` (entri `sql-mcp-server` + `PG_PASS` hardcode dihapus; kredensial ada di kanonik `config/env/.env.core`, **rotasi disarankan**). TASK-107 → `03_archive` (ARCHIVED — DIBATALKAN). **Alert: 90 → 36** (sisa: 35 frontend menunggu merge PR + 1 `python-dotenv`). Catatan: kapabilitas DML generik hilang — stack terdaftar hanya read-only (`db_select`); DDL/DML via `psql` |
| 2026-12-08 | B1 SELESAI — 0 kerentanan | Cline | **B1b**: `pdfjs-dist` (high) ternyata **bukan** masalah API — paket itu **tidak dipakai** (0 rujukan di `src/`, `index.html`, `public/`, `vite.config.ts`, `tsconfig.types`), jadi **dihapus** alih-alih naik ke 6.x. `express` + `@types/express` juga dependensi mati (SPA Vite, tanpa `server.ts/js`), sehingga rantai `qs` (2 moderate) hilang **tanpa `overrides`**. `npm audit`: 12 → 3 → **0**. Bukti: `npm run build` exit 0 (2,76s) dengan **hash bundle identik** (`index-CBjqqVvT.js`), `tsc --noEmit` exit 0, `make gate` Gate OK. Diff: 3 baris `package.json` + lockfile (−75 paket) |
