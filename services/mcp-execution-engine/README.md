# MCP Execution Engine (Rust)

Server **Model Context Protocol (MCP)** berbasis Rust yang berfungsi sebagai *execution engine* untuk agen AI — memvalidasi sintaks dan mengeksekusi kode **JavaScript/TypeScript** dan **Python** di dalam sandbox yang ketat.

> **Status: Phase 1–3 selesai + hardening Unix (di hub ini).** Protocol handler MCP, sandbox, `validate_syntax` (tree-sitter), process group kill, dan rlimit — 37 test otomatis + smoke test stdio. Batasan isolasi: lihat `docs/09-proposals/32-adopsi-mcp-execution-engine-rust.md` §7.
>
> `validate_syntax` memakai tree-sitter dan mengembalikan `{ "valid", "issues" }`.

---

## Arsitektur

```mermaid
flowchart TD
    Client["MCP Client<br/>(AI Agent)"] -->|"JSON-RPC per baris (stdin)"| Transport["stdio transport<br/>main.rs"]
    Transport --> Handler{"Protocol Handler<br/>src/protocol/handler.rs"}

    Handler -->|"JSON tidak valid"| E1["-32700 Parse error"]
    Handler -->|"method tak dikenal"| E2["-32601 Method not found"]
    Handler -->|"params salah / tool tak dikenal"| E3["-32602 Invalid params"]
    Handler -->|"initialize"| Init["Capabilities + serverInfo"]
    Handler -->|"tools/list"| List["Katalog tool + JSON Schema"]
    Handler -->|"tools/call"| ArgCheck{"Validasi argumen"}

    ArgCheck -->|"execute_code"| Sandbox["CodeSandbox ✅ Phase 2<br/>workspace.rs → runner.rs"]
    ArgCheck -->|"validate_syntax"| TS["Validator tree-sitter<br/>Phase 3 ✅"]

    TS -->|"invalid"| ToolErr["CallToolResult<br/>isError: true + diagnostics"]
    TS -->|"valid"| Sandbox
    Sandbox --> Output["ExecutionOutput<br/>exit_code, stdout, stderr,<br/>duration_ms, timed_out"]

    Init --> Out["Respons JSON-RPC<br/>stdout — 1 objek per baris"]
    List --> Out
    ToolErr --> Out
    Output --> Out
    E1 --> Out
    E2 --> Out
    E3 --> Out
```

### Alur satu eksekusi (Phase 2)

```mermaid
sequenceDiagram
    autonumber
    participant C as MCP Client (Agent)
    participant H as Protocol Handler
    participant S as CodeSandbox
    participant W as TempWorkspace
    participant P as node / python3

    C->>H: tools/call {name: "execute_code", arguments}
    H->>H: validasi argumen (language, ukuran, timeout)
    H->>S: execute(language, code, stdin, timeout)
    S->>S: cek limit (256 KiB kode, 64 KiB stdin)
    S->>W: create(workspace_root/<uuid>/)
    S->>W: tulis main.js / main.mjs / main.ts / main.py
    S->>S: resolve runtime (node / python3, probe TS)
    S->>P: spawn (piped stdio, env dibersihkan, cwd = run dir)
    P-->>S: stdout / stderr (capped 1 MiB per stream)
    Note over S,P: timeout → SIGKILL + reaping
    S->>W: Drop → hapus direktori (selalu)
    S-->>H: ExecutionOutput
    H-->>C: CallToolResult (teks JSON terstruktur)
```

---

## Struktur proyek

