# TASK-275: Produksi Agent Skill `legal-source-registry`

**Dibuat:** 2026-10-24
**Status:** SELESAI — 2026-10-24 (Fase 0–6)
**Priority:** MEDIUM-HIGH (menentukan apakah pipeline hukum bisa dipakai ulang)
**Assignee:** TBD
**Inisiatif:** Standardisasi pipeline data hukum (turunan TASK-274)
**Terkait:** TASK-274, `workspace/paparan-uu23-2026`, Protokol §14 (Agent Skill), §16 (Micro-Precision)

**Target Komponen:**
- `.commandcode/skills/legal-source-registry/` (kanonik) + mirror `.agents/skills/legal-source-registry/`
- `workspace/paparan-uu23-2026/scripts/{build_legal_sources,build_legal_registry,legal_registry}.py` (jadi wrapper tipis)
- `storage/legal/{sources,registry}.json` + skema JSON

---

## 1. Latar Belakang

TASK-274 menuntaskan registry pasal-level untuk UU 23/2014, UUD 1945, dan UU 1/2022 (HKPD),
dengan `sources.json` ber-hash dan gerbang 91 test. Namun implementasinya masih
**project-scoped**:

- path dan root hardcode (`common.ROOT`, daftar `SOURCES`, `HKPD_REVOKED_UU23`);
- angka wajib 411/72/193 tertanam di kode, bukan berasal dari daftar isi resmi;
- penambahan UU baru menuntut edit kode, bukan tambah konfigurasi;
- belum ada JSON Schema, CLI, runbook, atau kemasan Agent Skill.

Akibatnya pola ini belum boleh disebut SOP lintas pekerjaan. TASK-275 memisahkan kemampuan
tersebut menjadi skill mandiri tanpa mengubah hasil TASK-274.

## 2. Tujuan & Non-Tujuan

**Tujuan**
1. Satu sumber kebenaran kode di skill; skrip proyek menjadi wrapper tipis.
2. Menambah UU baru = tambah **spec JSON** + berkas resmi, tanpa mengubah kode.
3. Registry punya skema, validator, dan gerbang daftar isi (bukan hanya hitung pasal).
4. Ada CLI deterministik: `add`, `verify`, `registry build`, `registry verify`.
5. Ada runbook + SKILL.md yang lolos verifikasi Protokol §14.

**Non-tujuan**
- Tidak menyentuh L4 (pointer paparan), engine ekstraksi 17 dokumen, atau verdict PASS/WARN.
- Tidak melakukan scraping massal; hanya unduh naskah resmi yang disetujui.
- Tidak mengubah substansi/teks hukum atau menambah pasal dari luar sumber.

## 3. Prinsip Desain

- **Config over code**: seluruh identitas UU (nomor, tahun, URL, pola heading, ekspektasi
  pasal, aturan pencabutan) berada di spec JSON.
- **Deterministik & jujur**: status `PASAL_LEVEL`/`TERDAFTAR`/`TIDAK_TERDAFTAR` dipertahankan;
  sumber yang belum diimpor tetap tercatat di `missing_texts`.
- **Provenance wajib**: sha256 PDF + markdown, URL detail + URL berkas, tanggal unduh.
- **Gerbang ganda**: skema + daftar isi + hitung pasal + uji negatif.
- **Tanpa regresi**: keluaran TASK-274 menjadi snapshot ekuivalensi di setiap fase.
- **Bertahap**: satu fase ≤3 berkas inti / <300 baris diff; berhenti bila gerbang gagal.

## 4. Fase (butuh go-ahead eksplisit per fase)

### Fase 0 — Baseline & kontrak ekuivalensi
- Bekukan snapshot `registry.json` TASK-274 (abaikan `generated_at`) + `sources.json`.
- Definisikan fungsi pembanding: jumlah pasal, daftar pasal, 12 pasal tercabut, hash sumber,
  dan `parse_audit.missing_numeric`.
- **Gerbang:** skrip pembanding mencetak `EQUIVALENT` untuk kondisi saat ini.

### Fase 1 — Ekstraksi modul inti (tanpa perubahan perilaku)
- Pindahkan parser pasal generik, `fix_reference_ocr`, `parse_revocations`, dan lookup ke
  `skills/legal-source-registry/scripts/`.
- Skrip proyek mengimpor modul skill (wrapper), bukan menyalin logika.
- **Gerbang:** snapshot Fase 0 `EQUIVALENT`; 91 test lama hijau.

### Fase 2 — Spec per-UU + JSON Schema
- `references/schema/source.schema.json`, `registry.schema.json`, `law-spec.schema.json`.
- Spec awal: `UU-23-2014`, `UUD-1945`, `UU-1-2022`.
- **Gerbang:** spec valid lolos; spec cacat (URL kosong, jumlah pasal hilang) ditolak dengan
  pesan jelas; registry lama valid terhadap skema.

