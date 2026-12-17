# 30 — MCP Execution Engine (Rust)

> **Status:** Aktif (stdio) | **Area:** `services/mcp-execution-engine` | **Diadopsi:** 17 Desember 2026
> **Latar keputusan:** [`09-proposals/32-adopsi-mcp-execution-engine-rust.md`](../09-proposals/32-adopsi-mcp-execution-engine-rust.md)

Server MCP stdio berbasis Rust untuk menjalankan dan memvalidasi snippet **JavaScript, TypeScript, dan Python** dalam direktori sementara terisolasi. Server ini **bukan** bagian suite modular `servers/` (tidak ada di `config/modular-servers.json`, tanpa port, tanpa `ops_mode`); daftar server non-modular ada di [`generated/mcp-stack.md`](../generated/mcp-stack.md) §3.

## Kontrak tool

| Tool | Parameter | Hasil |
|---|---|---|
| `execute_code` | `language` (`javascript`\|`typescript`\|`python`), `code`, `timeout_secs?` (1–60, default 10), `stdin?` | JSON `{language, exit_code, stdout, stderr, duration_ms, timed_out, output_truncated}` |
| `validate_syntax` | `language`, `code` | JSON `{valid, issues:[{row, column, message}]}` (tree-sitter; tidak mengeksekusi) |

Aturan hasil: exit code non-nol adalah **data** (`isError` tidak diset); kegagalan infrastruktur (runtime tidak ada, input terlalu besar) dikembalikan sebagai `isError: true`; masalah protokol memakai error JSON-RPC (`-32602`, `-32601`, `-32700`). Batas input: kode 256 KiB, stdin 64 KiB, output 1 MiB per stream.

## Isolasi yang berlaku (terverifikasi dengan test)

| Lapisan | Mekanisme |
|---|---|
| Environment | `env_clear()` + allow-list (`PATH`, `HOME`, `TMPDIR`, `LANG`, `LC_ALL`, `PYTHON*`); variabel host tidak bocor |
| Filesystem | `cwd`/`HOME`/`TMPDIR` = `storage/tmp/exec-sandbox/<uuid>` (mode `0700`), dihapus via `Drop` pada semua jalur keluar |
| Waktu | Timeout keras; grup proses di-`killpg(SIGKILL)` saat timeout, pembatalan, **dan** setelah proses utama selesai (menyapu proses cucu) |
| Resource (Unix) | `RLIMIT_CPU` = timeout+2 dtk, `RLIMIT_FSIZE` 16 MiB, `RLIMIT_NOFILE` 256, `RLIMIT_AS` 4 GiB |
| Output | Cap 1 MiB per stream; pembaca pipe menunggu maksimal 2 dtk setelah proses selesai |

### Batasan (jangan diasumsikan aman)

- **Bukan batas keamanan untuk kode tak tepercaya.** Tidak ada isolasi network maupun filesystem selain `cwd`; kode dapat membaca berkas yang bisa dibaca user `aseps`.
- Proses yang lolos dari process group (`setsid`/`start_new_session`) tidak ikut terbunuh.
- `RLIMIT_NPROC` sengaja tidak dipasang (dihitung per-UID, akan mematahkan `fork` seluruh proses pengguna); fork-bomb butuh cgroup/PID namespace.
- TypeScript: Node lokal v20.20.2 belum mendukung `--experimental-strip-types`; `execute_code` TS memberi galat jelas sampai `tsx` terpasang atau Node ≥ 22.6. `validate_syntax` TypeScript tetap berfungsi penuh.
- Untuk kode eksternal, bungkus biner dengan `bwrap`/container (Fase 4, belum dikerjakan).

## Build, uji, dan gate

```bash
cargo build --release -p mcp-execution-engine      # biner: target/release/mcp-execution-engine
cargo test -p mcp-execution-engine                 # 37 test (11 unit, 11 protokol, 15 sandbox)
make rust-lint && make rust-test                   # gate workspace (fmt, clippy -D warnings, test)
bash services/mcp-execution-engine/scripts/smoke_test.sh target/release/mcp-execution-engine
```

Profil release (`lto="thin"`, `codegen-units=1`, `strip=true`) didefinisikan di `Cargo.toml` root dan berlaku untuk `rust-crawler`, `ui-verifier`, serta engine ini (biner engine ≈ 4,7 MB).

## Registrasi klien

Biner harus sudah di-build sebelum klien dimuat (`target/` di-ignore Git). Entri yang sama didaftarkan di tiap klien; lokasi file per klien ada di [`generated/mcp-stack.md`](../generated/mcp-stack.md) §4.

```json
"mcp-execution-engine": {
  "command": "/home/aseps/MCP/target/release/mcp-execution-engine",
  "args": ["--workspace", "/home/aseps/MCP/storage/tmp/exec-sandbox"],
  "env": { "MCP_LOG": "info" }
}
```

Cline: pertahankan `autoApprove` kosong untuk `execute_code` (menjalankan kode). `validate_syntax` aman untuk persetujuan otomatis karena hanya membaca.

Opsi CLI: `--workspace <PATH>` / `MCP_WORKSPACE_ROOT`, `--timeout <SECS>` / `MCP_EXEC_TIMEOUT_SECS` (default 10, maks 60), `MCP_LOG` (level `tracing`, selalu ke stderr).

## Troubleshooting

| Gejala | Penyebab umum | Tindakan |
|---|---|---|
| Server tidak muncul di IDE | Entri hanya ada di `.mcp.json`, atau IDE belum di-reload | Tambahkan ke file klien yang benar, reload; cek `~/.gemini/antigravity/mcp/mcp-execution-engine/` |
| Server gagal start | Biner belum di-build / path salah | `cargo build --release -p mcp-execution-engine` |
| Handshake macet | Ada keluaran non-JSON di stdout | Log hanya boleh ke stderr; uji dengan `scripts/smoke_test.sh` |
| `execute_code` TypeScript gagal | Runtime TS tidak tersedia | Pasang `tsx` atau upgrade Node ≥ 22.6; gunakan `validate_syntax` untuk cek sintaks |
| Output terpotong / `output_truncated: true` | Melebihi 1 MiB atau proses cucu menahan pipe | Kurangi keluaran; hindari proses latar belakang di snippet |
| `exit_code: null` | Proses dibunuh sinyal (timeout, `RLIMIT_*`) | Periksa `timed_out` dan `stderr` |

## Rujukan

- Kode: [`services/mcp-execution-engine`](../../services/mcp-execution-engine/) (README crate memuat detail protokol dan transkrip sesi).
- Aturan Rust & gate: skill `rust-engineering`, target `make rust-lint` / `make rust-test`.