```
mcp-execution-engine/
├── Cargo.toml
├── src/
│   ├── main.rs                 # CLI args, stdio loop, tracing → stderr
│   ├── lib.rs                  # Permukaan crate (lib + bin) agar mudah diuji
│   ├── error.rs                # ServerError → kode error JSON-RPC
│   ├── protocol/
│   │   ├── jsonrpc.rs          # Envelope JSON-RPC 2.0
│   │   ├── mcp.rs              # Tipe MCP + katalog tool (JSON Schema)
│   │   └── handler.rs          # Dispatcher initialize / ping / tools/list / tools/call
│   ├── sandbox/
│   │   ├── mod.rs              # CodeSandbox: orkestrasi, limit, Language, ExecutionOutput
│   │   ├── workspace.rs        # TempWorkspace: dir unik per run + cleanup guard (Drop)
│   │   └── runner.rs           # Resolusi runtime, spawn, timeout, capture stdout/stderr
│   └── validators/
│       └── mod.rs              # validate_syntax() — tree-sitter
├── tests/
│   ├── protocol_test.rs        # 9 uji protokol (tanpa proses eksternal)
│   └── sandbox_test.rs         # 11 uji sandbox (proses node/python sungguhan)
└── scripts/
    └── smoke_test.sh           # Sesi MCP end-to-end lewat binary
```

**Kenapa lib + bin?** `main.rs` tetap tipis (bootstrap + I/O), sementara seluruh logika ada di library sehingga protokol bisa diuji dengan `#[tokio::test]` tanpa men-spawn server.

---

## Sandbox execution engine (Phase 2)

Pipeline setiap `execute_code`:

1. **Limit input** — kode ≤ 256 KiB, stdin ≤ 64 KiB (ditolak sebelum proses apa pun dibuat).
2. **Workspace unik** — `workspace_root/<uuid>/`, dibuat via `TempWorkspace` yang menghapus direktori secara rekursif di `Drop` — berjalan di **semua** jalur keluar: sukses, error, timeout, bahkan pembatalan task.
3. **Tulis sumber** — `main.js` / `main.mjs` / `main.ts` / `main.mts` / `main.py`, tidak pernah ke path bersama.
4. **Resolusi runtime** — lihat tabel strategi di bawah.
5. **Spawn terbatas** — piped stdio, `cwd` = workspace run, environment dibersihkan (hanya `PATH`, `HOME`, `TMPDIR`, `LANG`, `PYTHON*` yang diizinkan — kredensial host tidak bocor ke kode), `kill_on_drop` untuk keselamatan pembatalan.
6. **Timeout keras** — default 10 dtk, maksimum 60 dtk; saat habis: `SIGKILL` lalu reaping. `exit_code: null` menandakan proses dibunuh sinyal.
7. **Capture** — stdout/stderr dibaca konkuren (tidak bisa deadlock pipa penuh), masing-masing dibatasi 1 MiB dan ditandai `output_truncated`.

### Strategi runtime per bahasa

| Bahasa | Urutan percobaan | Catatan |
|---|---|---|
| **Python** | `python3` → `python` | `PYTHONUNBUFFERED=1` — output tidak hilang saat timeout membunuh proses |
| **JavaScript** | `node` | `main.js` (CommonJS) atau `main.mjs` jika snippet memakai `import`/`export` di awal baris |
| **TypeScript** | `node --experimental-strip-types` (Node ≥ 22.6) → `tsx` → `ts-node --transpile-only` | Jika tidak ada yang tersedia → error jelas, bukan kegagalan misterius |

> **Kondisi mesin dev ini:** Node v20.20.2 belum mendukung *type stripping* native (butuh ≥ 22.6), dan `tsx`/`ts-node` tidak terpasang. Jadi `execute_code` untuk `typescript` di sini mengembalikan `isError: true` dengan pesan yang menjelaskan persis apa yang kurang — perilaku yang benar dan teruji (`typescript_runs_or_reports_a_clear_error`). Begitu server dijalankan di mesin dengan Node ≥ 22.6, jalur TypeScript aktif otomatis tanpa perubahan kode.

### Contoh hasil nyata (dari `scripts/smoke_test.sh`)

```jsonc
// execute_code python
{"jsonrpc":"2.0","id":4,"result":{"content":[{"type":"text","text":
"{\n  \"language\": \"python\",\n  \"exit_code\": 0,\n  \"stdout\": \"halo dari Python\\n\",
 \"stderr\": \"\",\n  \"duration_ms\": 37,\n  \"timed_out\": false,\n  \"output_truncated\": false\n}"}]}}

// execute_code python dengan sys.exit(7) — exit non-zero adalah DATA, bukan error
{"exit_code": 7, "stdout": "stdout baris\n", "stderr": "stderr baris\n", ...}

// timeout 1 dtk untuk time.sleep(30)
{"exit_code": null, "stdout": "", "stderr": "", "duration_ms": 1002,
 "timed_out": true, "output_truncated": false}
```

