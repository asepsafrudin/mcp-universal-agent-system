# 15 — Gate Wajib CI & Proteksi Branch `main`

> **Status:** sisi-klien **AKTIF** (`make pr-gate PR=n`) · sisi-server **TERBLOKIR** (batas paket GitHub)
> **Berlaku sejak:** 2026-12-08 · **Terkait:** TASK-350, TASK-347, TASK-349, PR #2

---

## 1. Keputusan

`main` adalah branch tujuan PR. Idealnya GitHub menolak merge bila *required status checks*
belum hijau. Untuk repositori ini mekanisme itu **belum dapat diaktifkan**, sehingga
gerbang dijalankan sebagai pemeriksaan deterministik sebelum merge.

## 2. Mengapa sisi-server terblokir (bukti, bukan dugaan)

```
GET /repos/asepsafrudin/mcp-universal-agent-system/branches/main/protection  → HTTP 403
GET /repos/asepsafrudin/mcp-universal-agent-system/rulesets                  → HTTP 403
Pesan: "Upgrade to GitHub Pro or make this repository public to enable this feature."
```

- Repositori bersifat **privat** dan akun berada pada **paket GitHub Free**.
- Token yang dipakai sudah `admin: true` → **bukan** masalah izin, melainkan **batas paket**.
- Branch protection & repository ruleset untuk repo privat adalah fitur berbayar.

## 3. Gerbang pengganti (aktif sekarang)

```bash
make pr-gate PR=2          # exit 0 = boleh merge; ≠0 = JANGAN merge
python3 scripts/ops/pr_gate.py --pr 2 --json   # kode rinci + mesin-baca
```

- Sumber kebenaran daftar check: **`config/ci-required-checks.json`** (Tier 1), bukan
  hardcode di skrip.
- Check wajib saat ini: `lint + tests (py3.12)`, `actionlint (image resmi)`,
  `validasi workflow (validator lokal)`. `full suite (manual)` bersifat *advisory*
  (hanya jalan pada `workflow_dispatch`).
- Sifat **fail-closed**:
  - check wajib yang **tidak muncul** pada PR = GAGAL;
  - satu kemunculan `fail` menggagalkan gerbang walau kemunculan lain `pass`;
  - `pending`/`skipping`/`neutral` **tidak pernah** dianggap lulus;
  - PR `DRAFT` atau tidak `OPEN` = belum siap / gagal.
- Kode keluar **skrip**: `0` lulus, `1` gagal, `2` belum siap.
  Catatan: lewat `make`, kegagalan resep selalu dilaporkan sebagai `2` — jadi
  gunakan **exit ≠ 0** sebagai sinyal blokir bila memanggil via `make`.
- Skrip **read-only**: hanya `gh pr view --json` (tidak menulis apa pun ke GitHub).
  Sumber datanya `statusCheckRollup` karena `gh pr checks` tidak mendukung `--json`.

## 4. Aktivasi sisi-server (setelah paket naik)

Jalur utama memakai skrip — **dry-run default**, menolak berjalan bila proteksi
belum tersedia, dan memverifikasi ulang setelah PUT:

```bash
make protection-status            # read-only; BLOCKED (exit 3) atau OK (exit 0)
make protection-apply             # DRY-RUN: hanya mencetak payload
make protection-apply CONFIRM=1   # kirim PUT, lalu verifikasi contexts via GET
```

Setelah `protection-status` melaporkan `OK` beserta 3 contexts, ubah
`config/ci-required-checks.json` → `server_side_enforcement.status` menjadi
`active` + `verified_at` baru, lalu jalankan `make pr-gate PR=n` sebagai bukti silang.
**Jangan** menandai `active` sebelum status benar-benar `OK`.

<details>
<summary>Alternatif manual (setara, tanpa verifikasi otomatis)</summary>

```bash
gh api -X PUT repos/asepsafrudin/mcp-universal-agent-system/branches/main/protection \
  -H "Accept: application/vnd.github+json" --input - <<'JSON'
{
  "required_status_checks": {
    "strict": false,
    "contexts": [
      "lint + tests (py3.12)",
      "actionlint (image resmi)",
      "validasi workflow (validator lokal)"
    ]
  },
  "enforce_admins": false,
  "required_pull_request_reviews": null,
  "restrictions": null,
  "allow_force_pushes": false,
  "allow_deletions": false
}
JSON
```

</details>

## 5. Batasan yang diakui

- Gerbang ini **tidak** memaksa secara teknis: pemilik repo masih dapat menekan
  *Merge* lewat UI. Kepatuhan bersandar pada disiplin + tinjauan (single-maintainer).
- **Publikasi repo sebagai jalan pintas: DITOLAK** (audit 2026-12-08). Repositori memuat
  PII masif — 407 nomor HP di 93 berkas, 482 NIP, 283 email, 59 berkas JID WhatsApp, dan
  dokumen kedinasan; riwayat 242 MiB / 724 commit ikut terbuka secara permanen.
  Bukti & prasyarat remediasi: `storage/reports/pra-publikasi-20261208.md`.
  Kredensial sendiri **bersih** (gitleaks 809 commit: no leaks) — masalahnya PII, bukan secret.
- Opsi yang direkomendasikan: **naikkan paket GitHub** (billing oleh pemilik akun), lalu
  `make protection-apply CONFIRM=1`. Gerbang `make pr-gate` tetap dipakai sampai itu terjadi.
