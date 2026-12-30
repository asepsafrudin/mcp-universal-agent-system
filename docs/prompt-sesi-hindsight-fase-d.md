# Prompt Sesi Baru — Fase D Proposal 42: Verifikasi & Integrasi Hindsight (Tahap Read-Only)

> Berkas ini berisi prompt siap-paste untuk sesi baru. Tempel **hanya blok terfence di bawah** sebagai pesan pertama.
> Status per 2026-12-30: **belum ada implementasi**; Fase A ✅ (G1 tidak lulus), Fase B ✅ (TASK-367 modul `fs`), Fase C ❌ dihentikan (G1 gagal), Fase D ⏸️ ditunda — sesi ini hanya **verifikasi read-only Hindsight**, belum menulis kode/skema.

```text
BACA DULU (urut):
1. docs/09-proposals/42-adopsi-selektif-repo-kimi-fs-mcp-cli-anything.md (bagian §6 Fase D, §7 G4, §8 K3 — Hindsight ditangguhkan sampai verifikasi skema 768-d + migrasi tabel)
2. docs/02-architecture/17-lineage-modular-mcp-vs-kimi.md (§6 cacat 1536-d vs 768-d; §11 review ulang 2026-12-30)
3. docs/09-proposals/05-adr-lineage-hub-vs-repo-publik.md (§10 review ulang; prosedur §6)
4. services/mcp-rust-hub/src/http.rs (route HTTP yang ada: /health, /health/ready, /tools, /tools/call, /tools/{tool_name}, /messages/, /registry, /stats — TIDAK ada /hindsight/experience)
5. services/mcp-rust-hub/src/modules/memory/{mod,db,tools}.rs + services/mcp-rust-hub/src/modules/fs/tools.rs (saat ini TANPA field `hindsight`)
6. config/ollama.yaml (default_model nomic-embed-text = 768 dimensi) + shared/embedding_client.py
7. tasks/template.md + tasks/tasks_manifest.json (konvensi task; nomor berikutnya yang tersedia, saat ini TASK-368)

KONTEKS TERVERIFIKASI (2026-12-30, read-only):
- Tabel hindsight di SQLite `storage/admin_data/memory_v2.db`: TIDAK ADA (0 tabel cocok '%hindsight%'); `storage/admin_data/hindsight.db` tidak ada.
- Tabel hindsight di PostgreSQL public (74 tabel, termasuk ltm_memory, memories, project_memories): TIDAK ADA.
- Kode `hindsight` di `services/mcp-rust-hub/src`: TIDAK ADA (grep 0 hasil); route `/hindsight/experience` belum terpasang.
- Modul `fs` Rust (octofs_edit/octofs_patch) belum mengirim hook hindsight; implementasi hanya audit JSONL.
- Ollama embedding default: `nomic-embed-text` (768 dimensi) — `config/ollama.yaml`; hub LTM memakai pgvector dengan dimensi ini.
- Sumber referensi repo publik `multiple-mcp-server-by-kimi` (commit `d522be9`, 29 Des 2026): `servers/memory/hindsight_engine.py`, `servers/memory/pg_hindsight_engine.py`, `servers/memory/schema.py`, `servers/octofs/hindsight.py`, `servers/memory/server.py` (custom route POST /hindsight/experience), `rust/fs-mcp/src/toolsets/octofs.rs` (hindsight_status via FS_MCP_HINDSIGHT_URL). Dulu bug: `hindsight_vec` FLOAT[1536] vs embedding 768-d → selalu gagal (dok 17 §6).
- Keputusan terkait yang tetap berlaku: K3 Proposal 42 — Hindsight ditangguhkan sampai verifikasi skema 768-d + migrasi tabel; Fase C (`cli-anything`) dihentikan karena G1 gagal (klien aktif 42 tool = 4.413 token, baseline 154 tool = 22.820 token). Perluasan namespace CLI TIDAK dijalankan.
- Status layanan saat ini: 12 server modular healthy/ready (fs :8020 runtime Rust `mcp-rust-hub --module fs`; memory :8004 runtime Rust `mcp-rust-hub --module memory`); Zed memakai mcp-rust-hub stdio untuk fs.

TUGAS:
1. Verifikasi read-only repo publik: ambil file referensi (mis. `gh api repos/asepsafrudin/multiple-mcp-server-by-kimi/contents/servers/memory/hindsight_engine.py?ref=d522be9` atau clone ke /tmp/kimi-repo), lalu jawab: apakah bug dimensi 1536→768 sudah diperbaiki di `hindsight_engine.py`/`pg_hindsight_engine.py`/`schema.py`? Bagaimana skema tabelnya (nama, kolom, indeks vektor/FTS)? Bagaimana kontrak route POST `/hindsight/experience` (request/response, status code) di `servers/memory/server.py`?
2. Verifikasi read-only runtime lokal: cek dimensi embedding aktual via Ollama (`http://localhost:11434/api/embeddings`, model `nomic-embed-text`) — keluarkan panjang array; cek apakah layanan memory sudah punya custom route (GET/POST probe read-only, tanpa menulis data); cek skema SQLite memory yang ada (`storage/admin_data/memory_v2.db`) dan koneksi PG (read-only) untuk memastikan tidak ada kolisi nama tabel `hindsight_*`.
3. Analisis kesiapan integrasi ke `mcp-rust-hub` (modul `memory` dan `fs`): di mana menambah route `POST /hindsight/experience` (axum router di `http.rs`, hanya modul memory), bagaimana penyimpanan SQLite/embedding di modul memory Rust (deque/connection pattern di `memory/db.rs`), dan bagaimana modul `fs` memanggil hook (HTTP client reqwest yang sudah ada di Cargo.toml) dengan field respons `hindsight` pada `octofs_edit`/`octofs_patch` (sukses & gagal), plus env flag.
4. Susun rencana minimal + estimasi risiko/migrasi: tabel baru vs skema existing, idempoten, tidak mengubah tabel memory/LTM; jalur rollback (tanpa tabel baru = hapus file DB baru / disable flag); dampak latensi edit/patch (timeout ketat, best-effort).
5. GATE 0 — keputusan owner (BERHENTI di Gate 0, jangan menulis kode/migrasi sebelum dijawab):
   - D1: Backend penyimpanan Hindsight: SQLite terpisah `storage/admin_data/hindsight_v2.db` (rekomendasi, paritas repo, tidak menyentuh PG produksi) atau PostgreSQL pgvector (tabel baru)? 
   - D2: Skema & dimensi: embedding 768-d (`nomic-embed-text`), tabel `hindsight_experiences` + `hindsight_learnings` + FTS; idempoten `CREATE TABLE IF NOT EXISTS`; tanpa mengubah tabel existing. Setujui?
   - D3: Kontrak route: `POST /hindsight/experience` di modul `memory` (payload `{tool, path, root, result, action_taken}`; respons `{"status":"retained","experience_id":...}` / `learning_id` saat reflect; invalid JSON → 400; selain modul memory → 404/tidak terpasang). Setujui?
   - D4: Hook di modul `fs`: `octofs_edit` dan `octofs_patch` (sukses & gagal) menambahkan field `hindsight`; env `FS_MCP_HINDSIGHT_URL`, `FS_MCP_HINDSIGHT_ENABLED` (default true), `FS_MCP_HINDSIGHT_TIMEOUT_SECONDS` (default 5); kegagalan hook TIDAK PERNAH menggagalkan edit/patch. Rekomendasi: ya. Setujui?
   - D5: Kebijakan data (privasi/PII): hanya simpan metadata (tool, path relatif, status/error ringkas, ukuran) — JANGAN simpan isi file penuh atau secret; reflect hanya saat gagal; retensi/batas ukuran? Rekomendasi: metadata saja + cap jumlah baris/umur.
   - D6: Apakah perlu mengekspos tool baca advice (`hindsight_search_advice`/`hindsight_stats`) di modul memory sekarang, atau simpan internal dulu? Rekomendasi: internal dulu, evaluasi setelah terbukti ada data.
