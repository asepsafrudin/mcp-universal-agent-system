# Prompt Sesi Baru — L7 Diff Review L0–L4 & Triage Defect (TASK-280)

Dibuat: 2026-10-25
Status: **SIAP DIJALANKAN** setelah owner mengonfirmasi D1–D8 (rekomendasi tersedia di §5)
Task: `tasks/04_backlog/TASK-280-diff-review-l0-l4-dan-triage-defect.md`
Proyek: `/home/aseps/MCP/workspace/paparan-uu23-2026`

## 0. Baca hanya ini (hemat konteks)

1. `tasks/04_backlog/TASK-280-diff-review-l0-l4-dan-triage-defect.md` — rencana, fase, AC.
2. Dokumen ini — konteks, keputusan, skema keluaran, prompt siap tempel.
3. `workspace/paparan-uu23-2026/scripts/build_page_diff_html.py` — viewer yang akan diubah
   (fokus: `collect_review`, `page_block`, `render_overlay`, `render_layout`, `build_index`).
4. `workspace/paparan-uu23-2026/storage/pointers/schema.json` — kontrak L4.
5. `workspace/paparan-uu23-2026/storage/reports/pointers.md` — cakupan L4.
6. `workspace/paparan-uu23-2026/storage/reports/sumber-paparan.json` — registry L6.
7. `workspace/paparan-uu23-2026/storage/reports/outline-paparan.md` — peta `S-xxx` per halaman.

Jangan memuat ulang percakapan lama; semua angka ada di §1.

## 1. Baseline yang tidak boleh diubah (2026-10-25)

L0–L6 sudah selesai dan **beku**:

- 17 dokumen · 311 halaman · 231 kartu L3 · 994 pointer · 971 bukti · 23 residual.
- `OK` 414 (42%) · `NO_REGION` 557 (56%) · residual 23 (2%).
- 266 catatan audit pada bukti (289 record termasuk residual).
- 64 halaman konflik urutan baca di 14 dokumen.
- `storage/layout`: 290 halaman punya region, 30 punya edge.
- `fidelity`: 4 halaman cakupan lemah.
- L6: 17 SRC · 214 slide kandidat · 1 halaman residual-only (`SRC-009 · hlm 11`).
- Viewer diff: 17 HTML · 311 PNG · indeks 0 error / 76 warning / 96 info / 64 konflik.
- Viewer diff terakhir dibangun **2026-10-24 20:39**, lebih lama daripada L4 (2026-10-25
  23:06) dan L6 (2026-10-26 00:31).

**Kesenjangan yang sudah terverifikasi:**

- Viewer belum membaca L4 (`storage/pointers/*.jsonl`) maupun `pointers-residual.json`.
- Viewer belum membaca `storage/layout/*.json`; tab tata letak memakai turunan geometri.
- Viewer belum menampilkan 266 catatan audit per butir.
- Viewer belum menampilkan ID L6 (`SRC-xxx`, `S-xxx`).
- Footer memakai `time.strftime()` → build tidak reproducible.

## 2. Bisa atau tidak? (batas yang mengikat)

**Bisa — untuk review dan diagnosis.** L0–L4 dapat membuat viewer menampilkan:

- bukti `OK` dengan region/bbox (414 butir; 165 halaman punya ≥1 bbox),
- bukti `NO_REGION` sebagai badge halaman tanpa bbox (557 butir; 49 halaman),
- residual sebagai blok terpisah (23 butir; 1 halaman residual-only),
- model layout region/band/edge (290/30 halaman),
- catatan audit dan status hukum non-`BERLAKU`.

**Tidak bisa — memperbaiki teks kanonik dari dalam `storage/diff`.** Diff adalah viewer
read-only. Perbaikan `storage/extracted/` harus lewat engine dan regenerasi L0–L4. Karena itu:

- F1–F3 **dilarang** menulis ke `storage/{extracted,normalized,semantic,pointers,geometry,layout}`.
- Tidak boleh mengedit HTML diff secara manual.
- Repair kanonik (jalur C) ditunda; hanya boleh berupa usulan di laporan triage.

## 3. Tujuan sesi

1. **Viewer:** `build_page_diff_html.py` menampilkan tab “Bukti L4”, overlay pointer, badge
   presisi, blok residual, model `storage/layout`, dan ID L6; build reproducible.
2. **Triage:** `build_diff_triage.py` menghasilkan `storage/reports/diff-triage.{json,md}`
   dengan taksonomi 6 kode, bukti, dan rekomendasi tindakan.
3. **Bukan tujuan:** repair L0–L3, OCR/vision/model, memilih temuan, atau mengubah bukti.

## 4. Batas yang tidak boleh dilanggar

