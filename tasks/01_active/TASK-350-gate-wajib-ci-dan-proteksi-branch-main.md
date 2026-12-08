# TASK-350: Gate Wajib CI & Proteksi Branch `main`

**Dibuat:** 2026-12-08
**Status:** BERJALAN — sisi-klien SELESAI; sisi-server **TERBLOKIR** (batas paket GitHub), menunggu keputusan pemilik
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

## 4. Acceptance Criteria

- [x] (Wajib) Ada gerbang deterministik yang menolak merge bila check wajib tidak hijau.
- [x] (Wajib) Daftar check wajib berada di manifest (bukan hardcode), dengan alasan.
- [x] (Wajib) Fail-closed: check hilang / `fail` / `pending` tidak pernah dianggap lulus.
- [x] (Wajib) `make pr-gate PR=2` lulus pada PR yang semua check-nya hijau (bukti di §6).
- [x] (Wajib) Tes unit untuk logika gerbang tanpa jaringan (`tests/test_pr_gate.py`).
- [ ] (Terblokir) `required_status_checks` aktif di sisi-server pada `main`.

## 5. Subtasks

- [x] 350-A: Manifest `config/ci-required-checks.json` + `server_side_enforcement`
- [x] 350-B: `scripts/ops/pr_gate.py` + `make pr-gate`
- [x] 350-C: `tests/test_pr_gate.py`
- [x] 350-D: Dokumentasi `docs/00-meta/15-...` + indeks `docs/00-meta/README.md`
- [ ] 350-E: Aktivasi sisi-server (butuh keputusan pemilik: naik paket **atau** publikasi repo)

## 6. Bukti

- `python3 -m pytest tests/test_pr_gate.py -q` → **8 passed**
- `make pr-gate PR=2` → `LULUS` semua 3 check wajib, **exit 0**
- `make pr-gate PR=9999` → `ERROR ... gh pr view` (**non-zero**, fail-closed)
- Run CI PR #2 (`dded5e9d`): `lint + tests`, `actionlint`, `validasi workflow` = **pass**

## 7. Keputusan yang menunggu pemilik

| Opsi | Konsekuensi |
|---|---|
| Naik ke GitHub Pro/Team | `required_status_checks` dapat dipasang; biaya langganan |
| Publikasikan repo | Fitur gratis, tetapi seluruh isi repo (termasuk dokumen kedinasan) menjadi publik |
| Tetap seperti sekarang | Gerbang `make pr-gate` dipakai disiplin; tidak ada paksaan teknis |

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
