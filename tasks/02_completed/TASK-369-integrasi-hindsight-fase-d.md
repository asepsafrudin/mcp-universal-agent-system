# TASK-369: Fase D Proposal 42 — Integrasi Hindsight (`POST /hindsight/experience`) + Hook `octofs_edit`/`octofs_patch`

**Dibuat:** 2026-12-30  
**Status:** ✅ COMPLETED  
**Priority:** MEDIUM  
**Assignee:** Zed Agent  
**Terkait:** [`Proposal 42 §6 Fase D / §7 G4`](../../docs/09-proposals/42-adopsi-selektif-repo-kimi-fs-mcp-cli-anything.md), [`dok 17 §6/§11`](../../docs/02-architecture/17-lineage-modular-mcp-vs-kimi.md), [`TASK-367`](./TASK-367-fase-b-integrasi-octofs-fs-mcp-modul-fs.md)

---

## Deskripsi

Mengeksekusi **Fase D Proposal 42 (bagian Hindsight)** setelah penangguhan K3 dicabut: verifikasi read-only skema/dimensi/route repo publik `multiple-mcp-server-by-kimi@d522be9`, lalu integrasi ke `mcp-rust-hub`:

1. Route `POST /hindsight/experience` **hanya** di modul `memory` (axum `http.rs`, kondisional `Module::Memory`).
2. Penyimpanan Hindsight di SQLite terpisah `storage/admin_data/hindsight_v2.db` (tabel `hindsight_experiences`, `hindsight_learnings`, `hindsight_fts`; embedding 768-d `BLOB` f32-LE) — **tidak menyentuh** `memory_v2.db` maupun PostgreSQL.
3. Hook best-effort di modul `fs`: `octofs_edit`/`octofs_patch` (sukses & gagal) menambahkan field `hindsight`; env `FS_MCP_HINDSIGHT_URL`, `FS_MCP_HINDSIGHT_ENABLED` (default `true`), `FS_MCP_HINDSIGHT_TIMEOUT_SECONDS` (default `5`); kegagalan hook tidak pernah menggagalkan operasi file; menghormati `--read-only`.
4. `hindsight_search_advice`/`hindsight_stats` **tidak** diekspos (internal dulu — evaluasi setelah data terbukti).

**Gate 0 (disetujui owner 2026-12-30, semua rekomendasi agent):**

| Kode | Keputusan |
|---|---|
| D1 | SQLite terpisah `storage/admin_data/hindsight_v2.db` (paritas repo, tanpa menyentuh PG produksi) |
| D2 | Embedding 768-d (`nomic-embed-text`); `hindsight_experiences` + `hindsight_learnings` + `hindsight_fts`; `CREATE TABLE IF NOT EXISTS`; tanpa ubah tabel existing; hub Rust tanpa `sqlite-vec` → `BLOB` f32 + L2/ FTS |
| D3 | Route `POST /hindsight/experience` hanya modul memory; payload `{tool, path, root, result, action_taken}`; `{"status":"retained","experience_id"}` / `learning_id` saat reflect; invalid JSON → 400; modul lain → 404 |
| D4 | Hook `octofs_edit`/`octofs_patch` (sukses & gagal) field `hindsight`; env `FS_MCP_HINDSIGHT_URL`, `FS_MCP_HINDSIGHT_ENABLED` (default true), `FS_MCP_HINDSIGHT_TIMEOUT_SECONDS` (default 5); best-effort |
| D5 | Metadata saja (path relatif, status/error ringkas, ukuran); tanpa isi file/secret; reflect hanya saat gagal |
| D6 | Internal dulu (tanpa tool baca advice) |

Laporan verifikasi read-only: `storage/reports/hindsight-verification-2026-12-30.md`.

## Acceptance Criteria

- [x] **AC-D1:** Hindsight `retain` + `reflect` lulus tes pada embedding `nomic-embed-text` 768-d; kegagalan hook tidak menggagalkan `octofs_edit`/`octofs_patch`.
- [x] **AC-D2:** Route `POST /hindsight/experience` hanya terpasang di modul `memory` (GET → 405 di :8004, 404 di :8020); JSON invalid → 400; payload `{tool,path,root,result,action_taken}`.
- [x] **AC-D3:** Skema Hindsight idempoten di DB terpisah (`MEMORY_HINDSIGHT_DB_PATH` override); embedding tersimpan `BLOB` `768*4` byte; `hindsight_fts` terisi; tabel `memories`/`memory_fts` tidak berubah.
- [x] **AC-D4:** Hook `fs` menambah `hindsight` (sukses & gagal); `disabled`/`skipped`/`read-only`/`error` sesuai D4; audit JSONL tetap ditulis; server Hindsight mati/timeout tidak menggagalkan edit/patch.
- [x] **AC-D5:** Gate: `cargo fmt --check`, `cargo clippy --release --all-targets -D warnings`, `cargo test --lib` (50 passed), `cargo build --release` hijau; `pytest servers/tests/test_rust_fs_parity.py servers/tests/test_rust_memory_parity.py` 9 passed; `servers/tests/test_rust_hindsight.py` 3 passed; `mcp_servers.py status` 12/12 healthy.
- [x] **AC-D6:** Rollback satu langkah: `FS_MCP_HINDSIGHT_ENABLED=false` → `{"status":"disabled"}`; tanpa URL → `{"status":"skipped"}`; hapus `storage/admin_data/hindsight_v2.db` (belum dibuat di produksi sampai hook diaktifkan).
- [x] **AC-D7:** Retensi (Gate 0 D5): prune di `retain()` — `HINDSIGHT_MAX_ROWS` (default 2000) dan `HINDSIGHT_RETENTION_DAYS` (default 90), nilai `0` = nonaktif; baris `hindsight_fts` dibersihkan manual + learning via `ON DELETE CASCADE`.

