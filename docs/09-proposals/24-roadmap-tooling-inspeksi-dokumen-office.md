# 24 — Roadmap Tooling Inspeksi Dokumen Office (docx_inspect, docx_diff, pdf_geometry)

> **Status:** **Selesai dan diimplementasikan** (Fase 0–6, 1 Desember 2026). Dokumen ini adalah catatan implementasi, bukan rencana aktif.
> **Penulis:** Sesi penyusunan Nota Dinas IRH 2027 (1 Desember 2026)
> **Klasifikasi:** Pengembangan MCP Office Server (`servers/office`)

## Status Dokumen dan Rujukan Normatif

Sesuai model SSOT pada [`25-rencana-konsolidasi-repo-dan-single-source-of-truth.md`](./25-rencana-konsolidasi-repo-dan-single-source-of-truth.md), dokumen ini **bukan norma aktif** dan tidak boleh dijadikan dasar perubahan baru tanpa persetujuan. Konten normatifnya berada di:

| Fakta | Sumber kanonik |
|---|---|
| Aturan format/penomoran nota dinas | [`docs/00-meta/05-pattern-nota-dinas-laporan.md`](../00-meta/05-pattern-nota-dinas-laporan.md) §3, §5, §6, §7 |
| Prosedur agen (audit, verifikasi kanon, deliverable) | [`.agents/skills/nd-laporan-generator/SKILL.md`](../../.agents/skills/nd-laporan-generator/SKILL.md) |
| Kanal operasi server | [`docs/generated/mcp-stack.md`](../generated/mcp-stack.md) §Kanal Operasi |
| Audit format DOCX (CLI) | `scripts/ops/lint_naskah_docx.py` + `make naskah-check` |
| Logika inspeksi bersama | `servers/office/tools/docx_audit.py` |

**Bukti runtime saat penutupan (1 Desember 2026):** office aktif dengan **26 tools** (termasuk ketiga tool baru), `make status` melaporkan **11/11 healthy**, dan `make gate` **exit 0**. Orchestrator yang sebelumnya dicatat timeout sudah dinormalisasi melalui ambang health per-server (`health_timeout_seconds: 120`, `health_probe_timeout_seconds: 90`).

**Catatan konsolidasi:** bila Fase 1 proposal 25 (freeze) diberlakukan, pekerjaan dokumen ini sudah selesai sehingga tidak terkena freeze; perubahan lanjutan pada tool/skill harus melalui persetujuan terpisah. `docs/generated/mcp-stack.md` masih dipelihara manual dengan tes drift — jika Fase 6 proposal 25 mengubahnya menjadi generated, bagian "Kanal Operasi" ikut diregenerasi.

## Status Implementasi

| Fase | Status | Bukti |
|---|---|---|
| 0 — Dokumentasi & baseline | ✅ Selesai | `storage/reports/office_docx_baseline.json` (2 berkas, exit/keluaran tersimpan) |
| 1 — Ekstraksi logika bersama | ✅ Selesai | `servers/office/tools/docx_audit.py`; CLI menjadi pembungkus tipis; paritas **2/2 identik**; 9 tes lulus |
| 2 — `docx_inspect` | ✅ Selesai | `servers/office/tools/docx_tools.py`; terdaftar di `TOOL_MODULES` + `office_arsip_internal` + `EXPECTED_OFFICE_TOOLS`; 10 tes lulus; suite office 18 lulus |
| 3 — `docx_diff` | ✅ Selesai | `bandingkan()` + `DocxDiffTool`; 19 tes tool lulus; perbandingan nyata naskah IRH vs berkas suntingan Word = **0 selisih** |
| 4 — `pdf_geometry` | ✅ Selesai | `urai_bbox()` + `geometri_pdf()` + `PdfGeometryTool`; 29 tes tool lulus; kanon terukur: 71,0 / 125,0 / 89,0 / 377,0 pt |
| 5 — Perbaikan validator | ✅ Selesai | Pengecualian sitasi `Pasal x ayat (n)`, `huruf (a)`, `angka (n)`; 21 tes office lulus; naskah IRH 14 butir → `valid: true`, 0 pelanggaran |
| 6 — Integrasi & rilis | ✅ Selesai | Skill + mirror sinkron (0 drift); `docs/generated/mcp-stack.md` 26 tools; `make docs-drift-check` 5 lulus; **`make gate` exit 0** |

