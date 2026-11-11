# Harness Review (HITL) — generator HTML statis

> **Status:** TERBANGUN & TERUJI (pilot `SARM_DAERAH_07_Kaltara`).
> Generator HTML statis, tanpa layanan/port baru, tanpa dependensi jaringan.

## Prinsip: atestasi, bukan pengetikan ulang

Berkas di `inputs/markdown/` **sudah** terekstraksi bersih. Review manual **bukan** mengetik ulang
menjadi tabel baru (itu menghapus reproduktibilitas dan memasukkan ulang galat kelas-OCR).
Harness menampilkan teks mesin + kutipan blok sumber, lalu meminta **keputusan**; keputusan
ditulis sebagai atestasi mesin-terbaca dan diterapkan lewat `.bak` + persetujuan.

## Berkas

| Berkas | Peran |
| :--- | :--- |
| `build_review_page.py` | Hasilkan `review/out/<slug>.html` (mandiri, 18 KB untuk pilot) |
| `atestasi.schema.json` | Skema kanonik satu baris atestasi |
| `lokus_usulan.schema.json` | Skema usulan/perbaikan lokus (sidecar terpisah) |
| `validate_attestations.py` | Validasi skema + kecocokan hash (read-only) |
| `validate_lokus_usulan.py` | Validasi usulan lokus + cek Pasal/BAB ke naskah asli |
| `keputusan_manual.schema.json` | Skema ledger keputusan legal (verifikator + validator) |
| `validate_keputusan_manual.py` | Validasi ledger keputusan + opsi dua-orang |
| `apply_keputusan_manual.py` | Terapkan ledger ke overlay presentasi (dry-run default) |
| `build_hitl_pages.py` | Bangun halaman review terarah hanya untuk record HITL |
| `apply_attestations.py` | Terapkan atestasi — **dry-run default** |

## Pemakaian

```bash
P=/home/aseps/MCP/.venv/bin/python
$P review/build_review_page.py --list                    # daftar dokumen yang dapat direview
$P review/build_review_page.py --doc SARM_DAERAH_07_Kaltara
# buka review/out/SARM_DAERAH_07_Kaltara.html di peramban, putuskan tiap field,
# isi nama reviewer, lalu "Ekspor atestasi JSONL" -> simpan ke storage/attestations/

$P review/validate_attestations.py 'storage/attestations/*.jsonl' --min-rows 1
$P review/apply_attestations.py    'storage/attestations/*.jsonl'            # dry-run
$P review/apply_attestations.py    'storage/attestations/*.jsonl' --emit     # salinan ke storage/derived/
$P review/apply_attestations.py    'storage/attestations/*.jsonl' --apply --target <path>  # setelah persetujuan
```

> Struktur folder atestasi (aktif / `contoh/` / `arsip/`) dan alasan `--min-rows`:
> lihat [`storage/attestations/README.md`](../storage/attestations/README.md).

## Antarmuka review (v2, 2026-10-20)

Dirancang untuk reviewer manusia yang membandingkan teks mesin dengan sumber:

- **Perbandingan berdampingan.** Tiap field menampilkan dua panel: **Teks mesin** (kiri) dan
  **Sumber** (kanan). Kutipan sumber dipotong di sekitar frasa yang relevan, bukan seluruh blok.
- **Badge kecocokan.** `cocok` (hijau) berarti frasa mesin ditemukan verbatim di sumber dan
  disorot kuning; `tidak ditemukan` (merah) berarti reviewer harus memeriksa blok penuh.
- **Markdown dirender.** Kutipan sumber dan blok penuh dirender (heading, bold, tabel, blok kode),
  sehingga tidak ada penanda `**`, `####`, atau backtick mentah. Frasa yang cocok tetap disorot.
- **Rujukan halaman.** Label sumber menampilkan halaman terdekat (`Halaman 9`) bila tersedia;
  blok sumber lengkap tetap tersedia dalam panel lipat per record.