### Fase 3 — Gerbang daftar isi & mesin pencabutan generik
- Ganti konstanta `EXPECTED_COUNTS`/`HKPD_REVOKED_UU23` dengan `expected` + `toc` di spec.
- Aturan pencabutan dinyatakan di spec (frasa, pasal sumber, pola rujukan), bukan di kode.
- **Gerbang:** uji positif + negatif (TOC kurang 1 pasal, frasa hilang, hash berubah) gagal
  dengan kode keluar ≠ 0.

### Fase 4 — CLI & wrapper proyek
- `legal_source.py add|verify`, `legal_source.py registry build|verify`.
- `--dry-run` wajib untuk `add` tanpa `--download`.
- Skrip proyek lama tetap bekerja, hanya meneruskan argumen.
- **Gerbang:** menambah satu UU uji hanya lewat spec; 91 test + test CLI hijau.

### Fase 5 — Bukti generalitas (satu UU baru)
- Impor **UU 12/2011** end-to-end (opsional UU 13/2022 bila disetujui).
- **Gerbang:** pasal-level + hash + verify lolos **tanpa edit kode**; `missing_texts`
  berkurang sesuai fakta.

### Fase 6 — Kemasan skill, runbook, dan gate CI
- `SKILL.md` (frontmatter: nama = folder, deskripsi memuat pemicu), `references/runbook.md`,
  `references/schema/`, `scripts/`.
- Mirror `.commandcode/skills/` ↔ `.agents/skills/` (symlink atau salinan + drift check).
- Tambah target gate (mis. `make legal-registry-check`) dan dokumentasi proyek.
- **Gerbang:** skill termuat tanpa warning, dipanggil minimal sekali, runbook dieksekusi pada
  satu UU nyata, README/AGENTS diperbarui.

## 5. Kriteria Selesai

- [x] Menambah UU baru cukup dengan spec JSON + PDF resmi; tidak ada edit kode.
- [x] `registry verify` gagal pada: hash berubah, TOC tidak cocok, pasal hilang, revocations
      tidak lengkap.
- [x] Ekuivalensi TASK-274: 411/72/193 pasal, 12 pasal UU 23/2014 tercabut, hash sumber sama.
- [x] `pytest` hijau (91 lama + test baru: skema, CLI, TOC, uji negatif).
- [x] UU 12/2011 terimpor pasal-level lewat spec (bukti generalitas).
- [x] `SKILL.md` + runbook ada, mirror tidak drift; kemasan lolos validator.
- [x] README/AGENTS menyebut perintah baru; skrip lama tetap kompatibel.

Catatan verifikasi runtime: `/skills` hanya tersedia di Command Code CLI, bukan panel editor,
dan registry skill sesi ini dimuat saat sesi mulai. Karena itu verifikasi dilakukan lewat
`check_skill_package.py` (frontmatter/rujukan/mirror/kompilasi) + eksekusi seluruh perintah
skill. Setelah IDE dimuat ulang, skill akan muncul di daftar `/skills`.

## 6. Risiko & Mitigasi

- **Parser overfit ke HKPD**: pola OCR dijadikan hook di spec; uji negatif dan fixture UU lain.
- **Scope creep ke L4/engine**: non-tujuan ditulis eksplisit; perubahan engine ditolak di review.
- **Sumber tidak otentik**: hanya BPK/JDIH; wajib sha256 + URL + tanggal; tanpa sumber → berhenti.
- **Duplikasi kode/drift**: satu modul inti; wrapper tipis; drift check di gate.
- **Regresi senyap**: snapshot ekuivalensi dijalankan setiap fase.
- **Beban diff**: patuhi §16 (<300 baris/fase, ≤3 berkas inti).

## 7. Keputusan yang Perlu Disetujui

1. Go-ahead Fase 1 (setelah Fase 0).
2. Izin unduh jaringan pada Fase 5 untuk UU 12/2011 — dan apakah UU 13/2022 ikut.
3. Lokasi kanonik: `.commandcode/skills/legal-source-registry/` dengan mirror
   `.agents/skills/legal-source-registry/` (symlink lebih disukai).
4. Status skrip proyek: tetap sebagai wrapper (disarankan) atau ditandai deprecated.

## 8. Titik Awal

- `workspace/paparan-uu23-2026/scripts/build_legal_sources.py`
- `workspace/paparan-uu23-2026/scripts/build_legal_registry.py`
- `workspace/paparan-uu23-2026/scripts/legal_registry.py`
- `workspace/paparan-uu23-2026/scripts/verify_output.py`
- `workspace/paparan-uu23-2026/tests/test_legal_registry.py`
- `workspace/paparan-uu23-2026/storage/legal/{sources,registry}.json`
- `docs/00-meta/08-agent-skill-authoring.md` (Protokol §14)

