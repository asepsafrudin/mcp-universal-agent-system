# Spesifikasi Sistem — Kanal Baca Evaluasi UU 23/2014

**Versi:** 1.0 (2026-10-22)
**Pemilik produk:** Substansi Perundang-Undangan, Sekretariat Direktorat Jenderal
Bina Pembangunan Daerah, Kementerian Dalam Negeri
**Lokasi:** `/home/aseps/MCP/workspace/evaluasi-uu23-2014`
**Terkait:** TASK-268 · [alur-kerja.md](alur-kerja.md) · [kesiapan-audit-forensik.md](kesiapan-audit-forensik.md)

---

## 1. Tujuan

Menyediakan kanal baca atas hasil evaluasi saran/masukan revisi **UU No. 23 Tahun
2014 tentang Pemerintahan Daerah**, sehingga substansi usulan dapat ditelusuri
per BAB, per pasal, per bidang urusan, dan per instansi pengusul — dengan setiap
angka dapat diturunkan ulang dari data sumber.

Sistem **tidak** melakukan penilaian hukum otomatis. Ia menyajikan dan
menghitung; keputusan substansi tetap pada penyusun dan verifikator manusia.

## 2. Aktor

| Aktor | Kebutuhan | Antarmuka |
|---|---|---|
| Pembaca / peserta rapat | melihat struktur substansi dan usulan per objek | `/` (peta substansi) |
| Penyusun | memeriksa kelengkapan, anomali, dan status verifikasi | `/internal`, `/review/` |
| Auditor | menelusuri asal angka dan riwayat koreksi | berkas manifest, skrip, backup |
| Operator | menjalankan layanan dan memantau | systemd, `/health` |

## 3. Arsitektur

```
                 inputs/  (snapshot beku, ber-hash)
                    │
        ┌───────────┴────────────┐
        │                        │
  master .jsonl            baseline + naskah
        │                        │
        ├── peta_data.py ────────┘
        │      │ payload (cache mtime)
        │      ▼
        │   landing-enduser.html  (templat)
        │      │ disuntik saat request
        ▼      ▼
     serve_reports.py  ──►  HTTP :8085  ──►  pembaca
        │
        ├── /api/usulan        (drill-down per objek)
        ├── /api/usulan/{id}   (detail satu usulan)
        └── StaticFiles        (dokumen/arsip/review .html saja)
```

### Komponen

| Berkas | Peran |
|---|---|
| `serve/serve_reports.py` | aplikasi FastAPI: rute, guard, mount statis |
| `serve/peta_data.py` | penyusun payload statistik, indeks drill-down, pembersih teks |
| `serve/sidebar.py` | menu navigasi untuk halaman internal |
| `design/landing-enduser.html` | templat halaman publik (mandiri, tanpa aset eksternal) |
| `scripts/stage_inputs.py` | membekukan sumber dari `storage/` ke `inputs/` + `SOURCES.json` |
| `scripts/build_doc_manifest.py` | manifest 44 dokumen + hash berkas bersih |
| `scripts/build_dashboard_status.py` | ringkasan status untuk `/internal` |
| `scripts/build_landing_enduser.py` | menyuntik payload ke berkas (pratinjau statis) |
| `tools/upstream/lint_sarmak_atomik.py` | gerbang skema kanonik |
| `review/validate_attestations.py` | validasi atestasi HITL |
| `scripts/rebase_attestations.py` | rebase hash master pada atestasi |

## 4. Rute

| Rute | Isi | Sifat |
|---|---|---|
| `/` | peta substansi pengguna akhir, data live | **publik** |
| `/dokumen/` | 43 halaman dokumen teredaksi | **publik** |
| `/arsip/` | matriks & laporan teredaksi | **publik** |
| `/api/usulan` | daftar usulan per objek (JSON) | **publik** |
| `/api/usulan/{id}` | detail satu usulan (JSON) | **publik** |
| `/internal` | dashboard QA (manifest, lint, HITL) | internal |
| `/review/`, `/review/riwayat/` | harness review HITL | internal |
| `/health` | status layanan + daftar seksi | internal |
| `/peta`, `/peta/` | alias 307 → `/` | publik |

