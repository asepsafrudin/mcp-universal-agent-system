# 32 — Proposal Adopsi `mcp-execution-engine` (Rust) untuk Ekosistem Coder Agent

> **Status:** Fase 1–3 Diimplementasikan (review & perbaikan 17 Des 2026); isolasi namespace/cgroup ditangguhkan  
> **Tanggal:** 17 Desember 2026  
> **Sumber Evaluasi:** Arsip `workspace.tar.gz` (`mcp-execution-engine` v0.1.0)  
> **Konteks:** Penambahan kapabilitas *ephemeral sandboxed code execution* (JS/TS/Python) via MCP `stdio` di atas fondasi Cargo workspace (`Cargo.toml`) dan konfigurasi klien `.mcp.json`.

---

## 1. Ringkasan Eksekutif & Keputusan Arsitektural

Dokumen ini mengevaluasi dan merencanakan adopsi **`mcp-execution-engine`** — sebuah server **Model Context Protocol (MCP)** berbasis Rust over `stdio` — ke dalam ekosistem **MCP Unified Hub** untuk mendukung kebutuhan *coder agent*.

**Keputusan inti:**
1. **ADOPSI sebagai komponen komplementer** di bawah Cargo workspace root (`services/mcp-execution-engine`), bukan menggantikan `mcp-core-server` (`servers/core`).
2. **Transport `stdio` langsung di klien agent** (`.mcp.json` / konfigurasi IDE/agent) tanpa membuka port HTTP/SSE baru di `config/port-registry.json` pada fase awal.
3. **Storage isolation wajib:** direktori kerja sementara (`--workspace` / `MCP_WORKSPACE_ROOT`) diarahkan ke `storage/tmp/exec-sandbox`, bukan di root repositori atau direktori kode sumber.
4. **Batasan keamanan eksplisit:** karena Phase 3 (`validate_syntax`) dan Phase 4 (hardening `rlimit`/process group/namespace) belum selesai di sumber arsip, engine ini pada Fase 1 hanya digunakan untuk kode yang dibuat oleh agen/pengembang sendiri (*defence-in-depth*), **bukan** untuk kode eksternal yang tidak tepercaya (*untrusted*).

---

## 2. Profil Artefak Sumber (`mcp-execution-engine` v0.1.0)

Berdasarkan inspeksi arsip `workspace.tar.gz`:

* **Bahasa & Toolchain:** Rust `edition = "2021"`, `rust-version = "1.75"`.
* **Dependensi Utama (`Cargo.toml`):** `tokio` (full), `serde` / `serde_json`, `uuid` (v4), `thiserror`, `tracing` / `tracing-subscriber`, serta `tree-sitter` (`0.24`) + grammar `tree-sitter-javascript`, `tree-sitter-python`, `tree-sitter-typescript` (`0.23`).
* **Struktur Kode:**
  * `src/main.rs` & `src/lib.rs`: transport `stdio` (JSON-RPC 2.0 per baris, log `tracing` ketat ke `stderr` agar `stdout` tetap bersih).
  * `src/protocol/`: `jsonrpc.rs`, `mcp.rs`, `handler.rs` (`initialize`, `ping`, `tools/list`, `tools/call`).
  * `src/sandbox/`: `mod.rs` (`CodeSandbox`), `workspace.rs` (`TempWorkspace` berbasis UUID dengan pembersihan otomatis pada `Drop`), `runner.rs` (resolusi runtime, `env_clear()` + allow-list, hard timeout `SIGKILL` + reaping, capture stdout/stderr konkuren).
  * `src/validators/mod.rs`: placeholder `validate_syntax()` untuk Phase 3.
  * `tests/` & `scripts/smoke_test.sh`: 23 test (9 protokol, 11 sandbox, 3 unit) dan uji asap `stdio` end-to-end.

### Kontrak Tool & Status Kesiapan

| Tool | Parameter Utama | Status di Arsip | Catatan Perilaku |
|---|---|---|---|
| `execute_code` | `language` (`javascript` \| `typescript` \| `python`), `code`, `timeout_secs?` (1–60, default 10), `stdin?` | ✅ Selesai (Phase 2) | Limit input 256 KiB kode, 64 KiB stdin; cap output 1 MiB/stream; exit non-zero dikembalikan sebagai data (`ExecutionOutput`), bukan error transport. |
| `validate_syntax` | `language`, `code` | ✅ Selesai (tree-sitter JS/TS/Python) | Mengembalikan `{ "valid": bool, "issues": [{row, column, message}] }`; payload terstruktur diperbaiki saat adopsi. |

