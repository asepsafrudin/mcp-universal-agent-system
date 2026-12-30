# TASK-366: Fase A Proposal 42 — Pengukuran Baseline Token Skema MCP Lokal (Gerbang G1)

**Dibuat:** 2026-12-30
**Status:** ✅ COMPLETED
**Priority:** HIGH
**Assignee:** Zed Agent
**Terkait:** [`Proposal 42 §6 Fase A`](../../docs/09-proposals/42-adopsi-selektif-repo-kimi-fs-mcp-cli-anything.md), [`PRD 41`](../../docs/09-proposals/41-prd-migrasi-komponen-berat-ram-ke-rust.md), [`TASK-365`](./TASK-365-eksekusi-fase-1-gelombang-1-server-mcp-rust.md)

---

## Deskripsi

Mengeksekusi **Fase A (Gerbang G1)** Proposal 42: mengukur biaya token aktual skema tool MCP (`tools/list`) yang benar-benar dimuat klien, terpisah per server dan total, sebelum memutuskan PoC `cli-anything`.

Latar belakang: klaim repo publik `multiple-mcp-server-by-kimi` (hemat 81–82%: 75 tool = 9.337 token) tidak reproducible karena skrip evaluasinya tidak ada di tree repo. Hub mengekspos **146 tool modular** (`config/modular-servers.json`) ditambah bridge `github`/`supabase`/`mcp-execution-engine`. Angka baseline lokal harus diukur empiris, bukan diasumsikan dari rasio repo (~124,5 token/tool).

**Keputusan G1:** jika token skema total < ~5.000 → Fase C (`cli-anything`) tidak dijalankan. Jika ≥ ~10.000 → PoC Fase C boleh direncanakan.

## Acceptance Criteria

- [x] **AC-A1:** Laporan berisi token skema per server + total + jumlah tool, memakai tokenizer `tiktoken` (`cl100k_base`), tersimpan di `storage/reports/` (JSON + Markdown).
- [x] **AC-A2:** Keputusan G1 (lanjut / tidak ke Fase C) terdokumentasi di Proposal 42 (bagian §4.2/§7) beserta angka baseline.
- [x] Pengukuran deterministik & reproducible: skrip dapat dijalankan ulang tanpa mengubah server (read-only terhadap layanan); test `tests/test_measure_mcp_schema_tokens.py` (2 passed).
- [x] Tidak ada kebocoran secret/credential di laporan; hanya nama tool + skema.
- [x] Baseline dihitung untuk tiga skenario: (1) seluruh server dimuat, (2) subset `context_servers` Zed aktif, (3) cakupan namespace `cli-anything` (`fs`, `memory`, `knowledge`, `skill`, `doc`, `bridge`, `sys`, `net`) vs di luar cakupan (`office`, `ula`, `legal`, `decision`, `orchestrator`, `github`, `supabase`).

## Subtasks

- [x] **366-A:** Inventaris konfigurasi klien aktif — `.mcp.json` (14 entri) dan `context_servers` Zed (Linux + WSL): keduanya hanya memuat `mcp-core-server` + `mcp-memory-server` (34 tool).
- [x] **366-B:** Skrip pengukur `scripts/ops/measure_mcp_schema_tokens.py` — skema dari `servers/tests/baselines/*.json`; token `cl100k_base`; hasil JSON + Markdown di `storage/reports/mcp-schema-token-baseline-2026-12-30.{json,md}`.
- [x] **366-C:** Proyeksi hemat dihitung (skema + discovery 1.336 token/6 tugas; catatan prompt caching dicatat sebagai keterbatasan). Catatan: log/telemetry apakah klien mengirim ulang skema per request belum tersedia — dicatat di §Keterbatasan laporan.
- [x] **366-D:** Hasil dan keputusan G1 dicatat di Proposal 42 §4.2, §6, §7; Fase C tidak dilanjutkan sehingga tidak ada draf task Fase C.

## Hasil (2026-12-30)