**Catatan rilis:** `config/modular-servers.json` diperbarui `expected_tools` office 23 → 26 dan
deskripsi server mencantumkan tiga tool inspeksi. Tool baru belum muncul pada proses server yang
sedang berjalan; perlu restart layanan office (`make restart` atau restart unit terkait).

---

## 1. Latar Belakang

Penyusunan Nota Dinas Laporan Rapat IRH 2027 memaksa verifikasi format berulang yang saat ini
hanya tersedia sebagai skrip sekali pakai di `scratchpad`:

1. **Cek cacat DOCX** (placeholder, sapaan, tebal, font tema, page break yatim, media tak terpakai)
   → akhirnya dibakukan menjadi `scripts/ops/lint_naskah_docx.py`.
2. **Bandingkan dua DOCX** ketika pemilik data menyunting manual di Word — perubahan hanya terbaca
   setelah membandingkan properti paragraf (indentasi, `numId`, posisi tanda tangan), bukan teks.
3. **Mengukur geometri PDF** untuk membuktikan hasil generator identik dengan naskah autentik
   (toleransi ≤ 0,1 pt) menggunakan `pdftotext -bbox`.

Ketiganya dibutuhkan berulang oleh agen, tetapi belum tersedia sebagai tool MCP. Akibatnya agen
menulis ulang kode ad hoc, dan hasil verifikasi bergantung pada ingatan sesi, bukan kontrak.

**Bukti pendukung:** `storage/reports/irh2027_qa_nota_dinas_laporan_rapat.md` (gate 21 butir) dan
`docs/00-meta/05-pattern-nota-dinas-laporan.md` §7 (geometri kanon terukur).

---

## 2. Tujuan

| # | Tujuan | Ukuran keberhasilan |
|---|---|---|
| T1 | Agen dapat mengaudit DOCX tanpa menulis skrip baru | 1 pemanggilan `docx_inspect` menghasilkan seluruh temuan `lint_naskah_docx.py` |
| T2 | Agen dapat mengidentifikasi suntingan Word secara akurat | `docx_diff` melaporkan perubahan indentasi, numbering, dan posisi tanda tangan |
| T3 | Agen dapat memverifikasi kanon geometri secara objektif | `pdf_geometry` mengembalikan posisi x/y per baris; selisih ≤ 0,1 pt dapat diuji |
| T4 | Validator redaksi tidak salah menuduh sitasi resmi | `Pasal 8 ayat (3)` tidak lagi dilaporkan sebagai pelanggaran |

**Bukan tujuan:** konversi dokumen, OCR, atau generasi naskah baru. Tool ini **read-only**.

---

## 3. Kondisi Saat Ini (baseline)

| Komponen | Lokasi | Catatan |
|---|---|---|
| Registry tool | `servers/office/main.py` → `TOOL_MODULES` | Modul baru wajib didaftarkan |
| Capability gate | `main.py` → `TOOL_REQUIRED_CAPABILITY` | Tool tanpa entri dianggap read-only/terbuka; tool pembaca arsip internal memakai `office_arsip_internal` |
| Base class | `servers/base.py` → `BaseTool`, `ToolDefinition`, `ToolParameter`, `ToolResult`, `register_tool` | `ToolResult.success/failure`; semua `execute` **async** |
| Guard path | `servers/office/tools/path_guard.py` → `is_safe_path`, `validate_extension` | Cakupan dari `servers/office/path_scope.py` |
| Validator redaksi | `servers/office/tools/naskah_dinas_tools.py` → `check_redaksional` | `_PARENTHETICAL_RE` menandai **semua** kurung |
| Kontrak tool | `servers/tests/test_office_server.py` → `EXPECTED_OFFICE_TOOLS` | Setiap tool baru wajib ditambahkan; diuji juga lewat stdio runner |
| Lint CLI | `scripts/ops/lint_naskah_docx.py` | Sudah berjalan, sudah diuji (8 tes), terpasang di `make naskah-check` |
| Dependensi | `python-docx` (terpasang), `pdftotext` (poppler, `/usr/bin/pdftotext`) | Tidak perlu menambah paket baru |

