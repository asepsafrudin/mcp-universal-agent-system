# TASK-281 Status

**Task:** [TASK-281: Perbaikan Triage Defect (R1–R4)](../02_completed/TASK-281-perbaikan-triage-r1-r4.md)
**Last Updated:** 2026-10-26
**Updated By:** Command Code (sesi L8, penyelesaian perbaikan triage R1–R4)

---

## Current Status: COMPLETED — perbaikan R1–R4 tuntas, deterministik, dan terverifikasi

## Ringkasan

Sesi L8 berhasil menuntaskan perbaikan empat cacat audit (K1–K4) pada mesin dan laporan triage defect L0–L4:
1. **R1 (Taksonomi jujur):** Kode `AMBIGUOUS_SHORT_NUMBER` dihapus dari taksonomi primer dan digantikan oleh `NO_UNIQUE_REGION` (557 butir) yang dirinci ke dalam 4 subkode objektif berdasarkan catatan audit:
   - `SHORT_NUMBER`: 155 butir (terbukti token angka)
   - `DUPLICATE_OCCURRENCE`: 57 butir (frasa/klausa ganda)
   - `PAGE_FOOTER`: 54 butir (nomor halaman / catatan kaki)
   - `UNCLASSIFIED`: 291 butir (NO_REGION tanpa catatan audit spesifik di pointer L4; tidak ada alasan karangan)
2. **R2 (Identitas item unik):** Satu butir = satu item unik (`[SRC-xxx · hlm N · card_path]`). Label hukum (`POLICY_OR_LEGAL_LABEL`) disatukan ke dalam array `labels[]` pada butir `[SRC-007 · hlm 7 · kutipan[0]]` (code `NO_DEFECT`), sehingga 0 ID duplikat.
3. **R3 (Populasi & unit):** Setiap item memiliki atribut `unit` (`butir` / `halaman`). Total dilaporkan terpisah: 994 butir + 68 halaman = **1.062 item unik** (rumus coverage transparan dan reproducible).
4. **R4 (Catatan audit):** Seluruh item membawa kunci `catatan`, `konteks`, dan `rujukan_hukum`. Agregat 266 catatan audit (155 angka + 57 ganda + 54 footer) 100% terverifikasi.

## Progress Checklist

- [x] Audit TASK-280 selesai dengan bukti per klaim
- [x] TASK-281 + rencana fase/gate/AC dibuat di `04_backlog`
- [x] Brief sesi `docs/prompt-sesi-2026-10-26-l8-perbaikan-triage-r1-r4.md` dibuat
- [x] Pointer rencana L8 ditambahkan ke README proyek
- [x] Entri manifest `completed_tasks` ditambahkan setelah penutupan task (`tasks/tasks_manifest.json`)
- [x] **Gate 0:** D1–D4 dijawab owner (`D1=A, D2=A, D3=A, D4=A` via rekomendasi)
- [x] F0 recon read-only + reproduksi baseline (994/557/414/23/64/4/266 cocok)
- [x] F1 R4+R2: field audit (`catatan`, `konteks`, `rujukan_hukum`) + identitas item unik + `labels[]`
- [x] F2 R1: `NO_UNIQUE_REGION` + subkode berbasis `catatan` + hapus fallback palsu
- [x] F3 R3: unit butir/halaman + populasi + regenerasi deterministik (sha256 identik)
- [x] F4 dokumentasi, gate akhir, pindah ke `02_completed`

## Gate 0 — Keputusan Owner (CLOSED)

| Kode | Pertanyaan | Rekomendasi | Status |
| :-- | :-- | :-- | :-- |
| D1 | Nama kode pengganti `AMBIGUOUS_SHORT_NUMBER` | **A** `NO_UNIQUE_REGION` + `subcode`, tetap 6 kode | **A (APPROVED)** |
| D2 | Model identitas item | **A** satu item per butir + `labels[]` | **A (APPROVED)** |
| D3 | Sumber 266 catatan audit | **A** field `catatan` pada pointer JSONL | **A (APPROVED)** |
| D4 | Bentuk total populasi | **A** total terpisah per `unit` | **A (APPROVED)** |

## Verifikasi & Bukti Eksekusi

| Aspek | Status | Detail & Bukti |
| :-- | :-- | :-- |
| Kode | ✅ | `scripts/build_diff_triage.py` skema v1.1.0; perbaikan K7 & K8 `--dry-run` |
| Determinisme | ✅ | Dua `--apply` berturut-turut menghasilkan SHA256 identik:<br>- `diff-triage.json`: `87c5254c6a68f166e942d2ad67bb68644308f7ac6c83d2a1e8151d38b99a3694`<br>- `diff-triage.md`: `790730ba37d686a7c693936060a0eb3c928741f56910de5b9927ec122e389610` |
| Keunikan ID | ✅ | `len(items) == len(set(item_id)) == 1062` (0 ID duplikat) |
| Data kanonik | ✅ | Digest SHA256 gabungan 105 berkas `storage/{extracted,normalized,pointers,geometry,layout}` = `ba375de588609d20f758add3e3f7f68b2152b5d2c02aa2f25b525b5dbe5ac70c`, identik sebelum dan sesudah `--apply` (0 mutasi). Perintah: `find storage/extracted storage/normalized storage/pointers storage/geometry storage/layout -type f -print0 \| sort -z \| xargs -0 sha256sum \| sha256sum`. Catatan: `git status` tidak dipakai sebagai bukti karena direktori kanonik tidak ter-track (`.gitignore` → `workspace/`). |
| Tests | ✅ | `pytest tests/test_diff_triage.py -v`: 8 passed;<br>`pytest tests -q`: 321 passed |
| Verifier | ✅ | `python scripts/verify_output.py`: exit code 0 |
| Manifest | ✅ | `make -C /home/aseps/MCP tasks-check`: sinkron |
| Dokumentasi | ✅ | `README.md` §L7 dikoreksi, AC TASK-280 dianotasi, status report TASK-281 selesai |

## Hasil Triage Defect (Schema v1.1.0)

- **Total item:** 1.062 (994 butir, 68 halaman)
- **Primary Taxonomy:**
  - `NO_UNIQUE_REGION`: 557 butir (52.4%)
  - `NO_DEFECT`: 414 butir (39.0%)
  - `READING_ORDER`: 64 halaman (6.0%)
  - `EXTRACTION_LOSS`: 15 item (1.4% — 11 L0_GAP butir + 4 weak coverage halaman)
  - `CARD_MISMATCH`: 12 butir (1.1% — 8 TIDAK_LITERAL + 3 PARAFRASE + 1 TURUNAN)
- **Subkode `NO_UNIQUE_REGION`:**
  - `SHORT_NUMBER`: 155 butir
  - `DUPLICATE_OCCURRENCE`: 57 butir
  - `PAGE_FOOTER`: 54 butir
  - `UNCLASSIFIED`: 291 butir
- **Multi-Label:**
  - `POLICY_OR_LEGAL_LABEL`: 1 butir (`SRC-007 · hlm 7 · kutipan[0]`)
- **Repair Scope:**
  - `none`: 970 item
  - `upstream`: 79 item (64 reading order + 11 L0_GAP + 4 weak coverage)
  - `card`: 12 item (8 TIDAK_LITERAL + 3 PARAFRASE + 1 TURUNAN)
  - `policy`: 1 item
