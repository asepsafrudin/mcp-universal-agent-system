# TASK-281: Perbaikan Triage Defect (R1–R4) — Taksonomi, Identitas Item, Populasi, dan Catatan Audit

**Dibuat:** 2026-10-26
**Status:** COMPLETED (sesi L8)
**Priority:** HIGH (triage dipakai untuk memprioritaskan repair; label yang salah menyesatkan keputusan)
**Assignee:** Command Code (sesi L8)
**Inisiatif:** Pipeline Paparan UU 23/2014 (L0–L8)
**Terkait:** TASK-280 (penghasil triage; telah diaudit), TASK-277 (L4), TASK-279 (L6)
**Prompt sesi:** `workspace/paparan-uu23-2026/docs/prompt-sesi-2026-10-26-l8-perbaikan-triage-r1-r4.md`
**Target artefak:** `scripts/build_diff_triage.py`, `tests/test_diff_triage.py`,
`storage/reports/diff-triage.{json,md}`, `README.md` §L7, status report TASK-281
**Basis path:** `scripts/`, `storage/`, `tests/`, `docs/`, `README.md` relatif ke
`workspace/paparan-uu23-2026/`; `tasks/` relatif ke root repo.

---

## 1. Latar Belakang

TASK-280 menghasilkan `storage/reports/diff-triage.{json,md}` (1.063 item, 6 kode). Audit
independen 2026-10-26 menemukan empat cacat yang membuat laporan **belum layak dipakai
sebagai dasar prioritas repair**:

| Kode audit | Temuan | Bukti |
| :-- | :-- | :-- |
| **K1** | Seluruh 557 `NO_REGION` dipetakan konstan ke `AMBIGUOUS_SHORT_NUMBER`, termasuk kalimat panjang, nomor putusan, rujukan UU, nomor telepon, dan tanggal. Untuk `catatan` null, evidence mengarang alasan `(kemunculan ganda/angka)`. | `scripts/build_diff_triage.py:232-245`; `storage/reports/diff-triage.md:169-209` |
| **K2** | ID item tidak unik: `[SRC-007 · hlm 7 · kutipan[0]]` muncul dua kali (`NO_DEFECT` + `POLICY_OR_LEGAL_LABEL`), sehingga satu butir dihitung dua kali. Kunci dedupe memakai `code`, tetapi ID yang ditampilkan tidak. | `storage/reports/diff-triage.json:3633-3656`; `build_diff_triage.py:144-164` |
| **K3** | Acceptance criteria triage tidak diimplementasikan apa adanya. AC: 23 residual + 49 halaman `NO_REGION`-only + 64 konflik + 4 weak + 266 catatan = **406**; output memakai populasi lain: 994 pointer-butir + 64 + 4 + 1 policy = **1.063**. Unit butir dan halaman dicampur. | `workspace/paparan-uu23-2026/docs/prompt-sesi-2026-10-25-l7-diff-l0-l4-dan-triage-defect.md:180`; `tasks/02_completed/TASK-280-diff-review-l0-l4-dan-triage-defect.md:123-124` |
| **K4** | Tidak ada field `catatan` pada item triage. 266 catatan audit (155 token angka berdiri sendiri + 54 nomor halaman/kaki + 57 kemunculan ganda) tidak dapat diaudit dari output triage. | `tasks/05_status_reports/TASK-277-status.md:78`; `diff-triage.json` tidak punya kunci `catatan` |

Cacat tambahan yang **tidak** termasuk R1–R4 (dicatat sebagai residual): status report
TASK-280 tidak ada, `--dry-run --apply` tetap menulis, `generated_from` mencantumkan
`layout`/`semantic` yang tidak dibaca, dan catatan “Rencana L7” di README masih future tense.

## 2. Tujuan

1. **R1 — Taksonomi jujur:** klasifikasi `NO_REGION` berdasarkan bukti `catatan`, bukan
   konstanta. Label “angka pendek” hanya boleh muncul bila ada bukti angka/token.
2. **R2 — Identitas item:** satu butir = satu item; label hukum menjadi atribut, bukan item
   kedua. Tidak ada ID duplikat dan tidak ada double-count pada total item.
3. **R3 — Populasi & unit:** setiap item menyatakan `unit` (`butir`/`halaman`); total
   dilaporkan terpisah per unit; rumus populasi didokumentasikan dan dapat direproduksi.
4. **R4 — Catatan audit:** item membawa `catatan`, `konteks`, dan `rujukan_hukum`; agregat
   266 catatan dapat diverifikasi dari output.

## 3. Non-Tujuan (dilarang di task ini)

- Tidak memperbaiki teks kanonik L0–L3 atau kartu L3 (Jalur C tetap ditunda).
- Tidak menulis ke `storage/{extracted,normalized,semantic,pointers,geometry,layout}`.
- Tidak mengubah viewer `storage/diff/*.html`; viewer tidak mengonsumsi `diff-triage.json`.
- Tidak memilih/menghapus temuan; hanya mengklasifikasi dan melaporkan.
- Tidak menjalankan OCR/vision/model bahasa.

