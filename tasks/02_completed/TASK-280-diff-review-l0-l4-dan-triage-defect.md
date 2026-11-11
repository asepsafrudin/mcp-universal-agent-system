# TASK-280: Diff Review L0–L4 — Bukti Pointer, Model Layout, dan Triage Defect

**Dibuat:** 2026-10-25
**Diselesaikan:** 2026-10-26
**Status:** COMPLETED (D1–D8 = A)
**Priority:** MEDIUM (lapisan review; tidak mengubah bukti)
**Assignee:** Antigravity (sesi L7)
**Inisiatif:** Pipeline Paparan UU 23/2014 (L0–L7)
**Terkait:** TASK-277 (L4, selesai), TASK-278 (L5, selesai), TASK-279 (L6, selesai)
**Prompt sesi:** `workspace/paparan-uu23-2026/docs/prompt-sesi-2026-10-25-l7-diff-l0-l4-dan-triage-defect.md`
**Target artefak:** `workspace/paparan-uu23-2026/storage/diff/`,
`storage/reports/diff-triage.{json,md}`
**Input kunci:** `storage/pointers/*.jsonl`, `storage/layout/*.json`,
`storage/reports/outline-paparan.md` (peta `S-xxx`), `storage/reports/sumber-paparan.json`

---

## 1. Latar Belakang

`storage/diff` adalah **viewer review read-only**, bukan lapisan ekstraksi. Ia menampilkan
citra sumber, teks L0, tata letak turunan geometri, tabel, kartu L3, temuan, dan beda token.
Pertanyaan yang diajukan: apakah peningkatan L0–L4 dapat dipakai memperbaiki ekstraksi di
`storage/diff`?

Jawabannya **sebagian bisa**, dengan batas tegas:

1. **Bisa — review & diagnosis.** L4 memberi lokasi bukti per butir (`OK`/`NO_REGION`/residual),
   L1 memberi geometri/region, L2 memberi arketipe, dan L4 residual memberi daftar butir yang
   tidak punya teks L0. Viewer dapat menampilkan semua itu sehingga reviewer melihat **di mana
   ekstraksi gagal**, bukan hanya “ada temuan”.
2. **Tidak bisa — perbaikan kanonik dari dalam diff.** `storage/diff` tidak menyimpan teks
   sumber; memperbaiki `storage/extracted/` harus lewat engine dan regenerasi L0–L4. Mengedit
   HTML diff atau teks tampilan hanya akan membuat viewer menyimpang dari L0.

Karena itu pekerjaan dipecah menjadi **A. viewer** (aman, read-only), **B. triage defect**
(report-only), dan **C. repair** (ditunda; perlu persetujuan owner dan task terpisah).

## 2. Fakta Baseline (2026-10-25)

| Metrik | Nilai |
| :-- | --: |
| Viewer diff | 17 HTML · 311 PNG · 311 halaman |
| Statistik indeks diff | 0 error · 76 warning · 96 info · 64 halaman urutan bermasalah |
| Artefak diff terakhir | 2026-10-24 20:39 (lebih lama dari L4 & L6) |
| Pointer L4 | 994 (`OK` 414 · `NO_REGION` 557 · residual 23) |
| Halaman ber-pointer | 215 (165 punya ≥1 `OK` · 49 hanya `NO_REGION` · 1 hanya residual) |
| Halaman residual-only | `materi-fitra-fgd-dagri-uu-23-tahun-2014` hlm 11 (3 `L0_GAP`) |
| Catatan audit L5 (bukti) | 266 |
| Konflik urutan baca (geometri) | 64 halaman di 14 dokumen |
| Model layout L1+ | 290 halaman punya region · 30 halaman punya edge |
| Cakupan lemah (fidelity) | 4 halaman |

## 3. Definisi Operasional

- **A. Viewer L0–L4** = `build_page_diff_html.py` membaca L4 + `storage/layout` + L6,
  menambah tab “Bukti L4”, overlay pointer, badge presisi, dan blok residual terpisah.
