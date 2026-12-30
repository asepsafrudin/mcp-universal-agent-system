# 42 — Proposal Adopsi Selektif Repo `multiple-mcp-server-by-kimi` (`fs-mcp`, `cli-anything`, Hindsight)

> Proposal lanjutan lineage: adopsi selektif komponen baru repo publik `multiple-mcp-server-by-kimi` (commit `d522be9`, 29 Des 2026) ke hub, selaras dengan PRD 41 (Gelombang 2) — tanpa mengganti server yang sudah lebih matang.

> **Status:** ✅ Selesai — Fase A (G1 tidak lulus) & Fase B (diadopsi) dieksekusi; Fase C dihentikan; Fase D ditunda. K1–K4 diputuskan 2026-12-30. Status historis awal: 📝 DRAFT — menunggu keputusan user (K1–K4)
> **Tanggal:** 2026-12-30
> **Konteks:** Review ulang repo publik setelah commit besar `d522be9` ("cli-anything gateway, rust fs-mcp, policy, CI and contract tests") dan evolusi material di luar potret September 2026.
> **Terkait:** [dok 17 — Lineage](../02-architecture/17-lineage-modular-mcp-vs-kimi.md) · [ADR 05 — Lineage Hub vs Repo Publik](./05-adr-lineage-hub-vs-repo-publik.md) · [PRD 41 — Migrasi ke Rust](./41-prd-migrasi-komponen-berat-ram-ke-rust.md) · [TASK-365](../../tasks/02_completed/TASK-365-eksekusi-fase-1-gelombang-1-server-mcp-rust.md)

---

## 1. Ringkasan Eksekutif & Keputusan yang Diusulkan

Repo `asepsafrudin/multiple-mcp-server-by-kimi` adalah **downstream distribusi ringan** dari hub (ADR 05, Opsi A). Sejak review terakhir, repo tersebut menambahkan komponen Rust baru yang belum dimiliki hub: `rust/fs-mcp`, `rust/mcp-core`, `rust/cli-anything`, `servers/octofs`, dan Hindsight engine (termasuk `pg_hindsight_engine.py`).

**Verdict proposal: adopsi selektif bernilai sedang–tinggi; menolak adopsi wholesale.**

| Kode | Usulan keputusan | Alasan utama |
|---|---|---|
| **K1** | **Adopsi** `rust/fs-mcp` toolset `octofs` (8 tool) sebagai modul `fs`/coding-agent di `services/mcp-rust-hub` (selaras PRD 41 Gelombang 2 `core`), **tanpa** mengganti 22 tool `servers/core`. | Nilai tinggi (edit substring unik, unified diff tervalidasi, search ber-glob, git read-only, write atomik, symlink tidak ditelusuri); risiko rendah karena aditif dan sudah ada contract test. |
| **K2** | **Gerbang G1 dulu**: ukur biaya skema MCP nyata di klien (`tools/list` dari `context_servers` aktif) sebelum memutuskan `cli-anything`. Jika < ~5.000 token, ROI CLI rendah dan PoC tidak dijalankan. | Klaim hemat 81–82% diukur pada 75 tool; hub mengekspos ≥146 tool modular dengan 6+ domain di luar cakupan namespace CLI. **Hasil 2026-12-30: klien aktif 3.431 token (4.413 setelah `fs`) → G1 tidak lulus, Fase C dihentikan.** |
| **K3** | **Tolak**: `rust/mcp-core` sebagai pengganti `servers/core`; `servers/orchestrator`/`decision`/`document` repo; Hindsight **ditangguhkan** sampai skema vektor + route penyimpanan terverifikasi. | `servers/core` lokal lebih kaya (22 tool vs 16); orchestrator/decision lokal sudah MAF v1.19 + 6 tool; skema Hindsight sebelumnya rusak (1536-d vs 768-d). |
| **K4** | **Perbarui** [dok 17](../02-architecture/17-lineage-modular-mcp-vs-kimi.md) dan [ADR 05](./05-adr-lineage-hub-vs-repo-publik.md): catat komit `d522be9` sebagai pemicu review ulang; prosedur sinkronisasi ADR §6 tetap berlaku. | Menjaga jejak keputusan dan mencegah drift dua repo. |