## Subtasks

- [x] **369-A:** Verifikasi read-only repo publik `d522be9` (hindsight_engine.py, pg_hindsight_engine.py, schema.py, octofs/hindsight.py, memory/server.py, rust/fs-mcp/src/{toolsets/octofs.rs,config.rs}, shared/config.py) + runtime lokal (Ollama 768-d, SQLite 14 tabel 0 hindsight, PG 74 tabel 0 hindsight, probe route 404) → laporan `storage/reports/hindsight-verification-2026-12-30.md`.
- [x] **369-B:** Gate 0 D1–D6 disetujui owner (2026-12-30).
- [x] **369-C:** Modul `memory`: `modules/memory/hindsight.rs` (skema, store, reflect + embed Ollama `/api/embed` fallback `/api/embeddings`, panduan kegagalan, `search_advice` FTS internal, unit test) + `http.rs` route kondisional `Module::Memory`.
- [x] **369-D:** Modul `fs`: `modules/fs/hindsight.rs` (hook best-effort HTTP `reqwest::blocking`), env flag di `config.rs`, tempel di `octofs_edit`/`octofs_patch` (`tools.rs`) dengan snapshot sebelum `hindsight`, gerbang `read_only`.
- [x] **369-E:** Tes: `servers/tests/test_rust_hindsight.py` (3 test: route retain/reflect 768-d, hook retain + audit + 404 route fs, best-effort mati/timeout/disabled/skipped/read-only); penyesuaian `test_rust_fs_parity.py` (field aditif `hindsight`).
- [x] **369-F:** Build & restart `memory` + `fs`, verifikasi 12/12 healthy dan route live; dokumentasi (Proposal 42 Fase D, dok 17 §11) + sinkron manifest.
- [x] **369-G:** Retensi D5 (`HINDSIGHT_MAX_ROWS`/`HINDSIGHT_RETENTION_DAYS`) + tes; aktivasi hook lewat `config/env/.env.core` (`FS_MCP_HINDSIGHT_URL`) + restart; isolasi tes dari fallback env file.

## Hasil (2026-12-30)