- Lapisan bukti hanya dibaca.
- Tanpa `sudo`; interpreter `/home/aseps/MCP/.venv/bin/python`.
- Artefak hanya di `storage/diff/` dan `storage/reports/`.
- Tidak memanggil model bahasa/vision.
- `NO_REGION` tidak boleh menampilkan bbox.
- Residual tidak boleh muncul di daftar bukti.
- `--dry-run` default untuk triage; tulis hanya dengan `--apply`.
- Viewer tetap read-only: tidak ada kontrol untuk mengubah teks/bbox.

## 5. Keputusan owner (D1–D8)

| Kode | Pertanyaan | Rekomendasi & alasan |
| :-- | :-- | :-- |
| **D1** | Cakupan | **A** viewer + triage (A+B); repair (C) ditunda — review aman, repair berisiko |
| **D2** | Sumber bukti | **A** L4 pointer apa adanya — viewer tidak mencocokkan ulang dan tidak menambah klaim |
| **D3** | Aturan overlay | **A** bbox hanya `OK`; `NO_REGION` badge halaman; residual tanpa overlay |
| **D4** | Sumber tata letak | **A** `storage/layout` primer, geometri fallback — model lebih kaya dari turunan |
| **D5** | Taksonomi triage | **A** 6 kode: `EXTRACTION_LOSS`, `READING_ORDER`, `CARD_MISMATCH`, `AMBIGUOUS_SHORT_NUMBER`, `POLICY_OR_LEGAL_LABEL`, `NO_DEFECT` |
| **D6** | Bentuk keluaran | **A** `diff-triage.json` + `diff-triage.md` — mesin + tinjauan manusia |
| **D7** | Determinisme | **A** `--reproducible`; timestamp dari hash manifest; dua build identik |
| **D8** | Jalur repair | **A** tidak di task ini; usulan saja, eksekusi butuh task terpisah |

**Jawaban owner:** `—` (menunggu konfirmasi; sesi baru wajib berhenti sebelum F1 bila ada
yang diubah dari rekomendasi A).

## 6. Bentuk keluaran yang diusulkan

### 6a. Tab “Bukti L4” di setiap halaman

```markdown
## Halaman 7 — SRC-007 · S-012
Badge: bukti 12 · OK 7 · NO_REGION 5 · residual 0 · presisi 58%

Tab: Teks ekstraksi | Bukti L4 (12) | Tata letak | Tabel | Kartu L3 | Temuan | Beda token

Ringkasan bukti: `OK` 7 · `NO_REGION` 5 · residual 0
| Butir | Teks | Status | Region/bbox | Hukum | Catatan | Aksi |
| kutipan[0] | “Pasal 245 …” | OK | body · 132.7,124.3,826.5,573.2 | – | – | Sorot |
| data[1] | “2014” | NO_REGION | halaman saja | – | angka | Sorot |

Residual halaman ini (bukan bukti): – (tidak ada)
```

Aturan tampilan:

- `OK`: bbox + region role; tombol “Sorot di teks” memakai mekanisme `data-highlight` yang ada.
- `NO_REGION`: badge “halaman saja”; **tanpa** bbox; alasan dari `catatan` bila ada.
- Residual: blok terpisah, diberi label “bukan bukti”, tidak masuk tabel bukti.
- Overlay pointer: kelas warna terpisah (`kutipan` hijau, `data` amber), hanya untuk `OK`.
- Halaman residual-only: badge “residual-only — tidak menjadi slide kandidat”.

### 6b. `storage/reports/diff-triage.json`

```json
{
  "schema_version": "1.0.0",
  "generated_from": {
    "pointers": "storage/pointers/*.jsonl",
    "residual": "storage/reports/pointers-residual.json",
    "geometry": "storage/geometry/*.json",
    "layout": "storage/layout/*.json",
    "fidelity": "storage/reports/fidelity.json",
    "semantic": "storage/semantic/*.json",
    "outline": "storage/reports/outline-paparan.md"
  },
  "taxonomy": ["EXTRACTION_LOSS", "READING_ORDER", "CARD_MISMATCH",
               "AMBIGUOUS_SHORT_NUMBER", "POLICY_OR_LEGAL_LABEL", "NO_DEFECT"],
  "totals": {"items": 0, "by_code": {}, "by_doc": {}},
  "items": [
    {
      "doc": "evaluasi-uu-23-tahun-2014",
      "source_id": "SRC-007",
      "page": 7,
      "card_path": "data[1]",
      "code": "AMBIGUOUS_SHORT_NUMBER",
      "pointer_status": "NO_REGION",
      "evidence": "angka 2014 muncul berkali-kali di halaman",
      "recommended_action": "tidak diperbaiki; tetap NO_REGION",
      "repair_scope": "none"
    }
  ]
}
```

`repair_scope`: `upstream` (engine/L0), `card` (L3), `policy` (B1/hukum), atau `none`.