---

## 2. Latar Belakang: Apa yang Baru di Repo Publik

Bukti commit (GitHub API, 2026-12-30):

| Komit | Tanggal | Pesan ringkas |
|---|---|---|
| `d522be9` | 2026-12-29 | feat: add cli-anything gateway, rust fs-mcp, policy, CI and contract tests |
| `c4b9bb9` | 2026-12-29 | Merge remote-tracking branch origin/main |

### 2.1 Inventaris komponen baru

| Komponen | Isi (menurut README/dokumen repo) | Bukti keberadaan |
|---|---|---|
| `rust/fs-mcp` | 1 binary RMCP; toolset `octofs` (8), `core` (9), `all` (17); `compat` (24) untuk upstream `rust-mcp-filesystem`; stdio + Streamable HTTP; audit JSONL; `--read-only`; atomic write; symlink tidak ditelusuri; git read-only | `rust/fs-mcp/src/*` (≈20 file), `README.md` |
| `rust/mcp-core` | 16 tool (15 core + facade `cli_anything`), `--facade-only`, `--enabled-tools` | `rust/mcp-core/src/*` (9 file) |
| `rust/cli-anything` | CLI gateway namespace `fs`, `memory`, `hindsight`, `knowledge`, `skill`, `sys`, `net`, `bridge`, `doc`; `list --json`/`describe`; policy per agent; `--read-only`; facade MCP 1-tool | `rust/cli-anything/src/{main,registry,policy,backend}.rs` (monolit: 85 KB + 49 KB) |
| `servers/octofs` | engine Python (fallback) + integrasi Hindsight retain/reflect; 8 tool `octofs_*` | `servers/octofs/{engine,server,hindsight}.py` |
| Hindsight | `servers/memory/hindsight_engine.py`, `pg_hindsight_engine.py`, `schema.py`; hook `POST /hindsight/experience` dipanggil `fs-mcp` | file tersedia; perbaikan 1536→768-d **belum diverifikasi** |
| Dokumen/CI | `docs/plan_rust_fs_mcp.md` (48 KB), `docs/proposal_rmcp.md` (20 KB), `OCTOFS.md`, `docs/prd_cli_anything.md`, `docs/eval_cli_anything_phase4.md`, `skills/cli_anything/SKILL.md`, `tests/contract_cli_anything.py` (35 operasi fs), CI `cli-contract` | file tersedia |

### 2.2 Catatan kualitas pengukuran

- Laporan `docs/eval_cli_anything_phase4.md` merujuk skrip `operasional/sandbox/eval_cli_anything_phase4.py`, tetapi **direktori `operasional/` tidak ada di tree repo publik** (verifikasi via Git Tree API `recursive=1`). Angka `9.337 token / 75 tool`, `105 token` (CLI), `181 token` (facade) **tidak dapat direproduksi dari repo** — hanya `tests/contract_cli_anything.py` yang tersedia.
- Karena itu, angka hemat 81–82% diperlakukan sebagai **hipotesis** yang wajib diukur ulang secara lokal (Fase A), bukan dasar keputusan langsung.

---

## 3. Inventaris Hub Lokal (Pembanding)

### 3.1 Kondisi aktual

- `services/mcp-rust-hub` (rmcp 3.17.1 + axum 0.8) sudah memigrasikan **Gelombang 1**: `skills` 7, `knowledge` 5, `memory` 12, `bridge` 17, `orchestrator` 11 = **52 tool**, RSS idle gabungan **43.62 MiB** vs baseline Python ~186 MiB (TASK-365). Route HTTP: `/health`, `/health/ready`, `/tools`, `/tools/call`, `/tools/{tool_name}`, `/messages/`, `/registry`, `/stats`.
- Manifest `config/modular-servers.json` mengekspos **154 tool modular** (12 server, termasuk `fs`/octofs dari TASK-367):