## 4. Baseline Terverifikasi (2026-10-26, read-only)

| Metrik | Nilai | Sumber |
| :-- | --: | :-- |
| Pointer L4 | 994 (414 `OK`, 557 `NO_REGION`, 23 residual) | `storage/pointers/*.jsonl`, `pointers-residual.json` |
| Catatan audit | 266 (155 token angka · 54 footer · 57 ganda) | `tasks/05_status_reports/TASK-277-status.md:78` |
| Konflik urutan baca | 64 halaman | `storage/geometry/*.json` |
| Weak coverage | 4 halaman | `storage/reports/fidelity.json` |
| Item triage saat ini | 1.063 = 994 + 64 + 4 + 1 policy | `diff-triage.json` totals |
| ID duplikat | 1 pasang (2 item) | `diff-triage.json:3633-3656` |
| `slide_id` null | 7 item (halaman non-slide) | `diff-triage.json` |

## 5. Keputusan Owner (Gate 0 — WAJIB sebelum F1)

| Kode | Pertanyaan | Opsi | Rekomendasi | Status |
| :-- | :-- | :-- | :-- | :-- |
| **D1** | Nama kode untuk 557 `NO_REGION` | **A** ganti menjadi `NO_UNIQUE_REGION` + `subcode` (`SHORT_NUMBER`/`DUPLICATE_OCCURRENCE`/`PAGE_FOOTER`/`UNCLASSIFIED`), tetap 6 kode · **B** pertahankan nama lama + `subcode` · **C** pecah menjadi 4 kode baru | **A** | **A (APPROVED)** |
| **D2** | Model identitas item | **A** satu item per `(doc,page,card_path)`; `code` = label primer; label hukum masuk `labels[]` · **B** tetap satu baris per kode, tetapi `item_id` menyertakan kode (perubahan minimal) | **A** | **A (APPROVED)** |
| **D3** | Sumber 266 catatan audit | **A** field `catatan` pada `storage/pointers/*.jsonl` (155/54/57) · **B** berkas lain yang owner tunjuk | **A** | **A (APPROVED)** |
| **D4** | Bentuk total populasi | **A** total terpisah per `unit` (`butir`/`halaman`) + `by_primary_code`/`by_label` · **B** satu total datar dengan field `unit` | **A** | **A (APPROVED)** |

## 6. Fase & Gate

| Fase | Isi | Gate (harus lulus sebelum fase berikutnya) |
| :-- | :-- | :-- |
| **F0** | Recon read-only: reproduksi angka baseline, inventaris konsumen `diff-triage.json`, petakan `catatan` → subkode | Hitungan konsisten: 994/557/414/23/64/4/266 (155+54+57); ID duplikat = 1; `slide_id` null = 7; 0 mutasi |
| **F1** | R4 + R2: tambah `catatan`, `konteks`, `rujukan_hukum`; merge policy menjadi `labels[]`; `item_id` unik; bump `schema_version` ke `1.1.0` | `--dry-run` bersih; tes baru (keunikan ID, field audit, label policy); diff < 300 baris |
| **F2** | R1: klasifikasi `NO_REGION` → `NO_UNIQUE_REGION` + `subcode` berbasis `catatan`; `UNCLASSIFIED` eksplisit untuk `catatan` null; hapus teks fallback yang mengarang alasan | Distribusi subkode dapat dihitung; 0 item “angka pendek” tanpa bukti angka; tes lulus |
| **F3** | R3: tambah `unit`, total per unit, `coverage`/rumus populasi; regenerasi `--apply`; determinisme | Dua `--apply` menghasilkan sha256 identik; total per unit konsisten; `pytest` hijau |
| **F4** | Dokumentasi & penutupan: koreksi README §L7, anotasi AC TASK-280, status report, manifest, pindah task ke `02_completed` | `pytest`, `verify_output.py`, `make tasks-check` hijau dengan log; digest SHA256 kanonik identik sebelum/sesudah |

## 7. Acceptance Criteria (terukur)

- [x] **R1:** kode `AMBIGUOUS_SHORT_NUMBER` tidak lagi ada (D1=A). Setiap item `NO_REGION`
      memiliki `subcode`; `catatan` null → `UNCLASSIFIED`, bukan alasan karangan.
- [x] **R1:** tidak ada item berlabel `SHORT_NUMBER` yang `teks`-nya bukan angka/token angka.
- [x] **R2:** `len(items) == len(unique(item_id))`; 0 ID duplikat.
- [x] **R2:** total `by_primary_code` = `len(items)`; `by_label` dilaporkan terpisah dan
      boleh melebihi `len(items)` dengan catatan eksplisit (multi-label).
- [x] **R2:** butir Pasal 245 (`SRC-007 · hlm 7 · kutipan[0]`) muncul **satu** item dengan
      `code=NO_DEFECT` dan `labels` memuat `POLICY_OR_LEGAL_LABEL`.