6. Setelah Gate 0 dijawab: buat laporan verifikasi `storage/reports/hindsight-verification-<tanggal>.md` (temuan read-only + keputusan D1–D6 + rencana implementasi), lalu buat task backlog `tasks/04_backlog/TASK-<berikutnya>-integrasi-hindsight-fase-d.md` mengikuti `tasks/template.md` dan sinkronkan manifest via `.venv/bin/python scripts/maintenance/sync_tasks_manifest.py`. Implementasi kode hanya setelah owner menyetujui; jangan menyentuh Fase C/namespace CLI.

BATASAN / GUARDRAIL:
- Tahap 1–5 (sampai Gate 0 dijawab) STRICTLY READ-ONLY: jangan membuat tabel/migrasi, jangan menulis ke SQLite/PG, jangan mengubah kode, jangan restart/mematikan layanan, jangan commit/push.
- Jangan menebak skema/versi: buktikan dengan isi file repo pada commit `d522be9`, output query read-only, dan output dimensi embedding Ollama.
- Jangan menyentuh tabel existing (`memories`, `ltm_memory`, `knowledge_documents`, dll.) dan jangan menambah tabel ke PG produksi tanpa persetujuan owner.
- Hook harus best-effort: kegagalan Hindsight/Ollama tidak boleh menggagalkan `octofs_edit`/`octofs_patch`; gunakan timeout pendek; hormati `--read-only` modul fs.
- Hormati konvensi repo: no sudo, centralized venv `/home/aseps/MCP/.venv`, laporan mentah di `storage/reports/` (gitignored), tanpa residu di root, tanpa `--no-verify`.
- Jangan mengubah `servers/core`; modul `fs` tetap aditif. Jangan menyalakan kembali Fase C (`cli-anything`) atau perluasan namespace CLI.

