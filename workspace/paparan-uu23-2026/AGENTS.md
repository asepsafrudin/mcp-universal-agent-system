# AGENTS.md — Proyek Bahan Paparan UU 23/2014 2026

Aturan lokal di dalam `workspace/paparan-uu23-2026`. Aturan workspace root
(`/home/aseps/MCP/AGENTS.md`) tetap berlaku dan tidak diulang di sini.

## Ruang lingkup

Proyek ini **hanya** menguji maturitas engine ekstraksi pada 17 bahan paparan revisi
UU 23/2014 dan membangun indeks hasilnya. Proyek ini **bukan** tempat analisis substansi
kebijakan; analisis yuridis berada di `workspace/evaluasi-uu23-2014`.

## Batas direktori

- `scripts/` dan `tests/` — kode. Jangan menaruh hasil ekstraksi di sini.
- `storage/extracted/` — `<slug>.md` hasil ekstraksi, `<slug>.meta.json` sidecar.
- `storage/indexes/` — indeks per dokumen.
- `storage/reports/` — laporan maturitas dan fidelity.
- `storage/raw_documents/legal/` — PDF resmi + markdown sumber hukum (UUD 1945, HKPD,
  UU 12/2011, Perpres 141/2024, Permenko Polkam 6/2024); provenance (sha256, URL, tanggal)
  di `storage/legal/sources.json`.
- `manifests/sumber.json` — inventaris sumber (path, sha256, ukuran, ekstensi).
- `INDEX.md` — indeks master, satu-satunya berkas deliverable di root.

## Sumber bahan

- Sumber dibaca dari symlink `workspace/bahan-paparan-uu23` → folder Downloads pengguna.
- Berkas sumber **tidak boleh** disalin, diubah, atau dihapus. Hanya dibaca.
- PDF yang berpasangan nama dengan PPTX di folder sumber hanya dipakai untuk **tampilan
  diff**; pipeline tetap memproses 17 berkas (PPTX sebagai sumber resmi).
- Symlink bersifat sementara; hapus pada akhir pekerjaan bila diminta.

## Perintah kanonik

```bash
V=/home/aseps/MCP/.venv/bin/python
$V scripts/convert_pptx.py              # PPTX -> PDF turunan (provenance + token gate)
$V scripts/run_extraction.py            # ekstraksi (lewati yang sudah ada)
$V scripts/run_extraction.py --force    # ekstraksi ulang
$V scripts/fidelity_checks.py           # cek independen + verdict
$V scripts/normalize_structure.py       # tampilan struktural storage/normalized/
$V scripts/detect_figures.py            # tandai halaman bergrafik (figures.json)
$V scripts/build_elements.py            # L2: arketipe halaman, scan tempelan, pasangan callout
$V scripts/numeric_gate.py              # gerbang numerik (4 kategori + rekonsiliasi)
$V scripts/audit_claims.py --insight <file.md>  # audit klaim eksternal vs L0
$V scripts/build_legal_sources.py               # impor sumber resmi (spec-driven) + sources.json
$V scripts/build_legal_registry.py              # registry hukum (UU 23, UUD 1945, HKPD, UU 12/2011)
$V scripts/build_semantic_seed.py --only <slug> # seed L3 per halaman (deterministik)
$V scripts/run_semantic.py --only <slug> --pages 4,5,8 --endpoint <id>  # kartu L3 (model)
$V scripts/run_semantic.py --merge-only         # gabung anomali deterministik, tanpa model
$V scripts/build_l3_digest.py                   # digest L3 (status terverifikasi/draft)
$V scripts/build_number_review.py               # antrean review angka L3 (report-only)
$V scripts/build_index.py               # INDEX.md + indeks per dokumen (dari normalized)
$V scripts/verify_output.py             # verifikasi silang manifest/INDEX/verdict
$V scripts/build_page_diff_html.py      # alat review visual (storage/diff/index.html)
$V -m pytest tests -q                   # unit test
make -C /home/aseps/MCP legal-registry-check  # paket skill + spec + registry + test
make -C /home/aseps/MCP reference-check       # audit rujukan L0/L3 (report-only)
```