- **Repo publik (bukti):** bug 1536→768 sudah diperbaiki di `hindsight_engine.py` (`_vec_schema_sql(dimension)` + `ensure_db()` rebuild/backfill); `pg_hindsight_engine.py` memakai `vector(768)` hardcode; `shared/config.py:48` `ollama_embedding_dimension: int = 768`; route `POST /hindsight/experience` di `servers/memory/server.py:34-58` (400 invalid JSON, 200 status dict, 500 exception); env hook `rust/fs-mcp/src/config.rs:60-72`.
- **Runtime lokal (read-only):** Ollama `nomic-embed-text` = **768** dimensi; SQLite `memory_v2.db` 14 tabel (0 hindsight); PostgreSQL `public` 74 tabel (0 `%hindsight%`); route `/hindsight/experience` sebelumnya 404 di :8004 dan :8020.
- **Implementasi Rust:** `services/mcp-rust-hub/src/modules/memory/hindsight.rs` (baru), `modules/memory/mod.rs`, `services/mcp-rust-hub/src/http.rs` (route kondisional + handler 400/500), `modules/fs/hindsight.rs` (baru), `modules/fs/config.rs`, `modules/fs/mod.rs`, `modules/fs/tools.rs`, `modules/fs/testutil.rs`.
- **Tes Rust:** 50 passed (44 lama + 6 baru Hindsight: truncate, guidance, build_records, retain+reflect 768-d + FTS, dimensi mismatch, experience hilang).
- **Tes Python:** `test_rust_hindsight.py` 3 passed; `test_rust_fs_parity.py` + `test_rust_memory_parity.py` 9 passed.
- **Gate:** `cargo fmt -p mcp-rust-hub -- --check` bersih; `cargo clippy -p mcp-rust-hub --release --all-targets -- -D warnings` bersih; `cargo build -p mcp-rust-hub --release` sukses.
- **Layanan:** `mcp_servers.py restart memory fs` → `12/12 healthy, 12/12 ready`; probe `GET :8004/hindsight/experience` = **405** (route terpasang, hanya POST); `GET :8020/hindsight/experience` = **404** (tidak terpasang di modul `fs`).
- **Prod DB belum dibuat:** `storage/admin_data/hindsight_v2.db` belum ada (route membuat skema secara lazy saat dipanggil; hook produksi belum diaktifkan).
- **Aktivasi hook (operator):** `FS_MCP_HINDSIGHT_URL=http://127.0.0.1:8004/hindsight/experience` sudah ditambahkan owner ke `config/env/.env.core`; hook HTTP `fs` (:8020) aktif dan smoke test `octofs_edit` → `hindsight: {"status":"retained",...}` + 1 baris `hindsight_experiences` (DB smoke dihapus kembali). Proses `fs` stdio Zed perlu **reload terakhir** agar memuat env + binary terbaru.
- **Retensi (Gate 0 D5, pasca-review):** `prune()` di `retain()` — hapus experience lebih tua dari `HINDSIGHT_RETENTION_DAYS` (default 90) lalu sisakan `HINDSIGHT_MAX_ROWS` (default 2000) terbaru; `0` = nonaktif; FTS dibersihkan manual, learning ikut cascade FK. Unit test 52 passed (2 baru: prune umur/jumlah + prune via `retain_with_policy`); tes Python 13 passed (1 baru: `HINDSIGHT_MAX_ROWS=1`).

## Dependensi

- Depends on: Proposal 42 K3 (dicabut selektif untuk Hindsight, Gate 0 D1–D6), TASK-367 (modul `fs`), TASK-365 (pola modul `mcp-rust-hub`)
- Blocks: None

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Hook menambah latensi edit/patch | Timeout pendek (`FS_MCP_HINDSIGHT_TIMEOUT_SECONDS`, default 5 dtk saran turunkan 2 dtk), best-effort, tanpa URL → `skipped` tanpa HTTP |
| Kegagalan Hindsight/Ollama menggagalkan operasi file | Hook hanya mengisi field `hindsight`; `reflect` menyimpan learning tanpa vektor bila Ollama gagal |
| PII/isi file bocor ke DB Hindsight | Metadata saja (`tool`, `path`, `root`, ringkasan outcome/error ≤ 400/120 karakter, ukuran) |
| Kolisi tabel dengan memory/PG | DB terpisah `hindsight_v2.db`; tenant tabel `hindsight_*`; `memories`/`ltm_memory` tidak disentuh |
| `sqlite-vec` tidak ada di rusqlite bundled | Embedding `BLOB` f32-LE + FTS5; vector search Rust ditunda sampai dibutuhkan |
| Regresi parity `octofs_edit`/`octofs_patch` | Field `hindsight` aditif; parity test menormalkan field tersebut |

## Catatan

- Fase C (`cli-anything`) dan perluasan namespace CLI **tidak** disentuh (sudah dihentikan sejak G1 gagal, TASK-366).
- `hindsight_search_advice`/`hindsight_stats` internal dulu (D6); fungsi `search_advice` FTS tersedia di Rust tetapi belum diekspos sebagai tool/route.
- Rollback: (1) `FS_MCP_HINDSIGHT_ENABLED=false` → `disabled`; (2) kosongkan `FS_MCP_HINDSIGHT_URL` → `skipped`; (3) hapus `storage/admin_data/hindsight_v2.db` — tanpa migrasi balik, tanpa menyentuh DB memory/PG.
- Sumber referensi: repo publik `multiple-mcp-server-by-kimi@d522be9` (MIT).

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-12-30 | BACKLOG | Zed Agent | Task dibuat dari Proposal 42 §6 Fase D setelah verifikasi read-only + Gate 0 D1–D6 disetujui owner |
| 2026-12-30 | ✅ COMPLETED | Zed Agent | Route `POST /hindsight/experience` (modul memory), hook best-effort `octofs_edit`/`octofs_patch`, skema SQLite terpisah 768-d + FTS; gate Rust/Python hijau; restart memory+fs → 12/12 healthy; rollback flag & tanpa URL teruji |
| 2026-12-30 | ✅ COMPLETED | Zed Agent | Retensi D5 ditambahkan (`HINDSIGHT_MAX_ROWS` 2000 / `HINDSIGHT_RETENTION_DAYS` 90, prune di `retain()`); hook diaktifkan via `config/env/.env.core`; smoke test HTTP fs `retained`; tes diisolasi dari fallback env file (`FS_MCP_HINDSIGHT_URL=""`) |