PERINTAH TERSEDIA:
- Ambil sumber repo publik: `gh api repos/asepsafrudin/multiple-mcp-server-by-kimi/contents/servers/memory/hindsight_engine.py?ref=d522be9 --jq .content | base64 -d` (atau clone /tmp/kimi-repo)
- Dimensi embedding: `curl -s http://localhost:11434/api/embeddings -d '{"model":"nomic-embed-text","prompt":"dim-check"}'`
- Cek tabel SQLite: `.venv/bin/python -c "import sqlite3;c=sqlite3.connect('file:storage/admin_data/memory_v2.db?mode=ro',uri=True);print([r[0] for r in c.execute(\"select name from sqlite_master where type='table'\")])"`
- Cek route layanan: `curl -s http://127.0.0.1:8004/health` / probe `POST http://127.0.0.1:8004/hindsight/experience` (hanya jika aman — kirim payload uji ke DB terpisah atau hindari di tahap read-only; lebih baik baca kode router)
- Gate Rust (setelah implementasi disetujui): `cargo fmt -p mcp-rust-hub -- --check`, `cargo clippy -p mcp-rust-hub --release --all-targets -- -D warnings`, `cargo test -p mcp-rust-hub --lib`, `cargo build -p mcp-rust-hub --release`
- Gate Python: `.venv/bin/python -m pytest servers/tests/test_rust_fs_parity.py servers/tests/test_rust_memory_parity.py -q`
- Sinkron task: `.venv/bin/python scripts/maintenance/sync_tasks_manifest.py`

DELIVERABLE:
(a) Laporan verifikasi `storage/reports/hindsight-verification-<tanggal>.md`: status bug 1536→768 di repo publik, skema tabel referensi, kontrak route, dimensi embedding aktual, kondisi DB lokal (tidak ada tabel hindsight), rencana integrasi minimal + risiko/rollback;
(b) Ringkasan Gate 0 D1–D6 dengan rekomendasi agent + jawaban owner;
(c) Setelah disetujui: implementasi route + hook + tes (retain/reflect lulus pada 768-d; kegagalan hook tidak menggagalkan edit/patch; audit tetap jalan), laporan hasil gate Rust/Python;
(d) Task backlog + status report sesuai konvensi repo.

DEFINISI SELESAI:
- Semua klaim skema/dimensi/route dibuktikan (path file + baris/gh-api output, hasil query read-only, panjang array embedding).
- Gate 0 D1–D6 terjawab sebelum mutasi apa pun.
- Bila implementasi dieksekusi: `cargo build/clippy/fmt/test` hijau, `servers/tests/test_rust_fs_parity.py` & `servers/tests/test_rust_memory_parity.py` hijau, hook best-effort teruji (server Hindsight mati/timeout → edit tetap sukses), `mcp_servers.py status` tetap 12/12 healthy, rollback (disable flag/hapus DB baru) terverifikasi.

MULAI DENGAN:
Langkah 1 — tarik 5-6 file Hindsight dari repo publik pada commit `d522be9` (hindsight_engine.py, pg_hindsight_engine.py, schema.py, octofs/hindsight.py, memory/server.py, rust/fs-mcp/src/toolsets/octofs.rs), laporkan temuan bug dimensi 1536 vs 768 dan kontrak route-nya, lalu tampilkan ringkasan kondisi DB lokal — JANGAN menulis kode/migrasi atau menyentuh DB sebelum jawaban Gate 0 D1–D6 dari owner.
```