| Server | Tool | Runtime | Domain |
|---|---:|---|---|
| `core` | 22 | Python | filesystem, patch, shell terguard, web, GDrive index/tree/OCR, audit, dev_tasks |
| `memory` | 12 | Rust | LTM SQLite + PostgreSQL pgvector |
| `knowledge` | 5 | Rust | RAG workspace |
| `skills` | 7 | Rust | procedural memory |
| `document` | 2 | Python | OCR/PDF (hub-native) |
| `bridge` | 17 | Rust | Gmail, Telegram, Gemini, Vision, MikroTik |
| `decision` | 6 | Python | triage/keputusan |
| `orchestrator` | 11 | Rust | goal/task/HITL |
| `office` | 34 | Python | DOCX/XLSX/PPTX, validator naskah |
| `ula` | 18 | Python | intake, SLA, registrasi |
| `legal` | 12 | Python | regulasi, 7 Pilar DIM |
| `fs` | 8 | Rust | toolset Octofs untuk coding agent (TASK-367) |
| **Total** | **154** | | ditambah bridge `github` (~15), `supabase` (~10), `mcp-execution-engine` |

### 3.2 Yang belum dimiliki hub (dan ditawarkan repo)

- Tidak ada `octofs` / toolset coding-agent bernomor baris + unified diff tervalidasi.
- Tidak ada CLI gateway / facade 1-tool (`cli_anything`), `shared/cli_bridge.py`, maupun route `POST /cli/call`.
- Tidak ada Hindsight (`retain/reflect/advice`) di modul `memory` hub.

---

## 4. Analisis Efektivitas

### 4.1 Coverage `cli-anything` vs domain hub

| Namespace `cli-anything` | Domain hub terkait | Tool hub yang tercakup |
|---|---|---:|
| `fs` (via `fs-mcp`) | `fs` (octofs) | 8 |
| `fs`, `sys`, `net` | `core` (filesystem/system/web) | 13 dari 22 |
| `memory` | `memory` | 12 |
| `knowledge` | `knowledge` | 5 |
| `skill` | `skills` | 7 |
| `doc` | `document` | 2 |
| `bridge` | `bridge` | 17 |
| `hindsight` | — (belum ada) | 0 |
| **Tidak tercakup** | `office` 34, `ula` 18, `legal` 12, `decision` 6, `orchestrator` 11, 9 tool `core` non-FS, `github` 15, `supabase` 10 | **≈90+ tool di luar CLI** |

Ca. 64 dari 154 tool modular (±42%) masuk cakupan namespace; **sisa ±58% tetap harus lewat MCP**.

### 4.2 Estimasi & hasil pengukuran token skema

Asumsi awal: rata-rata skema **≈ 124,5 token/tool** (9.337 token / 75 tool dari laporan repo). Tabel estimasi di bawah adalah arsip; angka final memakai hasil pengukuran aktual (snapshot awal Fase A, lalu snapshot ulang pasca-TASK-367).

| Skenario | Skema MCP | Skema CLI/facade | Hemat per sesi 6 tugas* |
|---|---:|---:|---|
| Semua 146 tool MCP dimuat | ≈18.200 | — | — |
| `cli-anything` hanya cover 65 tool | sisa ±81 tool ≈ 10.100 + 181 | ≈10.300 | **≈7.900 token (~43%)** |
| `cli-anything` cover semua domain (butuh 6+ namespace baru) | 181 | 181 | ≈18.000 (~98%, setara klaim repo) |
| Klien hanya memuat subset 3–4 server MCP | ≈3.000–5.000 | 181 | kecil / dapat negatif setelah discovery |

\*Biaya discovery repo: 1.336 token untuk 6 tugas (~220 token/tugas); skema dibayar per request sehingga sesi panjang lebih menguntungkan.

**Hasil pengukuran aktual (snapshot ulang 2026-12-30 setelah TASK-367 / `fs` terdaftar; `storage/reports/mcp-schema-token-baseline-2026-12-30.md`):**

| Skenario | Server | Tool | Token skema |
|---|---:|---:|---:|
| Semua 12 server modular | 12 | 154 | **22.820** (148,2 token/tool) |
| Klien aktif Zed (Linux & WSL): `core` + `memory` + `fs` | 3 | 42 | **4.413** |
| `.mcp.json` (12 terukur; github/supabase/execution belum punya baseline) | 12 | 154 | 22.820 |