- **Bukti PDF asli.** Header memuat tautan **Buka PDF lokal** (dokumen daerah, berkas disalin ke
  `sumber/<slug>.pdf` di kanal review) dan/atau **Buka PDF (Google Drive)** untuk dokumen K/L.
  Bila nomor halaman terdeteksi, label sumber menampilkan tautan `PDF hlm. N` yang membuka
  halaman tersebut (`#page=N`). PDF bersifat **mentah dan internal** — jangan dibagikan ke luar;
  kanal publik tetap memakai versi teredaksi.
- **Legenda verdict** selalu terlihat: `SETUJU` · `KOREKSI` · `KOSONGKAN` · `FLAG`.
- **Panduan 2 menit** yang bisa dilipat di atas halaman.
- **Autosave.** Verdict, koreksi, catatan, dan nama reviewer disimpan di `localStorage`
  per dokumen; aman dari refresh. Tombol **Reset** menghapus simpanan browser.
- **Progres.** Penghitung global (`9 / 26 keputusan`) dan per record (`2/4`), plus filter
  **hanya belum diputuskan**.
- **Bulk yang aman.** Tidak ada lagi "Tandai semua SETUJU". Yang tersedia hanya
  **Tandai sisa sebagai FLAG** (dengan konfirmasi) — `FLAG` tidak mengubah data dan tetap
  menjadi penghalang status selesai.
- **Ekspor terjaga.** Unduhan baru aktif bila semua field sudah diputuskan dan reviewer diisi;
  setelah unduh ditampilkan ringkasan `SETUJU/KOREKSI/FLAG`.
- **Null-exempt.** Halaman tidak lagi meminta verdict untuk field kosong, sejalan dengan
  `derive_triase` dan validator.
- **Responsif.** Dua panel menjadi satu kolom pada layar sempit.

## Usulan lokus (sidecar)

Verifikator dapat mengusulkan/memperbaiki lokus tanpa menimpa `rujukan_pasal` kanonik:

- Panel **“Usulkan / perbaiki lokus”** terbuka otomatis untuk record berstatus
  `LOKUS_INFERENSI` atau yang tidak punya `rujukan_pasal`.
- Isi level (`PASAL` / `AYAT` / `HURUF` / `BAB` / `PENJELASAN` / `LAMPIRAN` / `TANPA_LOKUS`),
  label, judul, halaman PDF, dan **bukti kutipan**.
- Centang **“sertakan usulan lokus ini”**, isi nama reviewer, lalu klik
  **Ekspor usulan lokus JSONL** → simpan sebagai
  `storage/attestations/<slug>.lokus.jsonl`.
- Validasi:
  ```bash
  P=/home/aseps/MCP/.venv/bin/python
  $P review/validate_lokus_usulan.py 'storage/attestations/*.lokus.jsonl'
  ```
  Validator menolak Pasal/BAB yang tidak ada di naskah asli, hash basi, dan label yang
  tidak sesuai level.
- Usulan berstatus `MENUNGGU` dan **tidak mengubah master**. Record K2 tetap K2 sampai
  lokus terverifikasi **dan** draft norma tersedia.
- File atestasi field (`<slug>.jsonl`) dan usulan lokus (`<slug>.lokus.jsonl`) dipisah agar
  skema atestasi lama tetap sah.

## Keputusan manual & HITL terarah

**Decision sheet** untuk kasus legal: `storage/reports/decision-sheet.html`
(disajikan di `/review/decision-sheet.html`). Isi opsi, dasar, verifikator, validator,
lalu ekspor `keputusan-manual.jsonl`.

```bash
P=/home/aseps/MCP/.venv/bin/python
# 1) validasi ledger (opsional: --require-two-person)
$P review/validate_keputusan_manual.py storage/attestations/keputusan-manual.jsonl
# 2) dry-run efek ke peta presentasi
$P scripts/apply_keputusan_manual.py
# 3) terapkan (menulis keputusan-overlay.json + regenerasi peta)
$P scripts/apply_keputusan_manual.py --apply
```

**Halaman HITL terarah**: `scripts/build_hitl_pages.py` membangun halaman
`<slug>__hitl.html` yang hanya memuat record berstatus `TELAAH`/`HITL`/`REKOMENDASI`,
lalu mempublikasikan kanal review. Filter manual juga tersedia:

```bash
$P review/build_review_page.py --doc <slug> --ids SARM-...,SARM-... --suffix __hitl
```