- **B. Triage defect** = laporan deterministik yang mengklasifikasikan setiap halaman/butir
  bermasalah ke taksonomi 6 kode, dengan bukti dan rekomendasi tindakan.
- **C. Repair** = perubahan kanonik pada engine/L0–L3. **Tidak dikerjakan di task ini.**

**Taksonomi triage:**

| Kode | Arti | Sumber sinyal |
| :-- | :-- | :-- |
| `EXTRACTION_LOSS` | Teks L0 hilang/terpotong; bukti hanya di citra atau token sumber tidak ditemukan | `L0_GAP`, `NO_QUOTE`, token diff, weak pages |
| `READING_ORDER` | Teks ada tetapi urutan/kolom salah | geometri `conflict.is_conflict` |
| `CARD_MISMATCH` | Kartu L3 memparafrase/menurunkan/menambah klaim | `PARAFRASE`, `TIDAK_LITERAL`, `TURUNAN` |
| `AMBIGUOUS_SHORT_NUMBER` | Angka pendek muncul berkali-kali; `NO_REGION` disengaja | `NO_REGION`, catatan `angka` |
| `POLICY_OR_LEGAL_LABEL` | Status berasal dari registry hukum/B1, bukan cacat ekstraksi | rujukan `DICABUT`/`SEBAGIAN`/`ERRATA` |
| `NO_DEFECT` | Bukti `OK` dan cakupan token baik; dipakai untuk penutupan | `OK`, token ≥95% |

## 4. Ruang Lingkup

**Dikerjakan:**

- `scripts/build_page_diff_html.py` — tab “Bukti L4”, overlay pointer, badge, blok residual,
  model layout, ID L6, mode `--reproducible`.
- `scripts/build_diff_triage.py` — laporan `storage/reports/diff-triage.json` + `.md`.
- Tes unit + regenerasi `storage/diff/*.html` dengan `--reuse-images`.
- README §L7 dan penutupan task.

**Tidak dikerjakan:**

- Mengubah `storage/{extracted,normalized,semantic,pointers,geometry,layout}`.
- Mengedit HTML diff secara manual atau mengubah teks tampilan agar “terlihat benar”.
- Menjalankan OCR/vision/model bahasa.
- Repair kanonik L0–L3 (jalur C; perlu task terpisah dan persetujuan owner).
- Memilih/menghapus temuan; triage hanya mengklasifikasi.

## 5. Fase & Gate

| Fase | Isi | Status |
| :-- | :-- | :-- |
| **F0** | Read-only: petakan kesenjangan viewer vs L0–L6 pada 311 halaman; usulkan tata letak tab “Bukti L4” dan skema triage | SELESAI (0 mutasi) |
| **F1** | `build_page_diff_html.py`: tab bukti + overlay + badge + residual | SELESAI (994 pointer; 414 bbox OK; 557 NO_REGION tanpa bbox; 23 residual terpisah) |
| **F2** | Model `storage/layout` + ID L6 + `--reproducible` | SELESAI (290 region, 30 edge; 17 SRC & 214 slide ID; dua build sha256 identik) |
| **F3** | `build_diff_triage.py` + produksi | SELESAI (1.063 item; 6 kode terpakai; 0 repair) |
| **F4** | Integrasi & tutup | SELESAI (README §L7, `pytest` 318 passed, `verify_output.py` lolos, `tasks-check` hijau) |

## 6. Keputusan Owner (D1–D8)

| Kode | Pertanyaan | Rekomendasi |
| :-- | :-- | :-- |
| **D1** | Cakupan | **A** viewer + triage (A+B); repair (C) ditunda |
| **D2** | Sumber bukti | **A** L4 pointer apa adanya; viewer tidak mencocokkan ulang |
| **D3** | Aturan overlay | **A** bbox hanya `OK`; `NO_REGION` badge halaman; residual tanpa overlay |
| **D4** | Sumber tata letak | **A** `storage/layout` primer; geometri sebagai fallback |
| **D5** | Taksonomi triage | **A** 6 kode di §3 |
| **D6** | Bentuk keluaran triage | **A** `diff-triage.json` + `diff-triage.md` |
| **D7** | Determinisme | **A** `--reproducible`; tanpa timestamp liar; dua build identik |
| **D8** | Jalur repair | **A** tidak di task ini; usulan saja, eksekusi terpisah |

