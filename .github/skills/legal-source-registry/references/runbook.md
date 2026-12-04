# Runbook — Menambah & Memverifikasi Sumber Hukum

Dokumen ini dipakai bersama `SKILL.md`. Semua perintah dari root repo
`/home/aseps/MCP` dengan `PY=/home/aseps/MCP/.venv/bin/python` dan
`SKILL=.commandcode/skills/legal-source-registry`.

## 0. Ringkasan alur

```
naskah resmi → spec JSON → add (dry-run → impor) → parse & tinjau
→ expectations → registry build → registry verify → pytest/verify_output
```

## 1. Siapkan naskah resmi

1. Cari naskah di portal resmi (BPK/JDIH). Catat **URL detail**.
2. Bila PDF tersedia, unduh ke `storage/raw_documents/legal/<slug>.pdf`.
3. Bila portal sedang maintenance dan PDF sudah ada di katalog resmi
   (`storage/documents/peraturan_bpk/<id>.pdf`), salin ke `raw_documents/legal/`
   dan catat di `catatan` spec bahwa `file_url` tidak tersedia. Jangan mengarang URL unduh.
4. Jangan mengubah berkas asli di katalog; salinan proyek yang dipakai.

## 2. Tulis spec

Lokasi: `references/laws/<law_id>.json`. Schema: `references/schema/law-spec.schema.json`.

Field minimum:

```json
{
  "law_id": "UU-12-2011",
  "jenis": "UU",
  "nomor": "12",
  "tahun": "2011",
  "judul": "Pembentukan Peraturan Perundang-undangan",
  "status": "diubah",
  "source": {
    "penerbit": "Badan Pemeriksa Keuangan RI (peraturan.bpk.go.id)",
    "detail_url": "https://peraturan.bpk.go.id/Details/39188/uu-no-12-tahun-2011",
    "local_path": "storage/raw_documents/legal/uu-12-2011.pdf",
    "path_root": "project",
    "variant": "Naskah resmi ...",
    "notes": "Asal berkas dan catatan mutu."
  },
  "parsing": {
    "format": "markdown-law",
    "heading_pattern": "^(?:pasal|pasa[1li\\]])\\s+(.+)$",
    "stop_markers": ["PENJELASAN", "ATURAN PERALIHAN", "ATURAN TAMBAHAN"],
    "body_cap": 6000
  },
  "expectations": {
    "pasal_count": 104,
    "required_pasal": ["1", "6", "102", "104"],
    "require_contiguous": true,
    "notes": "Batas batang tubuh/Penjelasan."
  }
}
```

Aturan:
- `path_root`: `project` untuk artefak proyek, `repo` untuk sumber di root repo
  (contoh UU 23/2014 memakai markdown di `storage/reports/`).
- `parsing.format`: `markdown-law` untuk naskah umum; `markdown-uu23` untuk heading
  `#### Pasal N`.
- `parsing.heading_pattern` dan `parsing.stop_markers` **dipakai parser**
  (`parse_law_markdown`). Untuk UU perubahan, batasi pola ke angka Romawi:
  `^(?:pasal)\s+([IVXLC]+)\s*$` — pasal bernomor di dalam Pasal I adalah kutipan
  hukum yang diubah, bukan pasal UU perubahan itu sendiri.
- `expectations` harus berasal dari batas naskah yang diperiksa, bukan dari hasil parser
  yang langsung dipercaya. Minimal: jumlah, pasal wajib, kontinuitas.
- Bila ada daftar isi resmi, tambahkan `toc_pasal` (daftar lengkap) agar gerbang menolak
  pasal hilang/berlebih.

## 3. Impor sumber

```bash
# pratinjau (wajib bila tidak memakai --download)
$PY $SKILL/scripts/legal_source.py add --spec $SKILL/references/laws/<law_id>.json \
  --sources <project>/storage/legal/sources.json \
  --project-root <project> --repo-root . --dry-run

# impor (tambahkan --download hanya bila berkas belum ada)
$PY $SKILL/scripts/legal_source.py add --spec $SKILL/references/laws/<law_id>.json \
  --sources <project>/storage/legal/sources.json \
  --project-root <project> --repo-root .
```