### 6c. `storage/reports/diff-triage.md`

- Ringkasan jumlah per kode dan per dokumen.
- Worklist per kode, setiap baris ber-ID `[SRC-xxx · hlm N · card_path]`.
- Blok “Tidak diperbaiki di sesi ini” + rekomendasi task lanjutan.

## 7. Urutan kerja & gate

| Fase | Isi | Gate |
| :-- | :-- | :-- |
| **F0** | Petakan 311 halaman: mana yang punya pointer/layout/konflik; usulkan 3 contoh halaman | Tabel 311 baris + 3 contoh; 0 mutasi |
| **F1** | Tab Bukti L4 + overlay + badge + residual | 994 pointer; 414 bbox OK; 557 tanpa bbox; 23 residual terpisah |
| **F2** | Model layout + ID L6 + `--reproducible` | 290 region/30 edge; 17 SRC/214 slide; dua build identik |
| **F3** | `build_diff_triage.py` + produksi | 6 kode terpakai; semua item punya bukti; 0 repair |
| **F4** | Integrasi & tutup | README §L7, `pytest`, `verify_output.py`, `tasks-check`, 0 mutasi |

## 8. Acceptance criteria

- [ ] 994 pointer tampil di 215 halaman; 414 `OK` ber-bbox; 557 `NO_REGION` tanpa bbox.
- [ ] 23 residual di blok terpisah; 0 di daftar bukti.
- [ ] Halaman residual-only ditandai eksplisit.
- [ ] Model layout dipakai untuk 290 halaman; 21 fallback dengan catatan.
- [ ] ID L6 tampil untuk 214 halaman; 1 halaman residual-only tanpa slide.
- [ ] Triage mencakup 23 residual + 49 NO_REGION-only + 64 konflik + 4 weak + 266 catatan,
      terdedupe, 6 kode.
- [ ] Dua build menghasilkan sha256 identik untuk indeks dan 17 HTML dokumen.
- [ ] 0 mutasi `storage/{extracted,normalized,semantic,pointers,geometry,layout}`.
- [ ] `pytest tests -q`, `verify_output.py`, `make -C /home/aseps/MCP tasks-check` hijau.

## 9. Perintah kanonik

```bash
V=/home/aseps/MCP/.venv/bin/python
cd /home/aseps/MCP/workspace/paparan-uu23-2026
$V scripts/build_page_diff_html.py --reuse-images --reproducible
$V scripts/build_page_diff_html.py --only evaluasi --reuse-images --reproducible
$V scripts/build_diff_triage.py --dry-run
$V scripts/build_diff_triage.py --apply
$V -m pytest tests -q
$V scripts/verify_output.py
make -C /home/aseps/MCP tasks-check
```

## 10. Prompt siap tempel

> Lanjutkan inisiatif Pipeline Paparan UU 23/2014 fase **L7 Diff Review L0–L4 & Triage Defect**
> (TASK-280) di `/home/aseps/MCP/workspace/paparan-uu23-2026`.
>
> Baca dulu, hanya ini: `tasks/04_backlog/TASK-280-diff-review-l0-l4-dan-triage-defect.md`,
> `workspace/paparan-uu23-2026/docs/prompt-sesi-2026-10-25-l7-diff-l0-l4-dan-triage-defect.md`,
> `scripts/build_page_diff_html.py` (bagian `collect_review`/`page_block`/`render_overlay`),
> `storage/pointers/schema.json`, dan `storage/reports/pointers.md`. Jangan muat ulang
> percakapan lama.
>
> Keputusan owner: **D1=A, D2=A, D3=A, D4=A, D5=A, D6=A, D7=A, D8=A**
> (lihat §5; jika ada yang diubah, berhenti sebelum F1 dan tanyakan ulang).
>
> Mulai dengan **F0 read-only**: petakan 311 halaman terhadap ketersediaan pointer (`OK`,
> `NO_REGION`, residual), model layout, konflik urutan, dan ID L6. Tunjukkan 3 contoh halaman
> (satu `OK`, satu `NO_REGION`, satu residual/konflik). Jangan mengubah L0–L6 maupun
> `storage/diff` sebelum gate F0 disetujui.
>
> Guardrail: tanpa `sudo`; interpreter `/home/aseps/MCP/.venv/bin/python`; keluaran hanya di
> `storage/diff/` dan `storage/reports/`; `NO_REGION` tidak boleh ber-bbox; residual bukan
> bukti; jangan memanggil model bahasa/vision; jangan memperbaiki teks kanonik dari viewer.
>
> Akhiri setiap fase dengan bukti: jumlah pointer/bbox/residual, jumlah halaman layout,
> jumlah item triage per kode, sha256 dua build, dan hasil gate.
