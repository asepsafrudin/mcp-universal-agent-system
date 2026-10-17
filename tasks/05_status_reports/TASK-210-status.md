# TASK-210 Status

**Task:** [TASK-210: Review Manual Berkas Klaster Nol-Record](../02_completed/TASK-210-review-manual-berkas-nol-record.md)  
**Last Updated:** 2026-10-17 13:20  
**Updated By:** agent

---

## Current Status: **COMPLETED** (diarsipkan ke `tasks/02_completed/`)

## Progress Checklist
- [x] Fase A — Rekon read-only kedua berkas + klasifikasi
- [x] Fase B — `KL-02` atomize+ingest **SELESAI** (#23); `KL-14` nol-butir sah **SELESAI** (#24)
- [x] Isolasi output harness uji `test_architecture_consistency.py` → `storage/…/test_output/` (berkas kanonik tak tersentuh)
- [x] Arsip task (`01_active` → `02_completed`) + `tasks_manifest.json` (→ `completed_tasks`)

## Hasil Fase A (klasifikasi terverifikasi)
| Berkas | Kode | Klasifikasi | Dasar |
| :--- | :--- | :--- | :--- |
| `SARM_KL_02_Kemhan_clean.md` | `SARM-KL-02` | **`ada-terlewat`** | 2 usulan nyata (Pasal 10(1) & 49(3)); dihasilkan harness uji, tak pernah masuk batch produksi |
| `SARM_KL_14_Kemenhub_Suplemen_clean.md` | `SARM-KL-14` | **`nol-butir sah`** | hanya surat pengantar; matriksnya di berkas `KL_15` (3 record) |

## Tindak lanjut
- **KL-02** (#23): generator baru `scripts/batch_extract_pertahanan.py` → `batch_kl_pertahanan.jsonl`; masuk `BATCH_FILES` (8→9). Master 837→**839** (diff +2 KL-02, 0 record lama berubah); `target_uu23` 456/297/86; `asal_instansi` kosong 0.
- **KL-14** (#24): registry `NOL_BUTIR` di `scripts/build_doc_manifest.py` → manifest memuat array `dokumen_nol_butir` + `summary.n_dokumen_nol_butir` (`nol_butir: true`, `merujuk_ke: KL_15`, `status_triase: TERVERIFIKASI_NOL_BUTIR`). **Agregat record tak berubah** (44 dok / 839 rec / 297 lampiran).
- **Kanal publik redline** (turunan master): MD + storage HTML + `public/assets` + arsip `serve/` disegerkan ke 839; `GET /arsip/…redline.html` terbukti memuat `SARM-KL-02-001`.

## Verification
| Aspek | Status | Detail |
|-------|--------|--------|
| Code | ✅ | `scripts/batch_extract_pertahanan.py` (baru) · `compile_master_dataset.py` (+1 batch) · `build_doc_manifest.py` (registry NOL_BUTIR) |
| Tests | ✅ | lint master **839 LOLOS** · 8 batch OK · kontrol determinisme `--apply` byte-identik |
| Data | ✅ | master 837→839 · manifest 44 dok / 839 rec / 297 lampiran · `tak_terpetakan=0` · `nol_butir=1` |
| DB | ✅ | baseline PG `uu23_lampiran_kewenangan` **492** · **164/164/164** (terjaga) |
| Publikasi | ✅ | `public/assets` + `arsip_html_publik` = 839; PII scan bersih; aset lain byte-identik |
| Docs | ✅ | keputusan **#23/#24** + §B.10/§B.11 · README · lanjut.md · sesi-review |

## Blockers
Tidak ada. Seluruh AC terpenuhi.

## Next Steps
Tidak ada (task selesai & diarsipkan). Pekerjaan lanjutan berada di TASK lain:
- **TASK-207** (metrik gerbang 3-kelas) — memblokir Fase 5 TASK-206.
- **TASK-206** Fase 2–4 (remediasi konformansi).
- **TASK-209** sisa (konfirmasi akses dari sisi Windows).