---

## 4. Keputusan Arsitektur

**D1 — Satu sumber logika.** Semua pemeriksaan murni ditempatkan di
`servers/office/tools/docx_audit.py` (fungsi Python tanpa dependensi MCP). CLI
`scripts/ops/lint_naskah_docx.py` dan tool MCP memanggil modul yang sama. Dilarang ada dua
implementasi aturan yang sama.

**D2 — Read-only dan berbasis kapabilitas.** Ketiga tool hanya membaca. Kapabilitas:
`office_arsip_internal` (konsisten dengan `read_docx` dan `extract_text_pdf`).

**D3 — Non-blocking.** `execute` tetap `async`; pemrosesan `python-docx` dan pembacaan PDF
dibungkus `await asyncio.to_thread(...)`. Subprocess `pdftotext` dijalankan dengan
`asyncio.create_subprocess_exec` (tanpa `shell=True`) dan dibatasi timeout.

**D4 — Diff berbasis properti, bukan hash.** DOCX tidak byte-deterministik (Word menulis ulang
metadata dan membuang media tak terpakai). Perbandingan memakai teks + properti paragraf + `numId`.

**D5 — Pengecualian sitasi terbatas.** Validator hanya mengabaikan kurung yang merupakan sitasi
statutori (`Pasal x ayat (n)`, `huruf (a)`, `angka (n)`); kurung penjelas lain tetap dilaporkan.

---

## 5. Kontrak Tool

### 5.1 `docx_inspect`

| Parameter | Tipe | Wajib | Keterangan |
|---|---|---|---|
| `file_path` | string | ya | Jalur `.docx` absolut di dalam cakupan `path_guard` |
| `profile` | string | tidak | `umum` (default) atau `nota` (mewajibkan kop Garuda) |
| `include_paragraphs` | boolean | tidak | `true` menambahkan detail indentasi/numbering per paragraf |

Keluaran: struktur yang sama dengan `periksa()` di CLI —
`{berkas, paragraf, tabel, drawing, temuan[{tingkat,kode,pesan}], error, peringatan, catatan,
media{total,tidak_terpakai}, paragraf_detail?}`. Tingkat: `ERROR` (placeholder, sapaan), `WARN`
(tebal, garis bawah, font non-Arial, page break kosong, media tak terpakai, nomor manual, kop
hilang pada profil `nota`), `NOTE` (penanda nomor belum diisi). `media` selalu disertakan pada
keluaran tool; `paragraf_detail` hanya bila `include_paragraphs=true`.

### 5.2 `docx_diff`

| Parameter | Tipe | Wajib | Keterangan |
|---|---|---|---|
| `path_a` | string | ya | Berkas acuan |
| `path_b` | string | ya | Berkas pembanding |
| `max_items` | integer | tidak | Batas jumlah selisih yang dikembalikan (default 50) |

Keluaran: `{berkas_a, berkas_b, ringkasan:{paragraf_a, paragraf_b, selisih_medan,
paragraf_berbeda, ditambah, dihapus, sama_teks, dipotong}, selisih:[{indeks, medan,
nilai_a, nilai_b}]}` dengan medan yang dibandingkan: `teks`, `left_pt`, `first_pt`, `num_id`,
`ilvl`, `align`, `tebal`, `garis_bawah`, `font`, `ukuran_pt`. Paragraf dicocokkan berurutan
menggunakan `difflib` dan dilaporkan sebagai `ditambah`/`dihapus` bila tidak berpasangan.

### 5.3 `pdf_geometry`

| Parameter | Tipe | Wajib | Keterangan |
|---|---|---|---|
| `file_path` | string | ya | Jalur `.pdf` di dalam cakupan |
| `halaman` | array/integer | tidak | Halaman yang diukur (default semua) |
| `kata_kunci` | array | tidak | Baris yang memuat salah satu kata kunci dikembalikan pada `cocok` |

