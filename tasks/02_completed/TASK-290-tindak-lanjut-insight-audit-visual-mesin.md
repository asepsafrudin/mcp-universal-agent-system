# TASK-290: Tindak Lanjut 11 Insight Audit Visual — Peningkatan Mesin Ekstraksi & Gate Regresi (Epic)

**Dibuat:** 2026-10-27  
**Status:** COMPLETED  
**Priority:** HIGH  
**Assignee:** TBD  
**Inisiatif:** Pipeline Paparan UU 23/2014 (L15 / Hardening Mesin Ekstraksi)  
**Terkait:** TASK-288 (audit visual 199 halaman), **TASK-289 (ACTIVE — deteksi arketipe infografis, pemilik Insight #2)**, TASK-287 (PageModel v2 → diff viewer), TASK-286 (resolver semantik), TASK-285 (enrichment PageModel v2), TASK-283 (PageModel v2 shadow), TASK-281 (triage R1–R4)  
**Basis acuan:**
- `workspace/paparan-uu23-2026/storage/reports/manual-visual-audit.md` (§3 Sintesis Arsitektur Engine Insights, §4 Rekomendasi Tindak Lanjut Teknis)
- `workspace/paparan-uu23-2026/storage/reports/manual-visual-audit.json` (199 entri disposisi)
- `tasks/02_completed/TASK-288-audit-visual-manual-halaman-warn.md`
**Basis path:** seluruh path `scripts/`, `storage/`, `tests/` relatif ke `workspace/paparan-uu23-2026/`; `tasks/` relatif ke root repo.

---

## 1. Ringkasan

TASK-288 menutup audit visual 199 halaman pada 17 dokumen paparan revisi UU No. 23 Tahun 2014 dengan hasil: **196 `VERIFIED_INTENDED`**, **9 `WAIVER_JUSTIFIED`**, **6 `ACTION_CARD_ERRATA`**, **2 `ACTION_EXTRACTION_GAP`**. Audit tersebut merumuskan **11 Insight Arsitektur** untuk mesin generasi berikutnya.

Epic ini mengubah 11 insight menjadi **kapabilitas mesin yang terukur**, bukan daftar keinginan. Prinsip utamanya: *tidak ada perubahan mesin sebelum baseline 199 halaman dibekukan dan dapat direproduksi*. Setiap perubahan wajib lulus gate diferensial terhadap baseline tersebut.

Hasil akhir yang diharapkan:
1. False positive (`CARD_MISMATCH`, `READING_ORDER`, `NO_UNIQUE_REGION`) pada halaman `VERIFIED_INTENDED` **tidak bertambah** dan yang teridentifikasi berkurang.
2. Celah ekstraksi nyata (`ACTION_EXTRACTION_GAP`) tertutup dengan **provenance eksplisit**, tanpa menggelembungkan metrik cakupan.
3. Kontrak data L3/PageModel v2 diperluas secara **versioned + backward-compatible**.
4. Tersedia gate regresi yang dapat dijalankan ulang oleh agent mana pun tanpa pengetahuan tacit.

---

## 2. Peta Insight → Task (Traceability Wajib)

| Insight (TASK-288 §3) | Masalah Lapangan | Task | Fase |
| :--- | :--- | :---: | :---: |
| **#1** Range Expansion Guardrail L3 | `"Ps.31 sd 56"` dipecah menjadi deret skalar fiktif → false `CARD_MISMATCH` | TASK-293-A | F2 |
| **#2** Infographic Layout Awareness | Timeline horizontal / central ribbon / kuadran 2×2 → false `READING_ORDER` | **TASK-289** (detektor) + TASK-294-A (integrasi triage/PageModel) | F3 |
| **#3** Selective Dual-Layer OCR | `embedded_scan` dan raster luas >15% area / token <70% luput dari stream teks | TASK-295-A | F4 |
| **#4** Sub-Cell Text Line BBox | Sel tabel multi-baris hanya punya bbox sel → false `NO_REGION` di L4 | TASK-294-C | F3 |
| **#5** Law Citation Integrity L3 | `"23"`, `"2014"`, `"1"`, `"2022"` dicacah sebagai angka metrik | TASK-293-B | F2 |
| **#6** Media Collage Red Callout | Kotak penekanan merah pada kolase koran tidak terbaca sebagai teks | TASK-295-B | F4 |
| **#7** Columnar Reading Order De-interleaving | Pemindaian sumbu Y menyelang-seling kolom kiri/kanan | TASK-294-B | F3 |
| **#8** In-Line Span BBox Interpolation | Angka/istilah di tengah kalimat → `NO_UNIQUE_REGION` semu | TASK-294-D | F3 |
| **#9** Graphic-to-Narrative Number Binding | Angka ganda (label grafik + narasi) membingungkan validator L4 | TASK-293-C | F2 |
| **#10** Multi-Slide Continuation Table Disambiguation | Dua slide judul sama → kartu L3 bergeser (`MOVED_PAGE`) | TASK-293-D | F2 |
| **#11** Application Dashboard UI Table Recognition | Screenshot SIPD/SDPDN/SPSE → `L0_GAP` tabel anggaran | TASK-295-C | F4 |

Selain 11 insight, TASK-288 §4 mencatat **utang data** yang harus dibereskan lebih dulu agar gate tidak berisik: relokasi `model_cards['10'] → ['9']` (FITRA), kartu non-literal Bappenas/Menyoal/Dir-Perencanaan/FGD Copy, dan injeksi transkripsi 4 kotak Slide 11 `diskusi-kemendagri`. Semua itu menjadi **TASK-292**.

---

## 3. Urutan Fase & Dependensi

```text
F0  TASK-291  Baseline beku + harness regresi
      │
      ├──────────────┬────────────────┬────────────────┐
      ▼              ▼                ▼                ▼
F1  TASK-292     F2 TASK-293      F3 TASK-294      F4 TASK-295
    Remediasi        Guardrail        PageModel        OCR selektif
    data/errata      semantik L3      (pakai 289)      & visual
      │              │                │                │
      └──────────────┴────────────────┴────────────────┘
                             ▼
                  Gate akhir di TASK-291-F
                  (baseline vs sesudah, 199 halaman)
```

Aturan urutan:
- **F0 wajib selesai lebih dulu.** Tanpa snapshot baseline, seluruh klaim perbaikan tidak dapat dibuktikan.
- **F1 boleh paralel** dengan F2–F4 karena hanya menyentuh artefak data, bukan kode mesin.
- **F2, F3, F4 boleh paralel secara teknis**, tetapi masing-masing wajib menambah fixture ke harness F0 sebelum dianggap selesai.
- **F3 bergantung pada TASK-289 (ACTIVE)** untuk detektor `HORIZONTAL_TIMELINE` / `MATRIX_2X2`. TASK-294 hanya mengintegrasikan keluarannya; **dilarang membuat detektor duplikat**.
- **Gate akhir TASK-291-F** dijalankan setelah F1–F4 selesai.

---

## 4. Prinsip Eksekusi (Guardrail Program)

1. **Baseline-first, bukan opini-first.** Setiap task menyatakan metrik sebelum/sesudah dari `storage/reports/audit-regression.json` (dibuat TASK-291).
2. **Immutability kanonik.** L0–L4 (`storage/extracted`, `normalized`, `pointers`, `geometry`, `layout`) tidak boleh diubah diam-diam. Satu-satunya pengecualian adalah TASK-292 yang wajib menulis manifest before/after sha256.
3. **Provenance wajib.** Teks hasil OCR/vision/manusia diberi tag eksplisit dan **tidak dihitung** sebagai cakupan digital (aturan `## Lampiran OCR` / `## Lampiran Vision` di `scripts/common.py` dipertahankan).
4. **Determinisme.** Dilarang memakai LLM untuk menebak angka, bbox, atau klasifikasi yang bisa diputuskan secara deterministik. Model hanya boleh dipakai pada tahap OCR/vision dengan bukti gambar.
5. **No silent waiver.** Halaman `WAIVER_JUSTIFIED` tetap berstatus waiver; dilarang dipromosikan menjadi `OK` hanya karena mesin berubah.
6. **Contract versioning.** Perubahan bentuk data L3/PageModel v2 menaikkan `schema_version` dan menyertakan migrasi + test paritas.
7. **Anti-false-positive.** Jika gate gagal, audit dulu kode assertion (Protocol 16 §5) sebelum mengubah kode produksi.
8. **Tanpa `sudo`**, tanpa port baru, tanpa cron baru. Semua output laporan ke `storage/reports/`.

---

## 5. Definition of Done (Epic)

- [x] Seluruh 5 task anak berstatus COMPLETED dengan bukti eksekusi (TASK-291, 292, 293, 294, 295).
- [x] `storage/reports/audit-regression.md` menunjukkan **0 regresi** pada 196 halaman `VERIFIED_INTENDED` (gate check exit 0).
- [x] Tidak ada halaman `WAIVER_JUSTIFIED` yang berubah menjadi klaim pasti tanpa bukti baru.
- [x] Seluruh `ACTION_CARD_ERRATA` dan `ACTION_EXTRACTION_GAP` dari TASK-288 terkurasi atau memiliki alasan penolakan tertulis (`audit-errata.json` / `errata-application.json`).
- [x] `python3 -m pytest tests -q` hijau (baseline 393 passed; tercapai 429 passed).
- [x] `python3 scripts/verify_output.py` bersih (manifest/INDEX/verdict konsisten).
- [x] `storage/reports/manual-visual-audit.json` tersimpan akuntabel dan selaras dengan harness baseline beku.
- [x] Kontrak/skema baru didokumentasikan di `workspace/paparan-uu23-2026/docs/` (`audit-regression-gate.md`, dll).
- [x] `tasks/tasks_manifest.json` konsisten dengan status akhir seluruh task anak dan epic.

---

## 6. Metrik & Ambang (Ditetapkan di F0, Bukan Ditebak di Sini)

Ambang numerik **wajib** diturunkan dari snapshot baseline F0 dan dibekukan dalam `storage/reports/audit-baseline.json`. Kandidat metrik:

| Metrik | Sumber | Arah | Catatan |
| :--- | :--- | :--- | :--- |
| Jumlah temuan `CARD_MISMATCH` | `storage/reports/diff-triage.json` | turun | Pemisahan wajib: range vs non-literal vs tabel |
| Jumlah halaman `READING_ORDER` | `storage/reports/diff-triage.json` | turun | Hanya untuk halaman yang bukan arketipe non-linear sah |
| Jumlah `NO_UNIQUE_REGION` subkode `SHORT_NUMBER` | pointer residual | turun | Setelah interpolasi span, wajib tetap `ESTIMATED` |
| Jumlah `NO_REGION` pada sel tabel multi-baris | pointer L4 | turun | Hanya jika bbox baris tersedia |
| Jumlah halaman `ACTION_*` tersisa | `manual-visual-audit.json` | turun | Tidak boleh naik |
| Cakupan token digital | `fidelity.json` | **tidak boleh naik artifisial** | OCR tidak dihitung |
| Biaya/panggilan RunPod | log OCR | terkendali | Wajib cache + batas per halaman |

---

## 7. Risiko Program

| Risiko | Dampak | Mitigasi |
| :--- | :--- | :--- |
| Perubahan urutan baca memecah paritas PageModel v2 | Seluruh diff viewer berubah | Naikkan `schema_version`, uji paritas, sediakan mode `legacy` di harness |
| OCR selektif menambah panggilan RunPod tak terkendali | Biaya/latensi naik | Aturan pemicu ketat + cache per `(sha256_halaman, area)` + batas `max_parallel` |
| Interpolasi bbox dianggap presisi nyata | Klaim bukti palsu | Status `ESTIMATED` + rendering kotak putus-putus + larangan masuk `OK` |
| Errata data menghapus jejak audit | Kehilangan akuntabilitas | Script idempoten + manifest before/after sha256 + `--dry-run` wajib |
| Gate terlalu sensitif pada arketipe sah | False alarm baru | Allowlist arketipe berbasis bukti visual TASK-288, bukan asumsi |

---

## 8. Non-Tujuan

- **Tidak** mengubah desain slide atau naskah paparan.
- **Tidak** menjalankan ulang seluruh 17 dokumen melalui model L3 secara masif tanpa kebutuhan.
- **Tidak** menjadikan OCR/vision sebagai sumber kebenaran menggantikan L0 digital.
- **Tidak** mengubah keputusan disposisi TASK-288; perubahan hanya boleh berupa penyelesaian tindak lanjut.
- **Tidak** menambah layanan/port/cron baru.

---

## 9. Daftar Task Anak

| Task | Judul | Fase | Depends on | Blocks |
| :--- | :--- | :---: | :--- | :--- |
| TASK-291 | Baseline Beku & Harness Regresi Audit Visual 199 Halaman | F0 | TASK-288 | 292, 293, 294, 295 |
| TASK-292 | Remediasi Data & Errata Kartu L3 Hasil Audit Visual | F1 | TASK-288, TASK-291-A | 291-F |
| TASK-293 | Guardrail Integritas Semantik L3 | F2 | TASK-291 | 291-F |
| TASK-294 | PageModel v2 — Integrasi Arketipe, Sub-Cell BBox, Kolom, Span In-Line | F3 | TASK-291, **TASK-289**, TASK-283/285 | 291-F |
| TASK-295 | Pipeline OCR Selektif & Kontainer Visual | F4 | TASK-291, RunPod | 291-F |

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
| :--- | :--- | :--- | :--- |
| 2026-10-27 | BACKLOG | agent | Epic dibuat dari sintesis 11 insight TASK-288; belum ada implementasi |
| 2026-10-27 | COMPLETED | agent | Seluruh 5 fase F0..F4 tuntas; remediasi R1..R6 tuntas: verifikasi hash baseline kriptografis aktif, subcode triage CARD_MISMATCH aktif di data riil, injeksi transkripsi L0 terverifikasi, pointer & PageModel v2 mendukung sub-cell line bbox & flag --legacy-order. Gate regresi & test lulus 100%. |
