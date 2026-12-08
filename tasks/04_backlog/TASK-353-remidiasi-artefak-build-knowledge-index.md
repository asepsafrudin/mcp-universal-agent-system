# TASK-353: Remediasi Artefak Build (`.next`) pada Knowledge Index

**Dibuat:** 2026-12-08
**Status:** BACKLOG — menunggu persetujuan eksekusi (operasi menghapus data index produksi)
**Priority:** HIGH (memblokir re-baseline SLA chunk)
**Assignee:** TBD
**Terkait:** TASK-352 (audit & report v2), `docs/04-operations/12-namespace-korpus-knowledge.md` §8.2/§8.4

---

## 1. Latar

Audit TASK-352 Fase E membuktikan lonjakan `puu:sipdades:app` 1.388 → 9.942 chunk
**(+8.554)** **bukan** dokumen baru, melainkan artefak build Next.js:

| Direktori | Chunk | Berkas |
|---|---:|---:|
| `.next/server` | 6.817 | 371 |
| `.next/static` | 1.128 | 22 |
| `.next` (root) | 113 | 12 |
| `.next/types` | 35 | 3 |
| **Total `.next/`** | **7.945** | **408** |

`servers/knowledge/tools/database.py::discover_files()` mengecualikan
`.git, __pycache__, .venv, node_modules, .pytest_cache, .ruff_cache, .mypy_cache,
dist, build, .idea, .vscode` — **tidak** `.next` (atau `.turbo`, `out`, `coverage`).
Selama `.next` ada di disk, setiap reindex menyerap ulang artefak tersebut sehingga
delta chunk tidak lagi mencerminkan perubahan pengetahuan.

## 2. Ruang lingkup

### Fase A — Pengecualian artefak build (kode)
- Tambah `.next`, `.turbo`, `out`, `coverage`, `.svelte-kit`, `.nuxt` ke daftar
  pengecualian default `discover_files()` (konstanta bernama, bukan literal tersebar).
- **AC:** tes membuktikan berkas di dalam `.next/` tidak terpilih; korpus lain yang sah
  (mis. `src/app`) tetap terpilih; `servers/tests/test_knowledge_index_hardening.py` tetap hijau.

### Fase B — Pemurnian chunk stale (data, sangat hati-hati)
1. **Backup DB** ke `storage/backups/` + catat ukuran & sha256.
2. Jalankan `python3 scripts/ops/index_knowledge_corpora.py puu:sipdades:app --prune-deleted`
   (dry-run) → verifikasi manifest `storage/reports/knowledge-prune-*.json`
   memuat ±7.945 chunk / 408 berkas.
3. Setelah review manusia: ulangi dengan `--apply-prune`.
4. Verifikasi pasca-aksi: `chunk_count` sipdades turun ±7.945, `files_errors == 0`,
   `verification.complete == true`, dan total DB ≈ 42.868.

### Fase C — Re-baseline & dokumentasi
- Tetapkan baseline baru setelah pemurnian (PASS 9/9, 0 error, jumlah chunk baru).
- Perbarui `docs/04-operations/12-namespace-korpus-knowledge.md` §8.4 dengan angka final
  dan catat tanggal re-baseline.

## 3. Guardrail (non-negotiable)

- **Dilarang** `DELETE`/`TRUNCATE` manual; hanya `prune_deleted_files()` dengan manifest.
- Dry-run **wajib** dijalankan dan manifest ditinjau sebelum `--apply-prune`.
- Abort bila daftar target kosong atau target masih ada di disk (fail-closed).
- Tanpa `sudo`; seluruh artefak laporan ke `storage/`.

## 4. Definition of Done

- [ ] `.next` (dan artefak build lain) tidak lagi masuk index.
- [ ] Backup DB terverifikasi ada sebelum pemurnian.
- [ ] Manifest prune ditinjau; `--apply-prune` dijalankan dengan verifikasi non-kosong.
- [ ] Baseline baru dicatat di dokumen + laporan sesi.
- [ ] `make gate` exit 0.
