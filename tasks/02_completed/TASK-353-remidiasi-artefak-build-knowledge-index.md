# TASK-353: Remediasi Artefak Build (`.next`) pada Knowledge Index

**Dibuat:** 2026-12-08
**Status:** SELESAI 2026-12-09 — artefak build dikecualikan; korpus direset + reindex; baseline baru 42.776 chunk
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
| `.next` (root), `.next/types`, dan sisanya | 158 | 18 |
| **Total `.next/`** | **8.103** | **411** |
| **Sisa korpus nyata (non-`.next`)** | **1.839** | **122** |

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

### Fase B — Pemurnian chunk artefak (data, sangat hati-hati)

> **Catatan penting:** `prune_deleted_files()` **tidak** dapat dipakai di sini karena
> berkas `.next/` **masih ada di disk** (ia hanya memurnikan berkas yang sudah hilang, dan
> menolak target yang masih eksis dengan `TARGET_STILL_EXISTS`).

**Yang dieksekusi (Opsi 1, 9 Des 2026 10:24–10:39 WIB):**

1. Snapshot konsisten: `sqlite_snapshot.py --storage knowledge_v2` →
   `knowledge_v2_20261209T032403Z.db.gz` (159 MB, `integrity=ok`, `sha256` tercatat,
   50.984 chunk di snapshot).
2. Tool baru `scripts/ops/reset_knowledge_corpus.py` (dry-run default, wajib snapshot segar
   + sha256 cocok, manifest lebih dulu, verifikasi pasca-aksi).
3. `puu:sipdades:app`: manifest 9.942 chunk/533 berkas → `--apply` → **9.942 terhapus,
   sisa 0**.
4. `puu:evaluasi-uu23:toolkit` (28 chunk artefak): reset + reindex.
5. Reindex: `index_knowledge_corpora.py puu:sipdades:app` → 113 berkas, **1.762 chunk**,
   1.762 embedding, gate **PASS**, 581 dtk (embed 579 dtk).

### Fase C — Re-baseline & dokumentasi
- Baseline baru: **14 namespace · 42.776 chunk**, seluruhnya ber-embedding, chunk artefak
  tersisa **0** (diverifikasi lewat `BUILD_ARTIFACT_DIRS` terhadap seluruh DB).
- `docs/04-operations/12-namespace-korpus-knowledge.md` §8.2.1 (reset korpus) dan §8.4
  (angka + baseline baru) diperbarui.

## 2.1 Temuan sampingan (belum ditindak)

`TEXT_EXTENSIONS` belum memuat `.tsx`, `.jsx`, `.vue`, `.svelte` — berkas komponen
frontend tidak terindeks. Bukan bagian TASK-353 (perubahan cakupan = keputusan tersendiri);
dijaga oleh tes
`servers/tests/test_knowledge_discover_excludes.py::test_ekstensi_belum_tercakup_terdokumentasi`.



## 3. Guardrail (non-negotiable)

- **Dilarang** `DELETE`/`TRUNCATE` manual; hanya alat resmi dengan manifest
  (`prune_deleted_files()` untuk berkas hilang, `reset_knowledge_corpus.py` untuk artefak
  yang masih ada di disk).
- Dry-run **wajib** dijalankan dan manifest ditinjau sebelum `--apply`/`--apply-prune`.
- Abort bila daftar target kosong atau target masih ada di disk (fail-closed).
- Tanpa `sudo`; seluruh artefak laporan ke `storage/`.

## 4. Definition of Done

- [x] `.next` (dan artefak build lain) tidak lagi masuk index —
      `BUILD_ARTIFACT_DIRS` + tes `test_knowledge_discover_excludes.py`;
      verifikasi DB: chunk di path artefak = **0**.
- [x] Snapshot DB terverifikasi sebelum pemurnian —
      `knowledge_v2_20261209T032403Z.db.gz` (`integrity=ok`, sha256 cocok).
- [x] Manifest reset ditinjau (dry-run) lalu `--apply` dijalankan dengan verifikasi
      non-kosong: 9.942 terhapus = 9.942 di manifest, sisa 0.
- [x] Baseline baru dicatat: **42.776 chunk / 14 namespace**, seluruhnya ber-embedding.
- [x] `make gate` exit 0 (lihat laporan sesi 9 Des 2026).
