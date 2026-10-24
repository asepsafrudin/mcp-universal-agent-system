---
name: legal-source-registry
description: Mengimpor naskah resmi (BPK/JDIH) dan membangun registry hukum pasal-level dengan sha256, gerbang jumlah/TOC, serta pencabutan pasal. Gunakan saat pengguna minta "tambah UU ke registry", "impor naskah resmi", "verifikasi hash sumber hukum", "bangun registry pasal", "cek pasal dicabut", atau "perbarui sources.json".
argument-hint: "[add|verify|registry|runbook]"
---

# legal-source-registry — Registry Hukum Pasal-Level

Playbook untuk menambah peraturan baru **tanpa mengedit kode**: cukup spec JSON + naskah
resmi. Semua keluaran deterministik, ber-hash, dan berlabel jujur.

## Kapan dipakai

- Menambah UU/PP/Perpres/UUD ke `storage/legal/registry.json`.
- Memverifikasi bahwa PDF/markdown sumber belum berubah (sha256).
- Memeriksa rujukan pasal di kartu/dokumen terhadap registry.
- Menelusuri pasal yang dicabut oleh suatu UU.

## Prasyarat

- Python venv: `/home/aseps/MCP/.venv/bin/python`.
- Dependensi: `jsonschema`, `PyMuPDF` (`fitz`).
- **Dilarang `sudo`.** Artefak hanya ke `storage/`, bukan `scripts/`.
- Jaringan hanya untuk naskah resmi (BPK/JDIH) dan harus disetujui pengguna.

## Perintah inti

Semua perintah dijalankan dari root repo (`/home/aseps/MCP`), dengan
`SKILL=.commandcode/skills/legal-source-registry`.

```bash
# 1) Validasi spec + artefak
$PY $SKILL/scripts/validate_legal_specs.py \
  --registry workspace/paparan-uu23-2026/storage/legal/registry.json \
  --sources  workspace/paparan-uu23-2026/storage/legal/sources.json

# 2) Pratinjau impor (tidak menulis apa pun)
$PY $SKILL/scripts/legal_source.py add --spec $SKILL/references/laws/uu-12-2011.json \
  --sources workspace/paparan-uu23-2026/storage/legal/sources.json \
  --project-root workspace/paparan-uu23-2026 --repo-root . --dry-run

# 3) Impor/segarkan sumber (unduh hanya bila perlu)
$PY $SKILL/scripts/legal_source.py add --all \
  --sources workspace/paparan-uu23-2026/storage/legal/sources.json \
  --project-root workspace/paparan-uu23-2026 --repo-root . [--download] [--force]

# 4) Bangun registry dari seluruh spec
$PY $SKILL/scripts/legal_source.py registry build \
  --sources workspace/paparan-uu23-2026/storage/legal/sources.json \
  --out workspace/paparan-uu23-2026/storage/legal/registry.json \
  --project-root workspace/paparan-uu23-2026 --repo-root .

# 5) Verifikasi registry + sumber
$PY $SKILL/scripts/legal_source.py registry verify \
  --registry workspace/paparan-uu23-2026/storage/legal/registry.json \
  --sources  workspace/paparan-uu23-2026/storage/legal/sources.json \
  --project-root workspace/paparan-uu23-2026 --repo-root .

# 6) Audit rujukan hukum pada dokumen L0 + kartu L3
$PY $SKILL/scripts/validate_citations.py \
  --registry workspace/paparan-uu23-2026/storage/legal/registry.json \
  --documents workspace/paparan-uu23-2026/storage/normalized \
  --semantic  workspace/paparan-uu23-2026/storage/semantic \
  --out workspace/paparan-uu23-2026/storage/reports/reference-validation.md \
  --json-out workspace/paparan-uu23-2026/storage/reports/reference-validation.json
```

## Alur menambah UU baru

1. Siapkan naskah resmi (PDF/HTML) dan catat URL detail resmi.
2. Buat spec di `references/laws/<law_id>.json` (lihat schema di
   `references/schema/law-spec.schema.json`).
3. Jalankan `add --spec ... --dry-run`; periksa path dan status unduhan.
4. Jalankan `add --spec ...` (tambahkan `--download` hanya bila berkas belum ada).
5. Periksa hasil parse: jumlah pasal, `missing_numeric`, pasal kunci. Sesuaikan
   `expectations` bila perlu — jangan menurunkan ambang agar “lolos”.
6. Jalankan `registry build`, lalu `registry verify`.
7. Jalankan gerbang proyek: `pytest` dan `verify_output.py`.
8. Perbarui dokumentasi proyek bila cakupan berubah.

Detail langkah, tabel kegagalan, dan checklist tinjauan ada di
[`references/runbook.md`](references/runbook.md).

## Validasi rujukan

`validate_citations.py` memisahkan **ERROR** dari **WARNING**:

- ERROR `PASAL_TIDAK_ADA` — hukum pasti (pasal-level) tetapi pasal tidak ada.
- ERROR `PASAL_UUD_TIDAK_ADA` — rujukan eksplisit ke pasal di luar UUD 1945.
- WARNING `PASAL_UUD_TIDAK_ADA_KONTEKS_DIINFERENSI` — pasal UUD di luar daftar
  tetapi berasal dari `default_law`/konteks, bukan rujukan eksplisit.