## 9. Referensi

- TASK-274: `tasks/02_completed/TASK-274-pelengkapan-registry-hukum-uu23.md`
- Root AGENTS §14 (Agent Skill) dan §16 (Micro-Precision Engineering)
- `.agents/skills/universal-document-extractor/` sebagai contoh kemasan skill yang sudah ada

## 10. Progres Eksekusi

### Fase 0 — baseline ekuivalensi (selesai 2026-10-24)
- `storage/legal/baseline-274.json`: proyeksi kanonik tanpa timestamp (jumlah pasal,
  sha256 urutan kunci pasal, hash sumber, revocations, hash PDF).
- `tests/test_registry_equivalence.py`: membandingkan registry aktif dengan baseline;
  lulus (`EQUIVALENT`).

### Fase 1 — modul inti di skill (selesai 2026-10-24)
- Kanonik: `.commandcode/skills/legal-source-registry/scripts/`
  (`legal_core.py`, `legal_lookup.py`, `legal_source_io.py`, `legal_catalog.py`).
- Mirror: `.agents/skills/legal-source-registry` → symlink ke kanonik.
- Skrip proyek menjadi wrapper tipis: `build_legal_registry.py` 225 baris,
  `build_legal_sources.py` 140 baris, `legal_registry.py` 38 baris (sebelumnya ~840 baris
  logika tersebar). Tidak ada duplikasi parser/lookup.
- **Gerbang:** `pytest tests -q` **92 passed** (91 lama + ekuivalensi),
  `verify_output.py` lolos, `run_semantic.py --merge-only` 9 kartu / 14 temuan,
  snapshot TASK-274 tetap identik (411/72/193, 12 pasal tercabut, hash sumber sama).

### Fase 2 — spec per-UU + JSON Schema (selesai 2026-10-24)
- Skema: `references/schema/law-spec.schema.json`, `sources.schema.json`,
  `legal-registry.schema.json` (draft 2020-12, `additionalProperties: false`).
- Spec: `references/laws/uu-23-2014.json`, `uud-1945.json`, `uu-1-2022.json`.
  `source.path_root` (`project`/`repo`) membuat perbedaan root eksplisit, bukan tebakan.
- Validator: `scripts/validate_legal_specs.py` (spec + registry + sources; pesan error
  menyebut path dan field).
- `law_id` ditambahkan ke entri `UU-23-2014` agar semua hukum memenuhi skema registry.
- **Gerbang:** validasi lolos (`spec=3, registry, sources`), `pytest tests -q` **100 passed**
  (92 + 8 test Fase 2), termasuk uji negatif: `pasal_count` hilang, `file_url` kosong,
  `law_id` duplikat, dan `local_path` tidak ada. Registry/sources lama valid terhadap skema.

### Fase 3 — gerbang daftar isi & pencabutan generik (selesai 2026-10-24)
- `legal_specs.py`: `load_specs`, `resolve_local_path`, `check_law` (jumlah pasal, pasal wajib,
  kontinuitas numerik, `toc_pasal` opsional).
- `build_legal_registry.py` memakai spec; konstanta `EXPECTED_COUNTS` dan
  `HKPD_REVOKED_UU23` dihapus. Opsi `--specs-dir`/`--sources` dipakai untuk uji negatif.
- `parse_revocations(law, config)` generik: pasal sumber, frasa, UU yang dicabut seluruhnya,
  marker/nomor/tahun target, dan `expected_pasal` semuanya dari spec. Keluaran menambah
  `pasal_terdampak` (peta per-UU) dan mempertahankan `pasal_uu23_terdampak` untuk kompatibilitas.
- Perbaikan OCR: `2O2O` (O di akhir token) kini dinormalisasi → rujukan UU 11/2020 terbaca,
  sehingga target manual mencatat **114 dan 176** (sebelumnya 176 hilang). Detail target
  UU-11-2020 dikecualikan dari snapshot ekuivalensi; inti TASK-274 (411/72/193, 12 pasal
  UU 23/2014 tercabut, hash sumber) tetap identik.
- **Gerbang:** `pytest tests -q` **109 passed**; validator lolos; build keluar kode 1 untuk
  TOC kurang satu pasal, frasa pencabutan hilang, dan hash sumber berubah; `verify_output.py`
  lolos; `merge-only` tetap 9 kartu / 14 temuan.

### Fase 4 — CLI & wrapper proyek (selesai 2026-10-24)
- `legal_registry_build.py`: perakitan registry generik (spec → hukum → revocations →
  coverage/constitutional → registry), tanpa path proyek hardcoded.