Keluaran: `{berkas, jumlah_halaman, halaman:[{nomor, lebar, tinggi, baris:[{y, x, teks}]}],
cocok:[{kata_kunci, halaman, x, y, teks}]}`. Bila `pdftotext` tidak tersedia:
`ToolResult.failure` dengan `error_code="dependency_missing"` dan panduan pemasangan
`poppler-utils`, bukan pengecualian mentah. Batas keluaran bbox 30 MB dan timeout 20 detik.

### 5.4 Perbaikan `validate_naskah_dinas_text`

Perubahan perilaku: kurung yang merupakan sitasi resmi tidak lagi dilaporkan.
Contoh yang **lolos**: `Pasal 8 ayat (3)`, `huruf (a)`, `angka (2)`.
Contoh yang **tetap dilaporkan**: `Kegiatan (internal)`, `angka 2 (dua)`.
Tidak ada parameter baru; perubahan bersifat koreksi presisi (temuan berkurang, tidak bertambah).

---

## 6. Fase Implementasi

### Fase 0 — Dokumentasi dan Baseline

**Berkas:** dokumen ini, `storage/reports/office_docx_baseline.json`.

**Langkah**
1. Setujui dokumen ini.
2. Simpan keluaran JSON `lint_naskah_docx.py --json` untuk dua berkas contoh (naskah final IRH dan
   berkas Word suntingan pemilik data) sebagai baseline regresi.

**Kriteria terima:** baseline tersimpan; dokumen ditautkan dari `docs/09-proposals/README.md`.

---

### Fase 1 — Ekstraksi Logika Bersama

**Berkas:** `servers/office/tools/docx_audit.py` (baru),
`scripts/ops/lint_naskah_docx.py` (refactor), `tests/test_lint_naskah_docx.py`.

**Langkah**
1. Pindahkan `periksa()`, regex, dan helper ke `docx_audit.py` sebagai fungsi murni (tanpa MCP).
2. CLI menjadi pembungkus tipis: parsing argumen, format keluaran, exit code.
3. Jangan mengubah pesan/kode temuan.

**Kriteria terima:** 8 tes lama lulus tanpa perubahan isi; `--json` identik dengan baseline Fase 0;
`make lint` bersih.

**Risiko:** impor MCP berat di CLI. Mitigasi: `docx_audit.py` tidak mengimpor `servers.base`.

---

### Fase 2 — Tool `docx_inspect`

**Berkas:** `servers/office/tools/docx_tools.py` (baru), `servers/office/main.py`,
`servers/tests/test_office_server.py`, `servers/tests/test_office_docx_tools.py` (baru).

**Langkah**
1. Kelas `DocxInspectTool(BaseTool)` membungkus `docx_audit.periksa` lewat `asyncio.to_thread`.
2. Validasi `is_safe_path` + `validate_extension({".docx"})` sebelum memproses.
3. Daftarkan modul di `TOOL_MODULES` dan kapabilitas `office_arsip_internal` di
   `TOOL_REQUIRED_CAPABILITY`; tambahkan nama ke `EXPECTED_OFFICE_TOOLS`.
4. Uji: berkas cacat (fixture) menghasilkan kode temuan yang diharapkan; berkas di luar cakupan
   ditolak; tool muncul pada uji stdio.

**Kriteria terima:** hasil tool untuk naskah final sama dengan keluaran CLI (paritas medan);
`make gate` hijau.

---

### Fase 3 — Tool `docx_diff`

**Berkas:** `servers/office/tools/docx_audit.py` (fungsi `bandingkan`), `docx_tools.py`,
`servers/tests/test_office_docx_tools.py`.

**Langkah**
1. Implementasikan pencocokan paragraf berurutan + ekstraksi properti (indent, `numId`, `ilvl`,
   font, tebal, garis bawah).
2. Laporkan `ditambah`/`dihapus` ketika jumlah paragraf berbeda.
3. Batasi keluaran dengan `max_items`; sertakan total selisih.