**Guard yang berlaku:** di dalam `/dokumen/`, `/arsip/`, `/review/` hanya berkas
`.html` yang dilayani. Permintaan non-HTML (termasuk `sumber/*.pdf` berisi PII)
dan `/openapi.json` dikembalikan `404`.

**Pemisahan proses (TASK-265):** mode `public` (`UU23_SERVE_MODE=public`, port
8086) hanya mendaftarkan rute publik + `/health` minimal; `/internal`, `/review/`,
dan `/review/riwayat/` → 404. Mode `internal` (port 8085) mempertahankan seluruh
rute. Gerbang: `scripts/verify_public_routes.py`.

## 5. Model data

Satu baris = satu butir usulan. Berkas: `inputs/master/sarmak_master_atomik.jsonl`
(JSON Lines, 814 baris per 2026-10-22).

**Field wajib:** `id_usulan`, `kategori_sumber`, `asal_instansi`,
`dokumen_sumber`, `target_uu23`, `tipe_perubahan`, `isu_strategis`.

| Field | Arti |
|---|---|
| `id_usulan` | `SARM-{DAERAH\|KL}-{NN}-{NNN}` — unik |
| `target_uu23` | `BATANG_TUBUH` · `LAMPIRAN_URUSAN` · `KAJIAN_NARATIF` · `KETENTUAN_UMUM` |
| `tipe_perubahan` | 10 nilai enum (MODIFIKASI, PENAMBAHAN_AYAT, RELOKASI, …) |
| `status_record` | kosong = AKTIF · `DIGABUNG` (+`digabung_ke`) · `FRAGMEN` (+`fragmen_dari`) |
| `bidang_urusan` / `sub_bidang_urusan` | dipakai pada lapisan Lampiran |
| `pokok_masalah` / `bunyi_rekomendasi_saran` / `usulan_norma_baru` | isi substansi |

Skema lengkap: `inputs/schema/sarmak_atomik.schema.json` (27 field, 4 aturan
kondisional).

**Status rekonsiliasi** menentukan angka: hanya `AKTIF` yang dihitung sebagai
usulan. Per 2026-10-22: 769 aktif · 39 fragmen · 6 digabung = 814.

## 6. Batasan dan dependensi

| Aspek | Nilai |
|---|---|
| Runtime | Python 3.12 + FastAPI/uvicorn (venv proyek) |
| Basis data | tidak ada; seluruhnya berkas JSON/JSONL + statis HTML |
| Worker | 1 (cache payload bersifat in-process) |
| Kinerja payload | ±0,1 s per rebuild, di-cache berdasarkan mtime 4 berkas sumber |
| Aset eksternal | nol (halaman publik mandiri) |
| Penyimpanan | `storage/` untuk data & artefak, `inputs/` untuk snapshot |

## 7. Keamanan (keadaan saat ini)

- Guard ekstensi pada tiga seksi statis; PDF sumber dan openapi tertutup.
- `Cache-Control: no-cache` pada halaman dan API dinamis.
- Header keamanan: CSP, nosniff, Referrer-Policy, X-Frame-Options/frame-ancestors,
  Permissions-Policy, X-Robots-Tag; header `server` dihapus.
- Rate limit `/api/usulan` 30 req/60 detik/IP (in-memory, 1 worker).
- `robots.txt` disallow seluruh situs; `/health` tidak memuat path absolut.
- TLS + autentikasi **aktif**: Cloudflare Tunnel `uu23.supd2.net` + gerbang
  Satria (app publik 8086, access API 8106); Cloudflare Access di-bypass.
  Take-down otomatis 2026-10-29 11:16 WIB (diperpanjang dari 2026-10-24).
- Alert uptime masih menunggu penerima.
  Rencana dan urutannya ada di [sesi-publikasi-online.md](sesi-publikasi-online.md).

## 8. Di luar lingkup

- Penilaian atau rekomendasi hukum otomatis.
- Penyuntingan naskah UU.
- Redaksi PII otomatis pada waktu tayang (redaksi dilakukan di tahap pembentukan
  HTML, bukan saat penyajian).
- Multi-tenant atau multi-proyek.
