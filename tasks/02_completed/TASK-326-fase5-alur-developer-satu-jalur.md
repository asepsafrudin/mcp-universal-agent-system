# TASK-326: Fase 5 — Alur Developer Satu Jalur (Runbook + Smoke)

**Dibuat:** 2026-11-26
**Status:** COMPLETED 2026-11-26 — `dev_smoke.py` 11/11 server lulus stdio+HTTP; runbook terverifikasi
**Priority:** HIGH
**Assignee:** Cline
**Terkait:** Fase 5 F5.2, TASK-325 (matriks kontrak)

---

## 1. Tujuan

Developer baru dapat: menyiapkan lingkungan, menjalankan **satu** server, memeriksa handshake,
menjalankan tes representatif, dan memeriksa health — tanpa `sudo`, tanpa kredensial, tanpa
mengubah konfigurasi global.

## 2. Keluaran

1. `scripts/ops/dev_smoke.py` — smoke satu jalur dari manifest:
   - `--plan` (tampilkan rencana dari `config/modular-servers.json`), `--quick` (core+memory),
     `--server <id>` (berulang), `--skip-http`, `--json`;
   - stdio: proses terpisah `servers.stdio_runner` via SDK `stdio_client` (initialize + jumlah tools);
   - HTTP: `TestClient` dengan lifespan (health + jumlah tools), proses terpisah per server;
   - exit code 0 hanya bila semua lulus.
2. `docs/02-architecture/26-alur-developer-satu-jalur.md` — runbook 7 bagian + troubleshooting.
3. `servers/tests/test_dev_smoke.py` — 8 tes perencanaan/ringkasan (cepat, tanpa spawn).

## 3. Gap nyata yang ditemukan smoke

| Gejala | Akar | Perbaikan |
|---|---|---|
| HTTP probe `JSONDecodeError` | `TestClient` memakai host `testserver`, ditolak guard host (`400 Invalid host header`) karena `MCP_ALLOWED_HOSTS` tidak dimuat di luar pytest | probe menyuntik `MCP_ALLOWED_HOSTS` (union, tidak menimpa) dan mem-parse body secara defensif |
| `/tools` 0 tool | lifespan tidak berjalan tanpa konteks `TestClient` | probe memakai `with TestClient(app) as client:` |

Keduanya dicatat pada tabel troubleshooting runbook agar tidak terulang.

## 4. Bukti

| Perintah | Hasil |
|---|---|
| `pytest servers/tests/test_dev_smoke.py -q` | 8 passed |
| `python3 scripts/ops/dev_smoke.py --quick` | core + memory: stdio 12/12, HTTP 12/12 |
| `python3 scripts/ops/dev_smoke.py --json` (semua) | **ok=true, 11/11** — core 12, memory 12, knowledge 5, skills 7, document 2, bridge 17, decision 6, orchestrator 5, office 23, ula 9, legal 12 |
| `make lint` | `All checks passed!` |

## 5. Catatan

- Smoke tidak menggantikan matriks kontrak (F5.1): smoke memeriksa **jumlah** dan kesehatan,
  matriks memeriksa **skema** dan penolakan lintas domain.
- `dev_smoke.py` belum masuk `MODULAR_SCRIPTS` (cakupan lint Makefile) — dijadwalkan pada F5.3.