**Kriteria terima:** uji sintetis mendeteksi `left_pt`, `tebal`, `num_id`, dan paragraf
`ditambah`; pertukaran argumen menghasilkan jumlah selisih sama dengan `ditambah`/`dihapus`
terbalik. Pada berkas nyata, perbandingan naskah final IRH dengan salinan suntingan Word
menghasilkan **0 selisih** setelah kanon diterapkan. Temuan tool atas 3 paragraf spacer tanda
tangan (288 → 306 pt) sudah diperbaiki di generator, bukan ditambal pada DOCX.

**Risiko:** paragraf kosong (spacer tanda tangan) menggeser indeks. Mitigasi: cocokkan berdasarkan
teks lebih dulu, properti belakangan; tandai selisih indeks secara eksplisit pada keluaran.

---

### Fase 4 — Tool `pdf_geometry`

**Berkas:** `servers/office/tools/docx_audit.py` (+ `geometri_pdf`), `docx_tools.py`,
`servers/tests/test_office_docx_tools.py`.

**Langkah**
1. Jalankan `pdftotext -bbox` via `asyncio.create_subprocess_exec`, timeout eksplisit, tangkap
   `FileNotFoundError` → `ToolResult.failure` dengan panduan.
2. Parsing XHTML `pdftotext` dengan `xml.etree.ElementTree`; kelompokkan kata per baris (`yMin`).
3. Dukung filter halaman dan pencarian kata kunci.

**Kriteria terima:** untuk PDF naskah final IRH, tool mengembalikan posisi penanda judul ≈ 71,0 pt,
teks judul ≈ 125,0 pt, penanda butir ≈ 89,0 pt, dan blok tanda tangan ≈ 377,0 pt (margin kiri
70,9 pt).

**Risiko:** `pdftotext` tidak ada pada mesin lain. Mitigasi: pesan kegagalan eksplisit + catat
prasyarat pada dokumentasi; tidak menambah dependensi Python.

---

### Fase 5 — Perbaikan Validator Redaksi

**Berkas:** `servers/office/tools/naskah_dinas_tools.py`, `servers/tests/test_office_server.py`.

**Langkah**
1. Tambahkan regex daftar putih sitasi statutori dan terapkan sebelum pemeriksaan kurung:
   hapus kemunculan `\b(Pasal|ayat|huruf|angka)\s+\(([0-9]+|[a-zA-Z])\)` dari teks yang diperiksa.
2. Pertahankan pesan pelanggaran yang ada (tanpa perubahan kode/format).
3. Tambah tes: `Pasal 8 ayat (3)` → tidak ada pelanggaran; `Kegiatan (internal)` → pelanggaran;
   `angka 2 (dua)` → tetap pelanggaran.

**Kriteria terima:** seluruh tes office lulus; validator pada naskah IRH final berubah dari
`valid: false` menjadi `valid: true` tanpa menghilangkan pemeriksaan lain. Terbukti: 21 tes office
lulus (18 lama + 3 baru) dan 14 butir naskah menghasilkan `{"valid": true, "violations": []}`.

**Risiko:** pelonggaran berlebihan. Mitigasi: daftar putih hanya untuk awalan kata kunci statutori;
tambahkan kasus negatif pada tes.

---

### Fase 6 — Integrasi, Dokumentasi, dan Rilis

**Berkas:** `.agents/skills/nd-laporan-generator/SKILL.md` (+ mirror `.github/skills`),
`docs/generated/mcp-stack.md` (regenerasi), `docs/02-architecture/` (bila perlu),
`storage/reports/irh2027_qa_nota_dinas_laporan_rapat.md` (contoh bukti).

**Langkah**
1. Skill menyebut ketiga tool pada protokol verifikasi kanon dan audit pra-serah.
2. Regenerasi `docs/generated/mcp-stack.md`; jalankan `make docs-drift-check`.
3. Sinkronkan mirror skill: `python3 scripts/ops/sync_copilot_skills.py --sync --overwrite`.
4. Perbarui laporan QA contoh agar memakai keluaran tool, bukan skrip ad hoc.