> Snapshot awal Fase A (sebelum `fs` terdaftar): 11 server / 146 tool = **21.838**; Zed `core`+`memory` = 34 tool / **3.431**.

- Cakupan `cli-anything`: **64 tool / 5.844 token** tercakup; **90 tool / 17.094 token** di luar cakupan (`office`, `ula`, `legal`, `decision`, `orchestrator`, 9 tool core non-FS).
- Proyeksi hemat bila semua server dimuat: CLI shell **18,8%** (sesi 6 tugas) / 24,6% (per request); facade **18,4%** / 24,3% — jauh di bawah 81–82% klaim repo dan di bawah target AC-C2 (≥30%).
- **Keputusan G1: TIDAK LULUS** (klien aktif 4.413 token < ambang stop 5.000; snapshot awal 3.431) → Fase C (`cli-anything`) dihentikan; fokus ke Fase B (`octofs`).

**Kesimpulan kuantitatif:** dengan profil klien aktif saat ini, ROI `cli-anything` negatif setelah biaya discovery; bahkan pada skenario seluruh server dimuat, coverage gap membuat hemat bersih hanya ~18–25%, bukan 82%. Faktor lain:

- **Prompt caching klien**: jika klien meng-cache skema `tools/list`, penghematan aktual lebih kecil dari estimasi.
- **Discovery overhead**: setiap perintah butuh `describe` (~220 token/tugas); untuk sesi pendek keuntungan menyusut.

### 4.3 Faktor non-token

| Faktor | Repo | Hub | Implikasi adopsi |
|---|---|---|---|
| Engine FS coding-agent | `fs-mcp` Rust (octofs/core/compat), 69 unit test + contract/migration/smoke | `servers/core` Python 22 tool, lebih kaya tetapi tanpa octofs | Adopsi `octofs` **aditif**; jangan ganti core |
| Implementasi ganda sandbox/audit | `fs-mcp` Rust + `mcp-core` Rust + Python `shared/security.py` | `servers/security_primitives.py` + Rust hub + Python core | Tambah 1 jalur lagi → wajib contract test path/audit |
| Bridge CLI→server | `POST /cli/call` via FastMCP (`shared/cli_bridge.py`) | `/tools/call` REST (axum) | Butuh adapter route baru di `mcp-rust-hub` |
| Maintenance CLI | `main.rs` 85 KB + `registry.rs` 49 KB monolit | Modul hub terpisah per domain | Beban review & sinkronisasi lebih tinggi |
| Hindsight | `hindsight_engine.py` + `pg_hindsight_engine.py` + hook FS | LTM umum (SQLite + pgvector), tanpa tabel hindsight | Nilai sedang; perlu verifikasi skema & migrasi |
| Stub/blueprint | `orchestrator` repo sebagian stub; `decision` emulasi | Hub MAF v1.19 + decision 6 tool | Tolak komponen repo yang sudah lebih matang di hub |

---

## 5. Risiko & Mitigasi

| Risiko | Probabilitas | Dampak | Mitigasi |
|---|---|---|---|
| Coverage mismatch (`office`/`ula`/`legal`/`decision`/`orchestrator`/`github`/`supabase` di luar CLI) | Tinggi | Sedang | Fase A mengukur; Fase C membatasi PoC pada namespace yang tercakup; perluasan hanya jika metrik membuktikan ROI |
| Duplikasi aturan keamanan (path/sandbox/audit) di 3 implementasi | Sedang | Tinggi | Contract test lintas engine (golden operasi + sandbox escape + audit JSONL), adopsi bertahap per modul |
| Drift kontrak `octofs` Rust vs engine Python | Sedang | Sedang | Rekam baseline `servers/tests/baselines/fs.json`; parity test wajib hijau sebelum cutover |
| Angka hemat 81–82% tidak reproducible (skrip eval absen di repo) | Tinggi | Sedang | Fase A mengukur ulang lokal; keputusan CLI hanya berdasarkan angka lokal |
| Penurunan kualitas `servers/core` bila diganti `mcp-core-rs` | Tinggi (jika dilakukan) | Tinggi | K3: tolak penggantian; `mcp-core-rs` hanya referensi |
| Hindsight 1536-d vs 768-d / tabel belum ada di hub | Sedang | Sedang | K3: ditangguhkan sampai tes ulang dimensi + migrasi skema terbukti |
| Beban maintenance `cli-anything` monolit | Sedang | Sedang | Hanya diadopsi jika G1 lulus; pin ke commit & contract test |

