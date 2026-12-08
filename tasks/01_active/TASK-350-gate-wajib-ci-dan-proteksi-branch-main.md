# TASK-350: Gate Wajib CI & Proteksi Branch `main`

**Dibuat:** 2026-12-08
**Status:** SELESAI — **Opsi C dipilih** (repo tetap privat + pengaman tanpa biaya); sisi-server tidak diaktifkan
**Priority:** MEDIUM-HIGH (mencegah merge tanpa check hijau)
**Assignee:** TBD
**Terkait:** TASK-347 (lingkup CI), TASK-349 (full-suite hijau), PR #2

---

## 1. Latar

Langkah penutup TASK-349 adalah mengaktifkan *required status checks* pada `main`.
Permintaan itu tidak dapat dieksekusi apa adanya karena kendala paket GitHub, sehingga
diputuskan: bangun gerbang sisi-klien yang **fail-closed** + dokumentasikan jalur aktivasi
sisi-server.

## 2. Bukti kendala (terverifikasi 2026-12-08)

| Pemeriksaan | Hasil |
|---|---|
| `GET /repos/{owner}/{repo}` → `permissions` | `admin: true` (izin cukup) |
| `GET /repos/{owner}/{repo}/branches/main/protection` | **HTTP 403** — "Upgrade to GitHub Pro or make this repository public" |
| `GET /repos/{owner}/{repo}/rulesets` | **HTTP 403** — pesan sama |
| `private` | `true` → branch protection repo privat = fitur berbayar |

## 3. Yang dikerjakan

- `config/ci-required-checks.json` — manifest Tier 1: 3 check wajib + 1 advisory +
  catatan status penegakan sisi-server beserta buktinya.
- `scripts/ops/pr_gate.py` — gerbang read-only, fail-closed (0 lulus / 1 gagal /
  2 belum siap), memakai `gh pr view --json statusCheckRollup` (karena `gh pr checks`
  tidak punya `--json`).
- `make pr-gate PR=n` — pembungkus gerbang.
- `tests/test_pr_gate.py` — 8 tes murni (tanpa jaringan), termasuk fail-closed saat
  check hilang / salah satu kemunculan gagal / pending.
- `docs/00-meta/15-gate-wajib-ci-dan-proteksi-branch.md` — mekanisme, batasan, dan
  perintah `gh api -X PUT .../protection` yang siap dipakai setelah paket dinaikkan.
- `scripts/ops/branch_protection.py` + `make protection-status` / `protection-apply` —
  aktivasi sisi-server: `status` read-only, `apply` **dry-run default**, menolak berjalan
  bila masih 403, dan **memverifikasi ulang** contexts setelah PUT.
- `tests/test_branch_protection.py` — 6 tes murni (payload, klasifikasi HTTP, parsing 403).
- **Audit pra-publikasi (opsi B)**: `storage/reports/pra-publikasi-20261208.md` →
  **DITOLAK** (PII masif), gitleaks riwayat penuh bersih.

## 4. Acceptance Criteria

- [x] (Wajib) Ada gerbang deterministik yang menolak merge bila check wajib tidak hijau.
- [x] (Wajib) Daftar check wajib berada di manifest (bukan hardcode), dengan alasan.
- [x] (Wajib) Fail-closed: check hilang / `fail` / `pending` tidak pernah dianggap lulus.
- [x] (Wajib) `make pr-gate PR=2` lulus pada PR yang semua check-nya hijau (bukti di §6).
- [x] (Wajib) Tes unit untuk logika gerbang tanpa jaringan (`tests/test_pr_gate.py`).
- [x] (Wajib, opsi C) Gerbang pertumbuhan PII (`make pii-check`, baseline-aware) ikut `make gate`.
- [x] (Wajib, opsi C) Gerbang privasi repo (`make privacy-check`) + pengerasan gratis
      (`delete_branch_on_merge`, Dependabot vulnerability alerts).
- [ ] (Tidak diambil) `required_status_checks` sisi-server — pemilik memilih Opsi C.

## 5. Subtasks

- [x] 350-A: Manifest `config/ci-required-checks.json` + `server_side_enforcement`
- [x] 350-B: `scripts/ops/pr_gate.py` + `make pr-gate`
- [x] 350-C: `tests/test_pr_gate.py`
- [x] 350-D: Dokumentasi `docs/00-meta/15-...` + indeks `docs/00-meta/README.md`
- [x] 350-F: `scripts/ops/branch_protection.py` + `make protection-status|protection-apply`
      (dry-run default, menolak saat 403, verifikasi pasca-PUT) + 6 tes
- [x] 350-G: Audit pra-publikasi fail-closed → opsi B **ditolak** dengan bukti kuantitatif
- [x] 350-H: Pengaman mode privat (opsi C) — `scan_pii.py` + `config/pii-baseline.json`
      (ikut `make gate`), `verify_repo_privacy.py`, `make premerge`, 13 tes, pengerasan
      `delete_branch_on_merge` + vulnerability alerts
