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
$V scripts/build_geometry.py            # L1 spasial: bbox, tipografi, sel tabel, kolom, konflik urutan baca
$V scripts/build_layout.py              # L1+ model tampilan: region, arketipe, edge konektor, order_mode
$V scripts/render_layout.py             # render template arketipe + skor kemiripan (Chromium; --no-measure tanpa DOM)
$V scripts/build_structured_md.py       # B1 markdown terstruktur (derived) + gerbang token/unit
$V scripts/ab_structured.py             # B2 A/B extracted vs structured (numerik, kutipan L3, retrieval, verifikasi)
$V scripts/build_context_export.py      # ekspor konteks RAG dari structured (manifest + pages.jsonl)
$V scripts/compare_l3_sample.py --baseline <dir>  # bandingkan kartu L3 lama vs sampel
$V scripts/build_structured_plain.py    # view teks polos structured untuk eksperimen L3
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
$V scripts/build_pointers.py --only <slug> --pages 4,10,11  # L4 pointer: dry-run per halaman
$V scripts/build_pointers.py --all --apply --coverage storage/reports/pointers.md  # L4 produksi
$V scripts/build_pagemodel_v2.py --all                    # PageModel v2 shadow (dry-run: skema + cakupan)
$V scripts/build_pagemodel_v2.py --all --apply            # tulis storage/pagemodel-v2/ + laporan
$V scripts/match_pagemodel_v2.py --apply                  # cocokkan identitas v1 <-> v2 (laporan)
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
12. `storage/geometry/` memuat 17 berkas JSON dengan `sha256` sumber ekstraksi (bukan PDF
    pasangan): bbox blok/baris, ukuran & tebal/miring/warna per baris, bbox sel tabel, kolom,
    serta halaman berkonflik urutan baca; `storage/reports/geometry.md` merangkumnya. Alat
    review `storage/diff/` menampilkan kotak spasial **read-only**: tidak ada kontrol untuk
    menggeser, mengubah, atau mengoreksi data; semua perbaikan tetap dilakukan di engine lalu
    artefak dibangkitkan ulang.
13. `storage/layout/` memuat 17 JSON model tampilan: region judul/badan/kaki, arketipe
    (TABLE, CARD_GRID, RELATION_CARDS, SIDEBAR_LIST, HIERARCHY, PROCESS_FLOW, DIAGRAM, …),
    mode urutan, band baris, edge konektor, keyakinan, dan alternatif;
    `storage/reports/layout.md` merangkum sebaran dan keterbatasannya. Label di sini adalah
    **laporan**, bukan perubahan teks; penyusunan ulang markdown baru masuk Level B.
14. `templates/layout/` merender 311 halaman ke `storage/render/<slug>/pNNN.html` memakai
    template arketipe (table, relation_cards, cards, sidebar, hierarchy, flow, centered, text)
    dengan kontrak slot dan fallback tercatat. Halaman yang tetap berskor di bawah ambang WARN
    dirender ulang dengan `poster.html.j2` (posisi absolut dari bbox sumber) dan hanya dipakai
    bila verbatim 100% serta skornya lebih tinggi; pilihan itu dicatat per halaman. Gambar
    sumber berjenis figure/scan/icon di-crop ke `storage/render/<slug>/assets/` beserta
    manifest sha256; `background`/`template` dilewati agar tidak menutupi teks.
    `storage/reports/similarity.{json,md}` memuat dua sumbu terpisah: **verbatim** (wajib 100%
    identik; diuji dari HTML, bukan dari konteks) dan **kemiripan layout** (diukur dari DOM
    Chromium terhadap geometri sumber). Tidak ada kontrol manual di halaman hasil render;
    penyimpangan menjadi bahan override per dokumen.
15. `storage/structured/<slug>.md` (B1) adalah **lapisan turunan** dari geometri + layout:
    urutan baca, tabel dari sel, kartu relasi, sidebar, hierarki, dan alur. `storage/extracted/`
    tidak diubah; lampiran OCR/Vision disalin apa adanya dan frontmatter asli ditambah hash
    provenance. Gerbang: setiap unit teks/sel tepat satu kali dan multiset token markdown
    identik dengan geometri; laporan `storage/reports/structured.md` mencatat perubahan urutan
    serta konflik yang belum tertangani.