---

## 6. Rencana Adopsi Bertahap (selaras PRD 41)

```mermaid
flowchart LR
    A["Fase A — Gerbang G1<br/>ukur skema MCP lokal"] -->|"≥ ~10.000 token"| C["Fase C — PoC cli-anything<br/>namespace terbatas"]
    A -->|"< ~5.000 token"| Stop1["Stop: ROI CLI rendah"]
    A --> B["Fase B — Integrasi octofs<br/>modul fs di mcp-rust-hub"]
    B --> C
    C --> D["Fase D — Perluasan namespace<br/>+ Hindsight (opsional)"]
```

### Fase A — Pengukuran baseline (Gerbang G1, wajib sebelum Fase C)

> **Status: ✅ SELESAI (2026-12-30, [TASK-366](../../tasks/02_completed/TASK-366-fase-a-pengukuran-token-skema-mcp-lokal.md)) — G1 TIDAK LULUS.** Klien aktif 34 tool = 3.431 token (< 5.000) saat Fase A; setelah `fs` terdaftar (TASK-367) menjadi 42 tool = 4.413 token (tetap < 5.000) → Fase C dihentikan. Laporan: `storage/reports/mcp-schema-token-baseline-2026-12-30.{json,md}`; skrip: `scripts/ops/measure_mcp_schema_tokens.py`.

- Hitung token `tools/list` aktual dari `context_servers`/`.mcp.json` yang benar-benar dimuat klien, terpisah per server dan total; simpan laporan di `storage/reports/` (bukan commit angka mentah ke `docs/`).
- Catat apakah klien mengirim ulang skema per request (cek log/telemetry) untuk memperkirakan dampak prompt caching.
- **AC-A1:** laporan berisi token per server + total + jumlah tool.
- **AC-A2:** keputusan lanjut/tidak Fase C terdokumentasi di proposal ini (atau ADR).

### Fase B — Integrasi `octofs` (nilai tertinggi, risiko rendah)

> **Status: ✅ SELESAI (2026-12-30, [TASK-367](../../tasks/02_completed/TASK-367-fase-b-integrasi-octofs-fs-mcp-modul-fs.md)).** Modul `fs` di `mcp-rust-hub` (8 tool `octofs_*`), fallback Python `servers/fs/`, baseline `servers/tests/baselines/fs.json`, parity test 5 passed + unit Rust 44 passed, RSS idle 6,6 MiB, server ke-12 di manifest (port 8020). `servers/core` tidak disentuh.

- Implementasikan/port toolset `octofs` (8 tool) sebagai modul baru di `services/mcp-rust-hub` (mis. `--module fs`) **atau** binary terpisah lebih dulu, sejalan dengan PRD 41 Gelombang 2 (`core`).
- **Jangan mengganti** tool `servers/core` yang sudah 22; 6 tool paritas (`read_file`, `write_file`, `list_directory`, `search_files`, `delete_file`, `move_file`) dipetakan, sisanya aditif.
- **AC-B1:** baseline `servers/tests/baselines/fs.json` (nama + skema) terekam.
- **AC-B2:** parity test vs engine Python (`servers/core` untuk 6 tool paritas; golden `octofs` untuk 8 tool) hijau.
- **AC-B3:** sandbox path (symlink escape, prefix-match `allowed-evil`, `..`), mode `--read-only`, dan audit JSONL `<MCP_ROOT>/logs/audit.log` lulus contract test.
- **AC-B4:** `cargo fmt --check` + `cargo clippy -D warnings` bersih; RSS idle terukur dan dilaporkan.
- **Rollback:** matikan modul `fs` di manifest/runtime; server `core` Python tetap tidak berubah.

### Fase C — PoC `cli-anything` terbatas (opsional, hanya jika G1 lulus)