- [x] **R3:** setiap item punya `unit` ∈ {`butir`,`halaman`}; total per unit dilaporkan.
- [x] **R3:** `coverage.population` mendokumentasikan rumus aktual dan hasilnya dapat
      direproduksi dari sumber (bukan angka hardcoded di prosa).
- [x] **R4:** setiap item punya kunci `catatan` (boleh `null`), `konteks`, `rujukan_hukum`.
- [x] **R4:** agregat `catatan` = 266 (155 token angka + 54 footer + 57 ganda) atau selisih
      dijelaskan per butir.
- [x] **Determinisme:** dua `--apply` berturut-turut menghasilkan sha256 identik untuk
      `diff-triage.json` dan `diff-triage.md`.
- [x] **Zero canon mutation (bukti hash, bukan `git status`):** digest SHA256 gabungan 105
      berkas `storage/{extracted,normalized,pointers,geometry,layout}` =
      `ba375de588609d20f758add3e3f7f68b2152b5d2c02aa2f25b525b5dbe5ac70c`, identik sebelum dan
      sesudah `--apply`. Perintah: `find storage/extracted storage/normalized storage/pointers
      storage/geometry storage/layout -type f -print0 | sort -z | xargs -0 sha256sum | sha256sum`.
      (`git status` tidak valid sebagai bukti karena direktori kanonik tidak ter-track.)
- [x] **Test:** tes baru mencakup keunikan ID, subkode taksonomi, kelengkapan field audit,
      total per unit, dan determinisme; `pytest tests -q` hijau (321 passed).
- [x] **Dokumentasi:** README §L7 dikoreksi (hapus klaim “557 angka pendek”); AC TASK-280
      diberi anotasi temuan audit; status report TASK-281 terisi.
- [x] **Gate:** `pytest tests -q`, `verify_output.py`, `make -C /home/aseps/MCP tasks-check`
      hijau; log/exit code dilampirkan di status report.

## 8. Risiko & Mitigasi

| Risiko | Mitigasi |
| :-- | :-- |
| Perubahan skema memutus konsumen `diff-triage.json` | F0 inventaris konsumen (`grep -r "diff-triage"`); hanya docs yang memakai; bump `schema_version` 1.1.0 |
| Headline berubah drastis vs laporan TASK-280 | Sertakan blok `baseline_2026-10-26` (peta kode lama → baru, 557 → subkode) |
| `UNCLASSIFIED` membengkak | Laporkan eksplisit; jangan sembunyikan di `SHORT_NUMBER`; sediakan contoh per subkode |
| Double-count pindah ke `by_label` | Pisahkan `by_primary_code` (partisi) dan `by_label` (multi-label); jangan menjumlahkan keduanya |
| Mutasi tak sengaja ke kanonik | Skrip hanya menulis `storage/reports/`; verifikasi digest SHA256 gabungan berkas kanonik sebelum/sesudah (bukan `git status`, karena kanonik tidak ter-track) |
| Scope creep ke repair L0/L3 | Non-tujuan §3; semua usulan repair tetap `repair_scope` di laporan |
| Diff > 300 baris per fase | Pecah F1–F4; jika melebihi, buat sub-fase 281-F1a/F1b |

## 9. Dependensi

- Depends on: TASK-280 (artefak triage & audit), TASK-277 (semantik `catatan`/`OK`/`NO_REGION`).
- Blocks: task repair kanonik L0/L3 (belum dibuat) — triage harus benar sebelum dipakai.

## 10. Catatan Operasional

- Interpreter `/home/aseps/MCP/.venv/bin/python`; **dilarang `sudo`**.
- Artefak hanya di `storage/reports/`; jangan menulis ke source/kanonik.
- `--dry-run` tetap default; `--apply` hanya setelah gate fase dan persetujuan owner.
- Baca penuh `scripts/build_diff_triage.py` (458 baris) sebelum mengubah.
- Jangan merekonsiliasi 19 temuan hukum level-kartu di sini; task ini hanya memperbaiki
  mesin/laporan triage.

## 11. Definition of Done

- [x] Semua AC §7 tercentang dengan bukti yang dapat dijalankan ulang.
- [x] `diff-triage.json`/`.md` diregenerasi deterministik; tidak ada ID duplikat.
- [x] 266 catatan audit terwakili dan terverifikasi.
- [x] README §L7 + anotasi TASK-280 + status report TASK-281 selesai.
- [x] Task dipindah ke `tasks/02_completed/`; manifest tersinkron; `make tasks-check` hijau.
- [x] 0 mutasi kanonik dibuktikan dengan digest SHA256 gabungan 105 berkas kanonik (identik sebelum/sesudah `--apply`).

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-26 | BACKLOG | Command Code (audit TASK-280) | Task dibuat dari audit R1–R4; belum ada kode atau mutasi data |
| 2026-10-26 | COMPLETED | Command Code (sesi L8) | R1–R4 selesai, schema v1.1.0, 1.062 item unik, determinisme sha256, gate penuh hijau |