---

## 3. Evaluasi Kesesuaian terhadap Ekosistem Aktual

| Aspek | Kondisi Lokal Saat Ini | Kecocokan dengan `mcp-execution-engine` | Implikasi Implementasi |
|---|---|---|---|
| **Cargo Workspace** | Root [`Cargo.toml`](../../Cargo.toml) sudah memakai Cargo workspace (`services/rust-crawler`, `services/ui-verifier`) dengan `rustc 1.100.1`. | **Cocok langsung.** | Tempatkan di `services/mcp-execution-engine` dan tambahkan ke `members` di `Cargo.toml` root (perbedaan `edition = "2021"` vs root `"2024"` tetap kompatibel dalam satu workspace). |
| **Klien MCP (`stdio`)** | [`.mcp.json`](../../.mcp.json) menjalankan server MCP via `stdio` (`servers.stdio_runner`). | **Cocok langsung.** | Binary release (`target/release/mcp-execution-engine`) dapat didaftarkan langsung di `.mcp.json` tanpa menyentuh `config/port-registry.json`. |
| **Peran vs `mcp-core-server`** | `servers/core` menyediakan `run_shell`, `run_tests`, `run_lint` di konteks workspace proyek. | **Komplementer (tidak duplikatif).** | `mcp-core-server` tetap untuk operasi repo; `mcp-execution-engine` untuk eksperimen snippet *ephemeral* ber-env bersih (secret `config/env/` tidak bocor). |
| **Runtime Lokal** | `python3` tersedia; `node` lokal versi `v20.20.2`. | **Python & JS siap; TS terbatas.** | Jalur TypeScript butuh Node ≥ 22.6 (`--experimental-strip-types`) atau `tsx`/`ts-node`. Di mesin ini `typescript` akan mengembalikan `isError: true` dengan pesan yang jelas sampai runtime TS tersedia. |

---

## 4. Arsitektur Integrasi Target

```mermaid
flowchart LR
    Agent["Coder Agent / IDE<br/>(Antigravity, Cline, Claude)"] -->|"stdio (repo ops)"| Core["mcp-core-server<br/>(run_shell, run_tests, run_lint)"]
    Agent -->|"stdio (ephemeral snippet)"| Exec["mcp-execution-engine<br/>(services/mcp-execution-engine)"]

    Exec -->|"TempWorkspace (UUID)<br/>env_clear + timeout"| Sandbox["storage/tmp/exec-sandbox/<uuid>/"]
    Sandbox -->|"Drop cleanup"| Clean["Auto-delete dir"]

    style Exec fill:#e8f5e9,stroke:#2e7d32,stroke-width:2px
    style Core fill:#e3f2fd,stroke:#1565c0,stroke-width:1px
    style Sandbox fill:#fff3e0,stroke:#ef6c00,stroke-width:1px
```

### Prinsip Penempatan & Isolasi
1. **Code is Code, Data is Storage:** Kode sumber berada di `services/mcp-execution-engine/`; direktori kerja eksekusi (`--workspace`) wajib menunjuk ke `storage/tmp/exec-sandbox` (dan diabaikan dari pelacakan Git).
2. **Higiene Secret:** `runner.rs` hanya meneruskan allow-list environment (`PATH`, `HOME`, `TMPDIR`, `LANG`, `PYTHON*`). Kredensial proyek di `config/env/` tidak pernah masuk ke proses eksekusi.
3. **Pemisahan Tanggung Jawab:** Pengujian proyek tetap memakai `run_tests` / `make gate` di `mcp-core-server`; `execute_code` dipakai agen untuk verifikasi logika/snippet cepat tanpa mengotori pohon kerja repositori.

---

## 5. Rencana Implementasi Bertahap

### Fase 1 — Integrasi Minimum & Verifikasi Lokal
1. Ekstrak `mcp-execution-engine/` ke `services/mcp-execution-engine/`.
2. Tambahkan `"services/mcp-execution-engine"` ke `members` pada [`Cargo.toml`](../../Cargo.toml) root.
3. Jalankan gate Rust:
   - `cargo test -p mcp-execution-engine`
   - `cargo clippy -p mcp-execution-engine --all-targets -- -D warnings`
   - `cargo build --release -p mcp-execution-engine`
   - `bash services/mcp-execution-engine/scripts/smoke_test.sh` (disesuaikan path binary workspace `target/release/`).
4. Daftarkan entri server di `.mcp.json` dengan argumen `--workspace /home/aseps/MCP/storage/tmp/exec-sandbox`.

