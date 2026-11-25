# TASK-325: Fase 5 — Matriks Tes Kontrak 11 Server × Transport

**Dibuat:** 2026-11-26
**Status:** COMPLETED 2026-11-26 — 22 tes kontrak (11 stdio + 11 HTTP) lulus; 1 gap nyata ditemukan & diperbaiki
**Priority:** HIGH
**Assignee:** Cline
**Terkait:** Fase 5 F5.1, Fase 1 (kontrak & isolasi registry)

---

## 1. Tujuan

Membuktikan setiap server di manifest mematuhi kontrak MCP pada **transport yang didukung**,
tanpa kredensial, jaringan, atau layanan eksternal.

## 2. Implementasi

`servers/tests/test_contract_stdio_matrix.py` (transport nyata via SDK MCP `stdio_client`):

- proses terpisah `python -m servers.stdio_runner <id>` → isolasi registry per server;
- `initialize`: `protocolVersion` terisi, `serverInfo.name == mcp-<id>-server`, kapabilitas `tools` ada;
- `tools/list`: jumlah == `expected_tools` manifest, nama unik, `inputSchema` bertipe `object` + `properties`;
- `tools/call` lintas domain (`read_file`/`memory_save`) → `isError = True`.

`servers/tests/test_contract_http_matrix.py` (ASGI in-process, proses terpisah per server):

- `GET /health` → 200; `GET /tools` → 200 dengan jumlah == manifest;
- `POST /tools/call` lintas domain → `success=false` atau 4xx, tanpa `traceback` pada respons.

## 3. Gap yang ditemukan tes (dan diperbaiki)

Probe awal memakai `TestClient(app)` tanpa konteks, sehingga **lifespan tidak berjalan** dan
`/tools` melaporkan **0 tool** untuk core, memory, decision, orchestrator, office, ula, legal.
Tes menangkapnya sebagai kegagalan nyata (bukan dilonggarkan): probe diperbaiki menjadi
`with TestClient(app) as client:` sehingga registrasi startup ikut diuji. Setelah itu 11/11 lulus.

## 4. Bukti

| Perintah | Hasil |
|---|---|
| `pytest servers/tests/test_contract_stdio_matrix.py -q` | **11 passed** (17,4 dtk) |
| `pytest servers/tests/test_contract_http_matrix.py -q` | **11 passed** (5,1 dtk) |
| `make test` | **513 passed, 1 xfailed** (31,8 dtk) |
| `make lint` | `All checks passed!` |

## 5. Catatan

- Belum ada perbandingan nama tool stdio ↔ HTTP per server (biaya spawn ganda). Yang diuji:
  jumlah sesuai manifest, skema valid, dan penolakan lintas domain pada kedua transport.
- Tes berjalan lokal penuh (`make test` menyertakan `servers/`); tidak butuh kredensial.