> **Status: ❌ TIDAK DIJALANKAN (2026-12-30).** Gerbang G1 tidak lulus (klien aktif 4.413 token pasca-`fs` / 3.431 snapshot awal, < 5.000; proyeksi hemat hanya ~18–25% karena coverage gap). Lihat [TASK-366](../../tasks/02_completed/TASK-366-fase-a-pengukuran-token-skema-mcp-lokal.md).

- Kloning crate `rust/cli-anything` ke workspace, adaptasi integrasi:
  - Tidak menyalin `shared/cli_bridge.py` mentah; implementasikan adapter `POST /cli/call` (whitelist + argumen terstruktur, tanpa shell interpolation) di `mcp-rust-hub`.
  - Aktifkan hanya namespace yang tercakup: `fs`, `memory`, `knowledge`, `skill`, `bridge`, `doc`.
  - Policy per agent (`config/cli_anything_policy.json` diadaptasi ke konvensi `config/`) dan mode `--read-only` default.
- Evaluasi 3 mode dengan skenario **hub** (bukan menyalin angka repo): MCP penuh, CLI shell, facade 1-tool.
- **AC-C1:** evaluasi 6–10 tugas hub (fs read/tree/search, memory stats/search, knowledge search, skill recall, bridge status) tercatat sukses 100% di ketiga mode atau selisihnya dijelaskan.
- **AC-C2:** hemat token lokal terukur (target minimal 30% pada skenario seluruh server dimuat), latensi tidak lebih buruk >2x.
- **AC-C3:** mutation safety lulus: `--read-only` memblokir write; sandbox menolak di luar `ALLOWED_DIRECTORIES`; facade menolak namespace/agent tak dikenal.
- **AC-C4:** rollback satu langkah: nonaktifkan facade/CLI, aktifkan kembali entri MCP server; tidak ada perubahan destruktif.
- **Rollback:** hapus entri CLI/facade; seluruh server MCP tetap sebagai fallback.

### Fase D — Perluasan namespace & Hindsight (opsional, fase lanjut)

> **Status: 🟡 SEBAGIAN SELESAI (2026-12-30).** Perluasan namespace CLI **tidak dijalankan** (Fase C dihentikan, G1 gagal). **Hindsight selesai** — [TASK-369](../../tasks/02_completed/TASK-369-integrasi-hindsight-fase-d.md): verifikasi skema 768-d (bug 1536→768 sudah diperbaiki di repo publik), route `POST /hindsight/experience` (modul `memory`), hook best-effort `octofs_edit`/`octofs_patch`, SQLite terpisah `storage/admin_data/hindsight_v2.db`; Gate 0 D1–D6 disetujui owner; laporan `storage/reports/hindsight-verification-2026-12-30.md`.

- Tambah namespace `office`, `ula`, `legal`, `decision`, `orchestrator`, `github`, `supabase` **hanya setelah** PoC Fase C membuktikan ROI.
- Hindsight: verifikasi ulang dimensi embedding (768-d) dan migrasi skema di DB hub; tambahkan route `POST /hindsight/experience` di modul `memory`; aktifkan hook retain pada `octofs_edit`/`octofs_patch` sebagai best-effort (timeout pendek, tidak pernah menggagalkan operasi file).
- **AC-D1:** Hindsight `retain` + `reflect` lulus tes pada embedding `nomic-embed-text`; kegagalan hook tidak menggagalkan edit/patch.

---

## 7. Gerbang & Metrik Keberhasilan

| Gerbang | Kriteria lulus | Aksi bila gagal |
|---|---|---|
| **G1** (setelah Fase A) | Token skema total ≥ ~10.000 pada klien aktif | Stop; cukup Fase B saja<br/>**Hasil 2026-12-30: TIDAK LULUS** (klien aktif 3.431 token; 4.413 setelah `fs`) → Fase C dihentikan |
| **G2** (akhir Fase B) | AC-B1..B4 hijau | Perbaiki sebelum merge; rollback modul<br/>**Hasil 2026-12-30: LULUS** (TASK-367 selesai) |
| **G3** (akhir Fase C) | AC-C1..C4 hijau + hemat ≥ 30% | Kembalikan ke MCP penuh; arsipkan PoC |
| **G4** (Fase D) | AC-D1 hijau + tidak ada regresi latensi | Tunda Hindsight |