## 7. Acceptance Criteria

- [x] Tab “Bukti L4” memuat **994** pointer pada **215** halaman; **414** `OK` menampilkan
      region + bbox; **557** `NO_REGION` tidak menampilkan bbox.
- [x] **23** residual tampil di blok terpisah dan **0** muncul di daftar bukti.
- [x] Halaman `materi-fitra … hlm 11` ditandai “residual-only”, bukan halaman tanpa bukti biasa.
- [x] Tab tata letak memakai `storage/layout` untuk **290** halaman (region) dan **30** halaman
      (edge); 21 halaman lain memakai fallback geometri dengan catatan eksplisit.
- [x] Setiap halaman menampilkan `SRC-xxx` dan `S-xxx` (214 halaman); halaman residual-only
      menampilkan `SRC-009 · hlm 11 · tanpa slide`.
- [x] `diff-triage.json` mencakup 23 residual + 49 halaman `NO_REGION`-only + 64 konflik urutan
      + 4 weak pages + 266 catatan audit, terdedupe, dengan 6 kode taksonomi (total 1.063 item).
      *(Anotasi Audit 2026-10-26: ditemukan 4 cacat K1–K4 pada laporan awal; telah diperbaiki tuntas pada [TASK-281](TASK-281-perbaikan-triage-r1-r4.md) menjadi 1.062 item unik, 0 ID duplikat, skema v1.1.0 dengan isolasi unit butir/halaman dan taksonomi NO_UNIQUE_REGION + subkode).*
- [x] Dua kali build menghasilkan sha256 identik untuk `index.html` dan setiap `<slug>.html`.
- [x] 0 mutasi `storage/{extracted,normalized,semantic,pointers,geometry,layout}`.
- [x] `pytest tests -q` (318 passed), `verify_output.py`, dan `make -C /home/aseps/MCP tasks-check` hijau.

## 8. Risiko & Mitigasi

| Risiko | Mitigasi |
| :-- | :-- |
| Viewer dianggap alat perbaikan | Label “read-only” di kepala; triage hanya rekomendasi; repair jalur C |
| `NO_REGION` dibaca sebagai presisi | Tanpa bbox; badge “halaman saja”; catatan alasan angka pendek |
| Residual tercampur bukti | Blok terpisah + tes yang menolak residual di daftar bukti |
| HTML terlalu berat (994 pointer) | Tab lazy default, ringkasan angka, batas tampilan per halaman, tanpa aset baru |
| Build tidak reproducible | `--reproducible`, timestamp dari hash manifest, tes dua build |
| Cakupan melebar ke repair | D8: repair dilarang di task ini; usulan masuk backlog terpisah |
| PNG 311 halaman dirender ulang | Default `--reuse-images`; hanya HTML yang ditulis ulang |

## 9. Dependensi

- Depends on: TASK-277 (L4), TASK-279 (L6). Blocks: task repair L0 (belum dibuat).

## 10. Catatan Operasional

- Interpreter `/home/aseps/MCP/.venv/bin/python`; dilarang `sudo`.
- Artefak hanya di `storage/diff/` dan `storage/reports/`.
- `storage/diff` adalah turunan; jangan jadikan sumber kebenaran.
- Jangan merekonsiliasi 19 temuan hukum level-kartu di sini; triage hanya memberi kode.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-25 | BACKLOG | Command Code (sesi persiapan L7) | Task + brief dibuat dari audit diff vs L0–L6; belum ada kode atau mutasi data |
| 2026-10-26 | IN_PROGRESS | Antigravity | Gate F0 disetujui owner; implementasi F1 dan F2 selesai terverifikasi |
| 2026-10-26 | COMPLETED | Antigravity | Fase F1-F4 selesai: viewer deterministik L0-L4, triage defect 6 kode, test 318 passed |