### Isolasi: yang sudah ditegakkan vs Phase 4

| Lapisan | Phase 2 (sekarang) | Phase 4 |
|---|---|---|
| Filesystem | Dir unik per run, `cwd`/`HOME`/`TMPDIR` di dalamnya, auto-delete | Namespace/chroot, read-only system, rlimit ukuran file |
| Environment | `env_clear()` + allow-list | — |
| Waktu | Hard timeout 10–60 dtk, SIGKILL, reaping | — |
| Memori/CPU | — | rlimit / cgroup |
| Proses anak | `kill_on_drop` untuk child utama | Kill seluruh process group |
| Output | Cap 1 MiB per stream | — |

> Eksekusi kode tak terpercaya pada dasarnya berbahaya. Lapisan di atas adalah *defence-in-depth*, **bukan** batas keamanan keras sampai Phase 4 selesai.

---

## Dependency (Cargo.toml)

| Crate | Peran |
|---|---|
| `tokio` (full) | Async runtime: process, io, time, signal |
| `serde` / `serde_json` | Serialisasi JSON-RPC & hasil eksekusi |
| `thiserror` | Error type per layer tanpa boilerplate |
| `tracing` / `tracing-subscriber` | Logging terstruktur, **selalu ke stderr** |
| `uuid` (v4) | Nama direktori workspace unik per eksekusi |
| `tree-sitter` + `tree-sitter-javascript` + `tree-sitter-python` | Validasi sintaks |

---

## Build & jalankan

```bash
cargo build --release
./target/release/mcp-execution-engine --workspace /path/ke/workspace-sandbox
```

Opsi:

| Flag / env | Default | Keterangan |
|---|---|---|
| `--workspace <PATH>` · `MCP_WORKSPACE_ROOT` | `./workspace` | Root direktori sandbox |
| `--timeout <SECS>` · `MCP_EXEC_TIMEOUT_SECS` | `10` | Timeout default per eksekusi (maks. 60 dtk) |
| `MCP_LOG` | `info` | Level log `tracing` (`debug`, `trace`, …) |

### Konfigurasi di klien MCP (Claude Desktop, dll.)

```json
{
  "mcpServers": {
    "execution-engine": {
      "command": "/ABSOLUT/PATH/mcp-execution-engine/target/release/mcp-execution-engine",
      "args": ["--workspace", "/ABSOLUT/PATH/mcp-workspace"],
      "env": { "MCP_LOG": "info" }
    }
  }
}
```

---

## Contoh sesi (transkrip nyata)

**1. Handshake**

```jsonc
// → client
{"jsonrpc":"2.0","id":1,"method":"initialize","params":{
  "protocolVersion":"2025-06-18","capabilities":{},
  "clientInfo":{"name":"my-agent","version":"1.0.0"}}}

// ← server
{"jsonrpc":"2.0","id":1,"result":{
  "protocolVersion":"2025-06-18",
  "capabilities":{"tools":{"listChanged":false}},
  "serverInfo":{"name":"mcp-execution-engine","version":"0.1.0"},
  "instructions":"Execution engine for JavaScript, TypeScript and Python. ..."}}

// → client (notification, tanpa id — server tidak membalas)
{"jsonrpc":"2.0","method":"notifications/initialized"}
```

**2. Eksekusi via `tools/call`**

```jsonc
// → client
{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{
  "name":"execute_code",
  "arguments":{"language":"python","code":"print('halo dari Python')"}}}

// ← server (Phase 2 — sukses)
{"jsonrpc":"2.0","id":3,"result":{"content":[{"type":"text","text":
  "{\"language\":\"python\",\"exit_code\":0,\"stdout\":\"halo dari Python\\n\",
    \"stderr\":\"\",\"duration_ms\":37,\"timed_out\":false,\"output_truncated\":false}"}]}}
```