| Skenario | Server | Tool | Token skema |
|---|---:|---:|---:|
| Semua 11 server modular | 11 | 146 | **21.838** |
| Klien aktif Zed (Linux & WSL): `core` + `memory` | 2 | 34 | **3.431** |
| `.mcp.json` (11 server terukur; 3 entri tanpa baseline) | 11 | 146 | 21.838 |

- Rata-rata lokal: **149,6 token/tool** (lebih tinggi dari rasio repo 124,5).
- Coverage `cli-anything`: 56 tool / 4.857 token tercakup; **90 tool / 17.094 token di luar cakupan**.
- Proyeksi hemat bila seluruh server dimuat: CLI shell 15,1% (sesi 6 tugas) / 21,2% (per request); facade 14,8% / 20,9% — **di bawah target AC-C2 (≥30%)**.
- **Keputusan G1: TIDAK LULUS.** Klien aktif = 3.431 token (< ambang stop 5.000) → **Fase C (`cli-anything`) tidak dijalankan**; fokus lanjut ke Fase B (`octofs` / TASK-367). Bila suatu saat klien memuat seluruh server (21.838 ≥ 10.000), PoC tetap perlu namespace tambahan agar hemat melampaui 30%.

> **Snapshot ulang 2026-12-30 (setelah `fs`/TASK-367 terdaftar di manifest + Zed):** 12 server / **154 tool = 22.820 token**; Zed aktif (`core`+`memory`+`fs`) **42 tool = 4.413 token**; coverage `cli-anything` 64 tool / 5.844 token vs 90 tool / 17.094 token di luar cakupan; proyeksi facade 18,4% (sesi 6 tugas) / 24,3% (per request). **G1 tetap tidak lulus** (4.413 < 5.000). Angka di tabel atas adalah snapshot awal Fase A (sebelum `fs`).

## Dependensi

- Depends on: TASK-365 (selesai — Gelombang 1 Rust), keputusan K1–K4 Proposal 42
- Blocks: Fase C PoC `cli-anything` (task terpisah dibuat setelah G1)

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Angka token berbeda antar tokenizer model | Gunakan `cl100k_base` sebagai acuan seragam; catat keterbatasan di laporan |
| Klien meng-cache skema sehingga dampak aktual lebih kecil | Ukur/estimasi skenario "dengan cache" dan catat ketidakpastian |
| Server mati saat pengukuran | Fallback ke baseline `servers/tests/baselines/*.json`; catat sumber data per server |
| Laporan memuat isi sensitif | Hanya simpan nama tool & skema JSON; redaksi field env/credential |

## Catatan

- Angka mentah disimpan di `storage/reports/`, **bukan** di `docs/` (hindari angka basi di dokumentasi); `docs/` hanya memuat ringkasan & keputusan G1.
- Tidak ada perubahan pada server/layanan pada fase ini — murni pengukuran read-only.
- Referensi implementasi (repo publik, commit `d522be9`): `docs/eval_cli_anything_phase4.md` (metode & skenario), `tests/contract_cli_anything.py`.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-12-30 | BACKLOG | Zed Agent | Task dibuat dari Proposal 42 §6 Fase A (K1–K4 disetujui) |
| 2026-12-30 | ✅ COMPLETED | Zed Agent | Pengukuran selesai: 146 tool = 21.838 token; klien aktif 34 tool = 3.431 token; **G1 tidak lulus** → Fase C tidak dijalankan. Artefak: `scripts/ops/measure_mcp_schema_tokens.py`, `tests/test_measure_mcp_schema_tokens.py`, `storage/reports/mcp-schema-token-baseline-2026-12-30.{json,md}` |
| 2026-12-30 | ✅ COMPLETED | Zed Agent | Snapshot ulang pasca-`fs`: 154 tool = 22.820 token; Zed aktif 42 tool = 4.413 token; G1 tetap tidak lulus; laporan & Proposal 42 diselaraskan |