**Kriteria terima:** `make gate` hijau, `make docs-drift-check` hijau, mirror 0 drift, dan laporan
QA memuat bukti dari tool (bukan klaim).

---

## 7. Matriks Risiko

| Risiko | Dampak | Mitigasi |
|---|---|---|
| Logika ganda CLI vs MCP | Temuan berbeda antar jalur | D1: satu modul `docx_audit.py`, tes paritas |
| Tool tidak terdaftar/kapabilitas lupa | Tool tak terlihat atau 403 | Daftarkan di `TOOL_MODULES` + `TOOL_REQUIRED_CAPABILITY` + `EXPECTED_OFFICE_TOOLS` dalam fase yang sama |
| `pdftotext` absen | Fase 4 gagal di mesin lain | Deteksi dini, pesan panduan, tanpa dependensi baru |
| Regex pelonggaran berlebihan | Pelanggaran nyata lolos | Daftar putih sempit + tes negatif |
| Dokumen besar | Timeout/EOR | `to_thread`, batas paragraf/selisih, `max_items` |
| Path di luar cakupan | Kebocoran berkas | `is_safe_path` + `validate_extension`, uji penolakan |

---

## 8. Gerbang Mutu Keseluruhan

Pekerjaan dinyatakan selesai bila seluruh bukti berikut tersedia:

1. `make gate` hijau (lint, tes, kontrak MCP, drift).
2. `make docs-drift-check` hijau setelah regenerasi stack.
3. Uji baru per tool minimal: satu kasus normal, satu kasus tolak (path/kapabilitas), satu kasus
   cacat format.
4. Paritas CLI ↔ MCP untuk `docx_inspect` (dibuktikan dengan membandingkan dua keluaran JSON).
5. Perbandingan geometri tercatat angkanya pada laporan QA.
6. Tidak ada duplikasi aturan antara `scripts/ops/lint_naskah_docx.py` dan `docx_audit.py`.

---

## 9. Rollback

Tool bersifat aditif. Rollback per fase:

- Fase 2–4: hapus kelas tool, entri `TOOL_MODULES`, entri kapabilitas, dan nama pada
  `EXPECTED_OFFICE_TOOLS`; berkas `docx_audit.py` boleh tetap ada (belum terpakai).
- Fase 1: kembalikan `lint_naskah_docx.py` dari riwayat git; `docx_audit.py` dihapus.
- Fase 5: kembalikan satu regex + hapus tes baru; perilaku lama pulih seketika.
- Fase 6: dokumentasi dan mirror dapat dikembalikan tanpa memengaruhi runtime.

---

## 10. Prompt Pembuka Sesi Lanjutan

```text
Lanjutkan implementasi docs/09-proposals/24-roadmap-tooling-inspeksi-dokumen-office.md.
Mulai dari Fase 0 dan Fase 1 saja: simpan baseline JSON di
storage/reports/office_docx_baseline.json, lalu ekstrak logika ke
servers/office/tools/docx_audit.py dan jadikan scripts/ops/lint_naskah_docx.py pembungkus tipis.
Jangan mengubah pesan/kode temuan. Setelah selesai, tunjukkan bukti: pytest
tests/test_lint_naskah_docx.py lulus dan keluaran --json identik dengan baseline.
Berhenti setelah Fase 1 dan laporkan sebelum melanjutkan ke Fase 2.
```

---

## 11. Rujukan

- `docs/00-meta/05-pattern-nota-dinas-laporan.md` — kanon tipografi, penomoran, geometri terukur.
- `.agents/skills/nd-laporan-generator/SKILL.md` — protokol verifikasi kanon dan audit pra-serah.
- `docs/03-development/06-mcp-hardening-guidance.md` — standar pengerasan tool MCP.
- `scripts/ops/lint_naskah_docx.py` — implementasi acuan pemeriksaan DOCX.
- `storage/reports/irh2027_qa_nota_dinas_laporan_rapat.md` — bukti gate 21 butir pada kasus nyata.