| Metrik | Baseline | Target |
|---|---|---|
| Token skema per sesi (semua server dimuat) | **22.820** (terukur: 154 tool, snapshot pasca-`fs`) | turun ≥30% bila CLI diadopsi |
| Token skema klien aktif (Zed: `core`+`memory`+`fs`) | **4.413** (terukur: 42 tool) | — |
| Task success rate evaluasi lokal | 100% | tetap 100% |
| Latensi p50 per panggilan tool | diukur di Fase A | ≤2x baseline |
| Mutation safety (read-only/sandbox/whitelist) | — | 100% lulus |
| RSS idle modul `fs` | — | ≤ ~15 MiB |

---

## 8. Keputusan yang Diminta

- [x] **K1** — Setujui adopsi `octofs` (`rust/fs-mcp` toolset `octofs`) sebagai modul aditif `fs` di `services/mcp-rust-hub` (Fase B); `servers/core` Python tidak diganti. *(Disetujui 2026-12-30 → [TASK-367](../../tasks/02_completed/TASK-367-fase-b-integrasi-octofs-fs-mcp-modul-fs.md); ✅ selesai)*
- [x] **K2** — Setujui Gerbang G1 (Fase A) sebagai prasyarat mutlak Fase C (`cli-anything`). *(Disetujui 2026-12-30 → [TASK-366](../../tasks/02_completed/TASK-366-fase-a-pengukuran-token-skema-mcp-lokal.md); hasil: G1 tidak lulus → Fase C dihentikan)*
- [x] **K3** — Setujui penolakan `mcp-core-rs` sebagai pengganti core, komponen `orchestrator`/`decision`/`document` repo, dan penangguhan Hindsight sampai verifikasi skema. *(Disetujui 2026-12-30)*
- [x] **K4** — Setujui pembaruan dok 17 & ADR 05 dengan catatan komit `d522be9` (29 Des 2026) sebagai pemicu review ulang. *(Disetujui & dieksekusi 2026-12-30 → [dok 17 §11](../02-architecture/17-lineage-modular-mcp-vs-kimi.md) dan [ADR 05 §10](./05-adr-lineage-hub-vs-repo-publik.md))*

Setelah K1–K4 diputuskan, pecah Fase A–B menjadi task terpisah di `tasks/` (satu task per fase, mengikuti pola TASK-365):

| Fase | Task | Status |
|---|---|---|
| Fase A — Pengukuran baseline (Gerbang G1) | [TASK-366](../../tasks/02_completed/TASK-366-fase-a-pengukuran-token-skema-mcp-lokal.md) | ✅ COMPLETED — G1 tidak lulus |
| Fase B — Integrasi `octofs` sebagai modul `fs` | [TASK-367](../../tasks/02_completed/TASK-367-fase-b-integrasi-octofs-fs-mcp-modul-fs.md) | ✅ COMPLETED |
| Fase C — PoC `cli-anything` | dibuat hanya bila G1 lulus | — |

---

## 9. Referensi

- Repo sumber: `https://github.com/asepsafrudin/multiple-mcp-server-by-kimi` (commit `d522be9`, 2026-12-29)
- [Dok 17 — Lineage Arsitektur](../02-architecture/17-lineage-modular-mcp-vs-kimi.md)
- [ADR 05 — Lineage Hub vs Repo Publik](./05-adr-lineage-hub-vs-repo-publik.md)
- [PRD 41 — Migrasi Komponen Berat RAM ke Rust](./41-prd-migrasi-komponen-berat-ram-ke-rust.md)
- [Proposal 28 — Pondasi Rust dan Crawler](./28-pondasi-rust-dan-crawler-ekosistem-mcp.md)
- [Proposal 32 — Adopsi mcp-execution-engine](./32-adopsi-mcp-execution-engine-rust.md)
- [TASK-365 — Gelombang 1 Rust](../../tasks/02_completed/TASK-365-eksekusi-fase-1-gelombang-1-server-mcp-rust.md)
- `OCTOFS.md`, `docs/prd_cli_anything.md`, `docs/eval_cli_anything_phase4.md`, `rust/fs-mcp/README.md`, `rust/mcp-core/README.md` (repo publik)

---

*Last Updated: 2026-12-30*