**3. TypeScript di runtime yang tidak mendukung**

```jsonc
// ← server — isError: true dengan pesan actionable, bukan error transport
{"jsonrpc":"2.0","id":4,"result":{
  "content":[{"type":"text","text":
    "execution failed: TypeScript needs Node.js >= 22.6 (native --experimental-strip-types), or `tsx` / `ts-node` available on PATH"}],
  "isError":true}}
```

---

## Kontrak tool

| Tool | Parameter | Hasil |
|---|---|---|
| `execute_code` | `language` (`javascript` \| `typescript` \| `python`), `code`, `timeout_secs?` (1–60), `stdin?` | JSON `ExecutionOutput`: `exit_code`, `stdout`, `stderr`, `duration_ms`, `timed_out`, `output_truncated` |
| `validate_syntax` | `language`, `code` | JSON `{ "valid": bool, "issues": [{row, column, message}] }` |

Aturan error mengikuti spesifikasi MCP:

- **Masalah protokol** (tool tidak dikenal, argumen tidak valid, method tidak ada) → **JSON-RPC error** (`-32602`, `-32601`, ...).
- **Kegagalan eksekusi** (kode crash, timeout, runtime tidak ada) → **`CallToolResult` dengan `isError: true`** — supaya agen bisa membaca dan memperbaiki sendiri.
- **Exit code non-zero bukan error** — program berjalan normal dan melaporkan kegagalan; itu data, bukan kegagalan infrastruktur.

---

## Keputusan desain penting

1. **stdout suci.** Hanya JSON-RPC yang boleh lewat stdout; `tracing` menulis ke stderr. Kesalahan integrasi MCP paling umum, dicegah di level arsitektur.
2. **Notification tidak pernah dibalas** — termasuk yang malformed, sesuai JSON-RPC 2.0.
3. **Negosiasi versi protokol** — `2024-11-05`, `2025-03-26`, `2025-06-18`; versi tak dikenal dijawab dengan versi terbaru server.
4. **Batch request ditolak eksplisit** — transport stdio MCP adalah satu pesan per baris.
5. **Cleanup berbasis `Drop`** — `TempWorkspace` menghapus direktorinya di semua jalur keluar, termasuk cancellation; tidak bergantung pada urutan `await` yang benar.
6. **Capture konkuren** — stdout/stderr dibaca task terpisah selama proses berjalan; program yang banyak mencetak tidak bisa deadlock.
7. **Env dibersihkan** — kode yang dieksekusi hanya melihat allow-list environment; rahasia host (API key, token) tidak bocor.
8. **`validate_syntax` fail-closed** — kegagalan parser internal dilaporkan sebagai error, bukan "valid".
9. **Pemilihan ekstensi ESM** — JS/TS dengan `import`/`export` dijalankan sebagai `.mjs`/`.mts` supaya sintaks modern bekerja out of the box; sisanya CommonJS `.js`/`.ts`.

---

## Testing

```bash
cargo test                    # 23 test: 9 protokol + 11 sandbox + 3 unit
cargo clippy --all-targets -- -D warnings
scripts/smoke_test.sh         # sesi MCP end-to-end: initialize → tools → eksekusi nyata
```

Uji sandbox memakai proses `node`/`python` sungguhan: capture stdout/stderr, exit code non-zero, stdin piping, ESM, timeout kill, truncation output, cleanup workspace, dan penolakan input oversize. Test otomatis *skip* bila runtime tidak tersedia.

---

## Roadmap

| Phase | Fokus | Status |
|---|---|---|
| **1** | Skeleton proyek, JSON-RPC/MCP handler, `initialize` / `tools/list` / `tools/call` | ✅ |
| **2** | `CodeSandbox`: temp dir per run (`uuid`), spawn runtime, hard timeout, capture, cleanup otomatis, isolasi env | ✅ |
| **3** | `tree-sitter` untuk JS/TS/Python: `validate_syntax()` | ✅ |
| **4** | Hardening Unix: process group kill, rlimit CPU/FSIZE/NOFILE/AS | ✅ (tanpa isolasi network/namespace/cgroup — ditangguhkan) |