Halaman `__hitl` adalah subset; halaman penuh tetap tersedia untuk konteks dokumen.
Keputusan overlay **tidak** mengubah master; ia hanya mengubah peta presentasi dan
merekam `keputusan_manual` (dasar, verifikator, validator, ts) per record.

## Alur

```
manifests/dokumen_sumber.json
        │  (urutan: NARATIF -> MATRIKS_USULAN -> EKSISTING/REDLINE)
        ▼
  build_review_page.py ──► review/out/<slug>.html   (mesin | kutipan sumber | verdict)
        ▼
  manusia memutuskan ──► ekspor ──► storage/attestations/<slug>.jsonl
        ▼
  validate_attestations.py   (skema + hash)
        ▼
  apply_attestations.py  (dry-run) ──► --emit (storage/derived/) ──► --apply (dgn .bak, setelah persetujuan)
```

## Skema atestasi (satu baris JSON per keputusan)

```json
{
  "id_usulan": "SARM-DAERAH-07-001",
  "field": "rujukan_pasal",
  "verdict": "KOREKSI",
  "nilai_koreksi": "BAB II jo. BAB VI",
  "catatan": "field tercemar: memuat seluruh rumusan masalah, bukan rujukan",
  "reviewer": "aseps",
  "ts": "2026-10-16T21:30:00",
  "sha256_master": "<sha256 master saat review>",
  "sha256_sumber": "<sha256 berkas .md dokumen ini>"
}
```

- `verdict` ∈ `SETUJU` · `KOREKSI` · `KOSONGKAN` · `FLAG`.
  `KOREKSI` mewajibkan `nilai_koreksi` (verbatim dari sumber); `FLAG` **tidak** mengubah data
  dan tetap tercatat sebagai penghalang status selesai.
- `field` ∈ `pokok_masalah` · `bunyi_rekomendasi_saran` · `usulan_norma_baru` · `rujukan_pasal` ·
  `substansi_sumber` · `kewenangan_pusat` · `kewenangan_provinsi` · `kewenangan_kab_kota` · `keterangan`.
  Halaman hanya meminta field yang benar-benar terisi di dokumen itu.
- Dua hash di setiap baris **wajib**: atestasi dengan hash basi ditolak, sehingga review tidak
  pernah mengesahkan data yang sudah berubah.

## Bukti uji (pilot 2026-10-16)

| Uji | Hasil |
| :--- | :--- |
| Build pilot | 1 record · 6 keputusan · 18 KB · **0 rujukan eksternal** |
| Validasi 6 atestasi contoh | 6 sah · 0 bermasalah · exit 0 |
| Dry-run apply | 1 koreksi (`rujukan_pasal` 736 → 17 char) · 1 `FLAG` penghalang · **0 berkas data ditulis** |
| `--emit` | `storage/derived/sarmak_master_atomik.ateleted.json`; `inputs/master` sha256 **tidak berubah** |
| Hash basi | **DITOLAK** (exit 1) |
| `KOREKSI` tanpa `nilai_koreksi` | **DITOLAK** (exit 1) |
| `--apply` tanpa `--target` | **DITOLAK** |

## Definisi "selesai" per dokumen

Lihat `AGENTS.md`: seluruh field **non-null** tiap record ber-verdict
(`SETUJU`/`KOREKSI`/`KOSONGKAN`), nol `FLAG`, dan hash atestasi cocok. Field `null`/kosong
dikecualikan (null-exempt). `status_triase` diturunkan otomatis oleh `build_doc_manifest.py`.

## Batas

- Tidak menyunting `inputs/`; hasil -> `storage/`.
- Tidak menulis ke dataset kanonik tanpa dry-run + persetujuan pemilik.
- **Bukan** UI tandingan `/evaluasi-uu23` di korespondensi-server — portal kanonik tetap di sana;
  harness ini alat **verifikasi**, bukan portal.

## Dapat dipakai ulang

`tools/upstream/render_matriks_html.py` · `public/assets/matriks-komparasi-perubahan-uu23-redline.html` ·
`tools/upstream/audit_reklasifikasi_lampiran.py` (teladan pola dry-run/`--apply`/`.bak`) ·
tool MCP `report_agent_render`.