- WARNING `AYAT_TIDAK_ADA` — ayat yang dirujuk melebihi ayat terakhir pada teks
  pasal registry (bisa juga berarti teks pasal belum lengkap).
- WARNING `HUKUM_TIDAK_TERDAFTAR` — hukum belum ada di katalog/registry.
- WARNING `PASAL_TIDAK_DAPAT_DIVALIDASI` — hukum terdaftar, teks pasal belum diindeks.
- WARNING `RUJUKAN_AMBIGU` / `RUJUKAN_TANPA_KONTEKS` — atribusi tidak pasti.
- WARNING `PASAL_DICABUT` / `PASAL_SEBAGIAN_DICABUT` — pasal sudah dicabut.
  Untuk pencabutan sebagian, cakupan (`ayat`/`huruf`/`angka`) dicocokkan dengan
  rujukan; rujukan ke bagian yang tidak tercabut tidak diberi peringatan.
- INFO `PASAL_SISIPAN` — pasal sisipan (mis. Pasal 292A oleh UU 6/2023).
- INFO `ERRATA_TERKOREKSI` — teks salah dikoreksi oleh `errata.json`.

Atribusi dapat dipaksa lewat `--context-rules` (`default_law` dan `pasal_map`,
termasuk `UUD-1945`). Aturan ber-`pages` mengalahkan default tingkat dokumen.
Mesin yang sama dipakai L0 dan kartu L3 (`legal_registry.check_card_text`).

Atribusi struktural otomatis: `scripts/legal_tables.py` membaca tabel markdown
(kolom ber-header hukum, tabel amandemen berkolom “Perubahan”) dan blok daftar
paralel (header hukum + run bernomor berulang). Pasal yang muncul di lebih dari
satu hukum dibuang; `context-rules.json` tetap menang sebagai override teraudit.

Peringatan pencabutan menyebut pelaku pencabutan dari graf relasi registry, mis.
“berstatus SEBAGIAN — dicabut oleh UU-1-2022 Pasal 189 ayat (1)”.

Laporan: `reference-validation.md` (ringkasan + per sumber + temuan) dan
`reference-validation.json` (mesin). Gate repo: `make reference-check` (report-only,
tidak memblokir karena temuan sumber bisa disengaja/historis).

## Aturan keputusan

| Gejala | Tindakan |
| :--- | :--- |
| Berkas sumber belum ada | `--dry-run` untuk rencana; `--download` hanya dengan persetujuan |
| `sha256 sumber berubah` | Jangan timpa data; investigasi asal perubahan, lalu impor ulang eksplisit |
| `pasal_count` tidak cocok | Periksa batas Penjelasan/Lampiran dan pola heading; jangan melonggarkan angka |
| Daftar isi kurang/berlebih | Perbaiki parser/spec; jangan menghapus pasal dari daftar |
| Frasa pencabutan hilang | Periksa `source_pasal`/`phrase`; jangan mengarang daftar pencabutan |
| Format bukan PDF | Gunakan alur `markdown-law`/`markdown-uu23`, bukan `add` PDF |

## Prinsip yang tidak boleh dilanggar

- **Tanpa teks karangan.** Registry hanya memuat teks dari naskah resmi.
- **Provenance wajib.** Setiap sumber: URL detail, sha256 PDF, sha256 markdown, tanggal.
- **Normalisasi terbatas.** Glyph OCR hanya dinormalisasi untuk *pencocokan penanda/rujukan*;
  teks pasal dan kutipan verbatim tidak diubah.
- **Perubahan lewat spec.** Jangan hardcode nomor UU, jumlah pasal, atau daftar pencabutan di kode.
- **Gerbang gagal = berhenti.** Exit code ≠ 0 berarti belum selesai.

## Keluaran

- `storage/legal/sources.json` — manifest sumber (sha256, URL, halaman, markdown).
- `storage/raw_documents/legal/` — PDF resmi + markdown berpenanda halaman.
- `storage/legal/registry.json` — pasal-level + `revocations` + `relations` + `coverage`.
- `references/relations.json` — edge `amends`/`alias_of` antar-hukum dengan provenance;
  `revokes` diturunkan dari `revocations`, `amended_by`/`revoked_by` dari inversnya.
- Laporan validasi di stdout; tidak menulis ke `scripts/`.

## Troubleshooting

- `ModuleNotFoundError: fitz` → jalankan dengan venv proyek.
- `jsonschema` tidak ada → `pip install jsonschema` di venv (tanpa sudo).
- `tidak ada layer teks` → naskah scan; gunakan OCR RunPod sesuai Protokol §13,
  lalu simpan hasil teks resmi sebelum menambah spec.
- `belum diimpor ke sources.json` → jalankan `add` untuk spec PDF tersebut.

## Referensi

- [`references/runbook.md`](references/runbook.md) — prosedur lengkap + checklist.
- [`references/schema/`](references/schema/) — skema spec, sources, registry.
- [`references/laws/`](references/laws/) — spec UU 23/2014, UUD 1945, UU 1/2022, UU 12/2011.
- `scripts/legal_source.py` — CLI.
- `scripts/legal_registry_build.py` — perakitan registry.
- `scripts/legal_specs.py` — gerbang ekspektasi/TOC.