16. `storage/reports/ab-structured.md` (B2) membandingkan `extracted` vs `structured` pada
    gerbang numerik, cakupan/kesinambungan kutipan kartu L3, retrieval BM25 (dokumen,
    halaman, jendela), integritas hash, dan `verify_output.py`. Bagian **label adil**
    memetakan ulang halaman kartu dari geometri sumber dan menjalankan retrieval embedding
    `nomic-embed-text`, sehingga tidak bias ke atribusi halaman lama. Keputusan
    `SIAP_SEBAGAI_LAPISAN` berarti aman dipakai sebagai lapisan turunan; keputusan
    `Promosi ke engine` hanya `SIAP` bila metrik label adil tidak turun lebih dari 1%.
17. Integrasi konteks: `common.context_path()` default **`normalized`** untuk L3
    (`build_semantic_seed.py`, `run_semantic.py`, `build_number_review.py`).
    `PAPARAN_CONTEXT_SOURCE=structured|extracted|auto` tersedia untuk eksperimen; `auto`
    memilih structured bila ada. Default tetap normalized karena sampel L3 structured
    menurunkan kepadatan kutipan (21→16) meski temuan turun (8→6).
    `build_context_export.py` menulis `storage/context/manifest.json` + `pages.jsonl`
    dari `structured` (satu baris per halaman berteks; halaman citra tanpa teks tidak
    diekspor) untuk RAG. `storage/extracted/` tetap arsip kanonik; `build_index.py`
    tetap memakai `normalized`.
18. `storage/reports/l3-structured-sample.md` (sampel L3) membandingkan 10 kartu lama vs
    kartu yang dibangun dari structured: status, temuan, kelengkapan, cakupan kutipan, dan
    nilai data. Kartu sampel disimpan di `storage/semantic-structured-sample/`; kartu
    produksi di `storage/semantic/` dipulihkan ke baseline setelah eksperimen.
19. `storage/structured-plain/` adalah view teks polos `structured` (tanpa pipa tabel/
    markdown) untuk eksperimen L3; dibuat oleh `build_structured_plain.py`. Sampel 5 halaman
    menghasilkan temuan 3→4, kutipan diterima 15→12 (total 17→13; 2 lebih baik, 1 campuran,
    2 lebih buruk), sehingga **L3 tetap default `normalized`**. Bukti:
    `storage/reports/l3-plain-sample.md`, kartu `storage/semantic-plain-sample/`.
20. Seed L3 menyuntikkan **arketipe layout + order_mode + judul dari region judul geometri**
    ke prompt (`build_semantic_seed.py`, `semantic_lib.build_prompt`). Sampel 5 halaman yang
    sama: kutipan diterima 15→17 (total 17→24), error/warning tetap 0, temuan INFO parafrase
    naik 3→8 (2 lebih baik, 1 campuran, 2 lebih buruk). Perubahan ini dipertahankan karena
    menambah bukti verbatim tanpa menambah error/warning. Bukti:
    `storage/reports/l3-layout-sample.md`, kartu `storage/semantic-layout-sample/`.
21. L4 pointer: `storage/pointers/` memuat 17 JSONL (satu baris per butir `data`/`kutipan`,
    tervalidasi `schema.json`) + `policy.json` + `baseline-b1.json`;
    `storage/reports/pointers.md` memuat cakupan per dokumen dan manifest sha256;
    `build_pointers.py --all --apply` dua kali menghasilkan sha256 identik; setiap residual
    berstatus eksplisit dan tercakup baseline; L0–L3 tidak berubah. **Pointer bukan verdict** —
    nilai yang cocok ke label sumbu tetap salah konteks, dan residual B1 tetap terpisah.
22. PageModel v2 (shadow): `storage/pagemodel-v2/<slug>.json` memuat 17 dokumen / 311 halaman,
    valid terhadap `storage/pagemodel-v2/schema.json`, setiap `node_id` dapat dihitung ulang dari
    `(source_fingerprint, page, node_type, struct_path)`, `reading_order` identik dengan himpunan
    leaf, dan setiap unit verbatim geometri (`block:{id}`, `cell:{t}:{r}:{c}`) hadir tepat satu
    kali; `build_pagemodel_v2.py --all --apply` dua kali menghasilkan sha256 identik;
    `storage/reports/pagemodel-v2.md` + `.json` merangkum manifest; `check_pagemodel()` di
    `verify_output.py` menjaga invarian tersebut; `storage/reports/identity-v2-match.md`
    membuktikan butir `NO_REGION` v1 naik ke `PROMOTED` tanpa pasangan palsu `NEW`+`MISSING`.
    Fase ini **belum** mengalihkan pembaca mana pun (structured/render/L3/L4) ke PageModel v2.