- [ ] 350-E: Aktivasi sisi-server — **tidak diambil** (pemilik memilih opsi C)

## 6. Bukti

- `python3 -m pytest tests/test_pr_gate.py tests/test_branch_protection.py -q` → **14 passed**
- `make pr-gate PR=2` → `LULUS` semua 3 check wajib, **exit 0**
- `make pr-gate PR=9999` → `ERROR ... gh pr view` (**non-zero**, fail-closed)
- `make protection-status` → `BLOCKED (HTTP 403)` exit **3**
- `make protection-apply` → **MENOLAK**, "Tidak ada yang diubah" (exit 3) — fail-closed
- Audit pra-publikasi: gitleaks 809 commit **no leaks**; PII: **407** nomor HP/93 berkas,
  **482** NIP, **283** email, **59** berkas JID → opsi B ditolak
- Run CI PR #2 (`dded5e9d`): `lint + tests`, `actionlint`, `validasi workflow` = **pass**

## 7. Keputusan yang menunggu pemilik

| Opsi | Status | Konsekuensi |
|---|---|---|
| **A. Naik ke GitHub Pro/Team** | Tidak diambil | `make protection-apply CONFIRM=1` siap bila keputusan berubah; data tetap privat |
| **B. Publikasikan repo** | **DITOLAK** (audit 2026-12-08) | PII masif + dokumen kedinasan; irreversible. Lihat `storage/reports/pra-publikasi-20261208.md` |
| **C. Tetap privat + pengaman** | **DIPILIH (2026-12-08)** | `pr-gate` + `pii-check` (ikut `gate`) + `privacy-check` + `premerge`; tanpa biaya |

## 8. Risiko & mitigasi

| Risiko | Mitigasi |
|---|---|
| Gerbang dianggap "aktif" padahal sisi-server belum | Manifest menyimpan `status: blocked` + `verified_at`; skrip mencetak peringatan |
| Kode exit `make` (2) tertukar dengan "belum siap" (2) | Didokumentasikan: via `make`, exit ≠ 0 = blokir; kode rinci dari skrip langsung |
| Manifest check menyimpang dari nama job CI | Nama diambil dari run CI nyata; diuji `test_manifest_wajib_berisi_tiga_check...` |
| Klaim aktif tanpa bukti | Wajib 403 hilang lebih dulu; `make pr-gate` dijalankan ulang sebagai bukti silang |

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-12-08 | SELESAI (sisi-klien) / TERBLOKIR (sisi-server) | Cline | 403 terverifikasi pada `/protection` & `/rulesets` (repo privat + paket Free, token admin). Dibangun `make pr-gate` fail-closed + manifest + 8 tes + dokumen meta 15. Bukti: `make pr-gate PR=2` exit 0; `PR=9999` non-zero |
| 2026-12-08 | OPSI B DITOLAK + jalur A disiapkan | Cline | Audit pra-publikasi fail-closed: gitleaks 809 commit bersih, tetapi **PII masif** (407 nomor HP/93 berkas, 482 NIP, 283 email, 59 berkas JID) + dokumen kedinasan → publikasi `private=false` **tidak dijalankan**; laporan di `storage/reports/pra-publikasi-20261208.md`. Ditambahkan `scripts/ops/branch_protection.py` + `make protection-status`/`protection-apply` (dry-run default, menolak saat 403, verifikasi pasca-PUT) + 6 tes. Bukti: `protection-status` = BLOCKED exit 3; `protection-apply` menolak tanpa perubahan |
| 2026-12-08 | OPSI C DIPILIH — pengaman privasi | Cline | Pemilik memilih repo tetap **privat** tanpa upgrade paket. Ditambahkan `scan_pii.py` + `config/pii-baseline.json` (160 berkas; phone 393/nip 482/email 276/jid 125; **ikut `make gate`**), `verify_repo_privacy.py`, `make premerge`; 13 tes baru. Pengerasan gratis: `delete_branch_on_merge=true`, Dependabot vulnerability alerts aktif; `allow_forking` tidak dapat diubah pada repo privat milik user (HTTP 422) → dicatat sebagai informasi, bukan pelanggaran. Bukti: `make pii-check` BERSIH, `make privacy-check` AMAN |
| 2026-12-08 | REGRESI DIPERBAIKI + temuan baru | Cline | `make gate` menangkap regresi yang saya buat sendiri: `os.environ.setdefault` tingkat modul membuat `test_staging_endpoints` 401 (3 failed) karena env bocor antar-tes → diganti fixture `monkeypatch` per-tes (`9 passed` berpasangan, `71 passed` direktori). Pasca-aktif Dependabot: **90 kerentanan** (3 critical/35 high/47 moderate/5 low) dilaporkan GitHub → dicatat sebagai **TASK-351** |