`add` menulis PDF (bila perlu), markdown berpenanda halaman, dan entri `sources.json`
dengan sha256 PDF + markdown. `--force` mengekstrak ulang markdown; jangan pakai `--all --force`
bila hanya satu sumber yang berubah (timestamp markdown sumber lain ikut berubah).

## 4. Periksa hasil parse

Periksa:
- `pasal_count` = jumlah di `expectations`.
- `missing_numeric` kosong (atau dijelaskan).
- pasal kunci berisi teks yang benar (bukan hanya penanda halaman).
- tidak ada teks Penjelasan/Lampiran yang bocor ke batang tubuh.
- `parse_audit.heading_ocr_variants` hanya berisi varian yang wajar.

Jika ada anomali:
1. Periksa batas Penjelasan/Lampiran (baris KAPITAL, bukan kata huruf kecil).
2. Periksa heading ganda akibat page break; isi harus masuk, bukan hilang.
3. Periksa ligatur/line break (`Undang- Undang`) untuk pencocokan rujukan.
4. Perbaiki parser/spec; **jangan** menurunkan `pasal_count` agar lolos.

## 5. Bangun & verifikasi registry

```bash
$PY $SKILL/scripts/legal_source.py registry build \
  --sources <project>/storage/legal/sources.json \
  --out <project>/storage/legal/registry.json \
  --project-root <project> --repo-root .

$PY $SKILL/scripts/legal_source.py registry verify \
  --registry <project>/storage/legal/registry.json \
  --sources <project>/storage/legal/sources.json \
  --project-root <project> --repo-root .
```

Bila spesifik proyek memakai katalog BPK, tambahkan
`--catalog-state <path> --catalog-pdf-dir <path>`.

## 6. Gerbang proyek

```bash
cd <project>
$PY -m pytest tests -q
$PY scripts/verify_output.py
$PY scripts/build_legal_registry.py
$PY scripts/run_semantic.py --merge-only
```

Semua harus exit 0. Untuk proyek paparan UU 23/2014, target repo:
`make legal-registry-check`.

## 7. Tabel kegagalan

| Pesan | Penyebab | Tindakan |
| :--- | :--- | :--- |
| `berkas tidak ada ... --dry-run` | PDF hilang, tanpa `--download` | Sediakan berkas atau setujui unduhan |
| `tidak ada file_url untuk diunduh` | Spec tidak punya URL, berkas hilang | Salin naskah resmi secara manual |
| `sha256 sumber berubah` | PDF berubah di disk | Investigasi; impor ulang eksplisit |
| `pasal_count ... != ...` | Batas parser/salah spec | Periksa Penjelasan/Lampiran/heading |
| `pasal numerik tidak kontinu` | Pasal terlewat | Cari heading rusak/varian OCR |
| `daftar isi ...` | `toc_pasal` tidak cocok | Perbaiki parser/spec, jangan hapus daftar |
| `pencabutan gagal` | Frasa/pasal sumber/target salah | Periksa teks Pasal sumber dan spec |
| `belum diimpor ke sources.json` | Sumber belum lewat `add` | Jalankan `add` untuk spec tersebut |

## 8. Checklist sebelum selesai

- [ ] Naskah berasal dari sumber resmi; URL detail tercatat.
- [ ] sha256 PDF dan markdown ada di `sources.json`.
- [ ] `pasal_count` cocok; tidak ada lubang numerik yang tak dijelaskan.
- [ ] Pasal kunci diperiksa manual.
- [ ] `revocations` (bila ada) memakai kutipan verbatim dan daftar target yang benar.
- [ ] `registry verify`, `pytest`, dan `verify_output.py` lolos.
- [ ] Dokumentasi cakupan diperbarui.