### Fase 2 — Pematangan Validasi & Runtime TypeScript (Opsional)
1. Implementasikan `validate_syntax` berbasis `tree-sitter` (Phase 3) untuk JS/TS/Python sebelum eksekusi.
2. Sediakan runtime TypeScript (`tsx` terpasang terisolasi atau upgrade Node ≥ 22.6) jika kebutuhan eksekusi TS meningkat.
3. Tambahkan target pengecekan ke `Makefile` / `rust-engineering` workflow bila sudah menjadi komponen tetap.

### Fase 3 — Hardening Lanjutan (Jika Dipakai Lintas-Kanal)
1. Terapkan `rlimit` memori/CPU dan kill seluruh process group (Phase 4).
2. Pertimbangkan isolasi network/namespace apabila suatu saat diekspos ke agen non-lokal (mis. sandbox untuk konsumen bot).

---

## 6. Kriteria Selesai (*Definition of Done*)

- [x] Seluruh test crate lulus (`cargo test -p mcp-execution-engine`: 11 unit + 11 protokol + 15 sandbox) dan `make rust-lint` bersih.
- [x] `smoke_test.sh` melakukan handshake `initialize` → `tools/list` → `execute_code` (Python & JS) → `validate_syntax` via `stdio`.
- [x] `cwd` eksekusi di `storage/tmp/exec-sandbox/<uuid>` (ter-ignore Git) dan dibersihkan setelah run; env host tidak bocor (diuji dengan variabel probe).
- [x] Diuji klien MCP sungguhan: setelah entri ditambahkan ke `~/.gemini/config/mcp_config.json` (IDE tidak membaca `.mcp.json`) dan IDE di-reload, `validate_syntax` dan `execute_code` terbukti berjalan dari Antigravity (17 Des 2026). Cline: entri ditambahkan, verifikasi panel MCP menunggu pengguna.
- [ ] `make gate` penuh hijau. `tests/test_docs_manifest_drift.py` gagal pada jumlah tool `orchestrator` — sudah ada sebelum adopsi, di luar cakupan proposal ini.

## 7. Hasil Implementasi & Batasan Terverifikasi

**Hardening yang aktif (Unix):** process group sendiri (`setpgid`), `killpg(SIGKILL)` pada timeout, pembatalan, **dan** setelah proses utama keluar normal (menyapu proses cucu), `RLIMIT_CPU` (= timeout + 2 dtk), `RLIMIT_FSIZE` 16 MiB, `RLIMIT_NOFILE` 256, `RLIMIT_AS` 4 GiB, direktori kerja `0700`, batas tunggu pembaca pipe 2 dtk.

**Temuan review yang diperbaiki:**
1. Proses cucu yang memegang pipe memblokir run yang sudah selesai (8 dtk → 0,02 dtk; test regresi `lingering_grandchild_does_not_block_a_finished_run`).
2. Tambah `RLIMIT_AS`; tipe resource kini portabel antara glibc dan libc lain.
3. Test `RLIMIT_FSIZE` kini menegaskan `EFBIG`/`SIGXFSZ`, bukan sekadar exit ≠ 0.

**Batasan yang masih ada:**
- `RLIMIT_NPROC` **sengaja tidak dipasang**: batas ini dihitung per-UID untuk seluruh proses pengguna, sehingga nilai rendah membuat `fork` gagal bagi semua proses `aseps`. Perlindungan fork-bomb yang benar butuh cgroup/PID namespace.
- Proses yang lolos dari process group (`setsid`/`start_new_session`) **tidak ikut terbunuh**; run hanya menunggu pipe maksimal 2 dtk lalu melaporkan output terpotong.
- Tidak ada isolasi network/filesystem selain `cwd`/`HOME`/`TMPDIR`; kode dapat membaca berkas yang bisa dibaca user `aseps`. Untuk kode tak tepercaya, bungkus dengan `bwrap`/container.
- Runtime TypeScript: Node lokal v20.20.2 belum mendukung `--experimental-strip-types`; `execute_code` TS mengembalikan galat jelas sampai `tsx` terpasang atau Node ≥ 22.6.
- `[profile.release]` bawaan arsip (`lto`, `strip`) dihapus karena Cargo mengabaikannya di non-root; root `Cargo.toml` tidak punya profil, jadi build release memakai default. Menambahkannya ke root memengaruhi `rust-crawler` dan `ui-verifier`, sehingga ditunda untuk keputusan terpisah.