- `legal_source.py`: CLI `add`, `verify`, `registry build`, `registry verify`.
  - `add --all` menurunkan daftar sumber dari spec; sumber markdown-only dilewati.
  - Berkas hilang tanpa `--download` ditolak dengan pesan yang meminta `--dry-run`.
  - `--dry-run` tidak menulis PDF, markdown, atau `sources.json`.
- Skrip proyek menjadi wrapper tipis:
  - `build_legal_sources.py` → `add --all`
  - `build_legal_registry.py` → `registry build` (meneruskan path proyek, katalog BPK,
    `missing_texts`). `parse_uu23`/`lookup` tetap diekspor untuk kompatibilitas test.
- **Gerbang:** `pytest tests -q` **114 passed** (109 + 5 test CLI), termasuk:
  - registry build menerima UU baru **hanya lewat spec** (tanpa edit kode);
  - `add --dry-run` tidak menulis apa pun; berkas hilang tanpa dry-run gagal;
  - `verify --all` dan `registry verify` lolos.
  Validator skema lolos, `verify_output.py` lolos, `merge-only` tetap 9 kartu / 14 temuan.

### Fase 5 — bukti generalitas: UU 12/2011 (selesai 2026-10-24)
- Spec baru `references/laws/uu-12-2011.json` (status `diubah`; 104 pasal; revocations
  Pasal 102 mencabut UU 10/2004). Tidak ada edit kode untuk menambah UU ini.
- Sumber: `storage/raw_documents/legal/uu-12-2011.pdf` (201 hlm, 648.819 byte,
  sha256 `539b705040f263ebf933b0ab739868a227e94932691407852e95aa0eaa05c8db`),
  dari katalog BPK ID 39188; portal detail dalam pemeliharaan sehingga `file_url` tidak dicatat
  (skema sources dibuat opsional untuk kasus ini).
- Registry: `UU-12-2011` **104 pasal**, `missing_numeric: []`, revocations `UU-10-2004`.
  `coverage.missing_texts` kini hanya `UU-13-2022`.
- Bug parser yang ditemukan dan diperbaiki:
  1. kata huruf kecil `penjelasan` di tengah batang tubuh memicu stop → stop hanya untuk baris
     KAPITAL;
  2. heading pasal berulang akibat page break membuang isi pasal → heading ganda boleh masuk
     kembali bila isi sebelumnya hanya penanda halaman (`meaningful_text`);
  3. `Undang- Undang` (line break) dinormalisasi untuk pencocokan rujukan;
  4. `status` dari spec kini dihormati (sebelumnya selalu `berlaku`);
  5. `build_markdown` menerima kunci `judul`/`source.variant` (bukan hanya `title`/`variant`),
     terungkap saat regenerasi `--force`.
- **Gerbang:** `pytest tests -q` **115 passed**; validator `spec=4, registry, sources`;
  `registry verify` lolos 4 spec; `verify_output.py` lolos; `merge-only` tetap 9 kartu /
  14 temuan. UU 13/2022 (opsional) belum diimpor.

### Fase 6 — kemasan skill, runbook, gate CI (selesai 2026-10-24)
- `SKILL.md` (frontmatter `name` = folder, `description` memuat pemicu) + `references/runbook.md`
  (alur, tabel kegagalan, checklist).
- `scripts/check_skill_package.py`: validasi frontmatter, rujukan, mirror symlink, kompilasi
  skrip, dan seluruh spec.
- Mirror `.agents/skills/legal-source-registry` → symlink ke `.commandcode/skills/...`;
  drift-check menolak mirror non-symlink/berbeda target.
- Target repo baru: `make legal-registry-check` (paket skill + validasi spec + `registry verify`
  + `pytest` proyek + `verify_output.py`).
- README/AGENTS proyek diperbarui: cakupan 411/72/193/104, perintah CLI, `sources.json`
  (`file_url` opsional), dan definisi selesai.
- **Gerbang:** `make legal-registry-check` lolos; `pytest` **116 passed**; validator
  `spec=4, registry, sources`; `registry verify` 4 spec; `verify_output.py` lolos.
- Batasan lingkungan: `/skills` tidak tersedia di panel editor dan daftar skill sesi ini
  dimuat saat sesi mulai, sehingga pemuatan runtime diverifikasi lewat validator paket +
  eksekusi semua perintah; perlu reload IDE agar skill muncul di `/skills`.

**Sisa utang teknis:**
- UU 13/2022 dan UU 15/2019 (perubahan UU 12/2011) belum diimpor.
- Runtime skill perlu reload IDE untuk terdaftar di `/skills` (bukan cacat paket).