## Catatan operasional tooling (pelajaran sesi 2026-10-23)

Kendala yang muncul **bukan** cacat MCP server, melainkan lapisan harness/izin/aset:

- `shell_command` punya `timeout` (default 30.000 ms, maksimal 600.000) dan
  `run_in_background`; bila pemanggilan tidak membawanya, perintah panjang terpotong di
  30 detik. Untuk tugas >30 detik: pakai `timeout` besar, atau jalankan `nohup ... &`
  lalu poll berkas log di panggilan terpisah. Jangan memakai `sleep N` (≥2 detik) sebagai
  penunggu.
- `read_file` mendukung `offset`/`limit`; bila jendela tidak sesuai, gunakan
  `grep` atau `sed -n` lewat shell, jangan mengulang panggilan yang sama.
- Beberapa perintah patch (heredoc `python - <<'PY'`) bisa ditolak lapisan izin. Utamakan
  `edit_file`/`write_file`; bila perlu banyak penggantian, pecah menjadi beberapa edit kecil.
- `codemode` bisa gagal karena aset ekstensi tidak lengkap
  (`ENOENT … emscripten-module.wasm`). Jangan jadikan jalur kritis; gunakan skrip Python biasa.
- Endpoint RunPod sering berganti: selalu baca endpoint/kunci dari `config/env` saat
  dipanggil. Untuk endpoint vision yang path OpenAI-nya 502, pakai job API `/run` +
  `/status`. Model Qwen2.5-VL 7B ber-context 4096 → perkecil citra (`--max-side 1200`).
- `artifact_publish` bisa tidak tersedia/ditolak; HTML tetap disimpan lokal di
  `storage/reports/` dan `storage/diff/`.

## Definisi selesai

1. `manifests/sumber.json` memuat 17 berkas dengan sha256.
2. Setiap dokumen punya `<slug>.md` + `<slug>.meta.json`.
3. `storage/reports/fidelity.json` memberi verdict PASS/WARN/FAIL per dokumen.
4. `INDEX.md` konsisten dengan berkas di `storage/extracted/` (jumlah, hash, verdict).
5. `pytest tests -q` hijau.
6. `storage/normalized/` memuat 17 berkas, dan `normalize_structure.py` menyatakan semua
   transformasi lossless (token identik).
7. `storage/legal/registry.json` ada, `UU-23-2014` memuat 411 pasal.
8. `storage/elements/` memuat 17 berkas JSON L2 (arketipe halaman, klasifikasi gambar,
   pasangan gambar↔callout) dan `storage/reports/elements.md` terbarui.
9. `storage/legal/sources.json` memuat sumber resmi (UUD 1945, HKPD, UU 12/2011, UU 15/2019,
   UU 13/2022, Perpres 141/2024, Permenko Polkam 6/2024) dengan sha256, URL, dan tanggal;
   registry memuat `UUD-1945` (72 pasal), `UU-1-2022` (193 pasal + `revocations` Pasal 189),
   `UU-12-2011` (104 pasal + `revocations` Pasal 102), `UU-15-2019` (2 pasal: I–II),
   `UU-13-2022` (2 pasal: I–II), `PERPRES-141-2024` (55 pasal + `revocations`
   Pasal 54), dan `PERMENKO-6-2024` (355 pasal; Pasal 68 = fungsi Asdep Desentralisasi).
   Spesifikasi/gerbang berasal dari skill `legal-source-registry`, bukan konstanta skrip proyek.
   Katalog memuat override `PERPPU-2-2022` (ditetapkan menjadi UU 6/2023).
10. `make legal-registry-check` lolos: kemasan skill (frontmatter/mirror), validasi spec,
    `registry verify`, `pytest`, dan `verify_output.py`.
11. `make reference-check` menghasilkan `storage/reports/reference-validation.{md,json}`;
    errata di `storage/legal/errata.json` dan aturan konteks di
    `storage/legal/context-rules.json` diterapkan; ERROR (pasal tidak ada pada hukum pasti)
    ditindaklanjuti, WARNING ditinjau.
