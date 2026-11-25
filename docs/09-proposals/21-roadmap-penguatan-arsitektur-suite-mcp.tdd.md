# Bukti TDD — Fase 3: Reliabilitas dan Observabilitas

## Cakupan dan keputusan

User journey: pemanggil mengirim request ke server MCP, request dapat ditelusuri lewat downstream dengan ID yang tervalidasi, readiness hanya bergantung pada dependensi keras, dan operasi gagal tidak diulang kecuali metadata tool secara eksplisit menyatakan idempoten.

Keputusan pengguna: log JSON tanpa endpoint metrics/dependensi baru; readiness mengikuti dependensi keras manifest; retry dan fallback hanya untuk tool yang ditandai idempoten.

## Bukti RED/GREEN

| Perilaku | Bukti RED | Bukti GREEN | Jaminan |
|---|---|---|---|
| Request ID tervalidasi, masuk ke event request/tool, dan diteruskan ke downstream | Checkpoint tes `5701184`; sebelum implementasi, 19 tes Fase 3 gagal pada readiness, metadata, dan korelasi | `python -m pytest servers/tests/test_observability.py servers/orchestrator/tests/test_orchestrator.py servers/tests/security/test_phase1_core_boundary.py -q` — 116 passed | ID invalid diganti UUID; event JSON mencatat status/durasi tanpa payload/error; header ID sampai pada lookup metadata dan pemanggilan tool downstream |
| Liveness dan readiness dibedakan pada semua entrypoint HTTP | Tes route health gagal sebelum helper bersama ditambahkan | Perintah targeted di atas — 116 passed; `make test` — 376 passed | `/health/live` tetap sehat saat dependency gagal; `/health/ready` memberi 503; Orchestrator hanya memeriksa `config.PLANNING_DEPENDENCY` |
| Tool memiliki metadata idempotensi dengan default aman | Tes metadata gagal sebelum field ditambahkan | Perintah targeted di atas — 116 passed | Metadata default `false`; hanya operasi baca file yang ditandai `true` |
| Retry/fallback hanya memutar ulang operasi idempoten | Tes retry-safe gagal sebelum executor menggunakan metadata; checkpoint tes `5701184` | Perintah targeted di atas — 116 passed | Tool non-idempoten dicoba sekali; kegagalan/missing metadata fail-closed; fallback mensyaratkan metadata idempoten pada server fallback |

Checkpoint implementasi GREEN setelah tes dan lint: dicatat pada commit implementasi Fase 3.

## Peninjauan lanjutan — celah yang ditemukan

Peninjauan ulang pada sesi lanjutan membandingkan implementasi dengan kondisi runtime nyata. Empat celah ditemukan; tidak ada fitur Fase 3 yang ditulis ulang.

| Celah | Bukti sebelum perbaikan | Perbaikan |
|---|---|---|
| `mcp_health_check.sh` tidak memakai loader resmi sehingga berhenti sebelum cek health/readiness | Skrip mencetak `FATAL: SYS_DB_USER not set` lalu `exit 1`; `scripts.load_env.load_env()` ternyata menyediakan `SYS_DB_USER`, `SYS_DB_PASS`, `POSTGRES_USER`, `POSTGRES_PASSWORD` (diperiksa sebagai boolean, tanpa mencetak nilai) | Skrip v2.5 menghidrasi environment lewat loader resmi; kredensial yang tidak tersedia menjadi `SKIP` + warning; ditambahkan probe `/health/live` dan `/health/ready` per port manifest |
| `_ready()` tidak menangani exception probe | Exception pada `readiness_check` diteruskan ke framework (HTTP 500 + traceback) | `503 {"status":"not_ready","reason":"readiness_check_failed"}`, detail exception hanya di log |
| Timeout downstream tidak eksplisit | `call_tool`/`health` memetakan semua kegagalan transport ke `network_error` | `httpx.TimeoutException` → `error_code="timeout"` |
| Alat ops resmi tidak membedakan hidup vs siap | `probe_health` hanya memanggil `/health` | `probe_readiness` + kolom `READY` dan field `ready`/`not_ready`/`readiness_unknown`; `n/a` dipakai bila endpoint belum ada |

## Bukti RED/GREEN peninjauan lanjutan

| Perilaku | Bukti RED | Bukti GREEN |
|---|---|---|
| Exception readiness menjadi status eksplisit tanpa kebocoran | `test_readiness_check_exception_is_reported_as_not_ready` gagal (`KeyError: 'reason'`) | Lulus |
| Klien browser dapat membaca `X-Request-ID` | `test_cors_exposes_request_id_header` gagal (header expose kosong) | Lulus |
| Timeout downstream eksplisit | `test_downstream_timeout_is_reported_explicitly` dan `test_health_probe_timeout_is_reported_explicitly` gagal (`network_error`, `KeyError: 'error_code'`) | Lulus |
| Alat ops membedakan readiness | `6` tes `servers/tests/test_ops_status_probe.py` gagal (`probe_readiness` belum ada) | Lulus |

Perintah RED: `.venv/bin/python -m pytest -q servers/tests/test_observability.py servers/tests/test_ops_status_probe.py servers/orchestrator/tests/test_orchestrator.py` → `10 failed, 30 passed`.

## Validasi akhir

- `.venv/bin/python -m pytest -q servers/tests/test_observability.py servers/tests/test_ops_status_probe.py servers/orchestrator/tests/test_orchestrator.py servers/tests/security/test_phase1_core_boundary.py` — `126 passed`.
- `make test` — `386 passed`, 9 warning deprecation dari dependensi/kode yang sudah ada.
- `make lint` — lulus.
- Lint terarah untuk berkas yang disentuh (termasuk `scripts/ops/mcp_servers.py`) — lulus; `bash -n scripts/ops/mcp_health_check.sh` — lulus.
- Coverage terarah pada modul yang disentuh — 70% total; executor 98%, base 79%, client 61%, main 46%, security primitives 68%. Angka modul gabungan dipengaruhi fungsi lama di berkas luas yang tidak menjadi sasaran fase ini; coverage global 80% tidak dibuktikan dan tidak dikejar dengan tes kode lama.

## Verifikasi operasional (hasil aktual)

- `bash scripts/ops/mcp_health_check.sh` — **berjalan sampai selesai** (sebelumnya berhenti fatal). Loader resmi memuat 8 variabel tanpa mencetak nilai; PostgreSQL 5432/5433 menerima koneksi; database `mcp` dan `mcp_knowledge` terhubung; Redis merespons; LTM/pgvector `HEALTHY`.
- Sebelum restart, `4/11` server menjawab `/health` (core, office, ula, legal) tetapi **semua 404** pada `/health/live` dan `/health/ready` karena proses berjalan dimuat sebelum commit `3a985c2`.
- `scripts/ops/restart_mcp_servers.sh` (baru) memilih jalur restart sesuai pengelola: pidfile → `mcp_servers.py restart`; unit `systemd --user` → `systemctl --user restart`; unit system → dilaporkan manual (butuh `sudo`, dilarang di workspace). `mcp_servers.py restart` tidak dipakai untuk proses systemd tanpa pidfile karena menolak dengan "port already in use".
- `bash scripts/ops/restart_mcp_servers.sh office ula legal` → ketiganya **`OK (live 200, ready 200)`**; `status` menjadi `4/11 healthy, 3/11 ready`; `mcp_health_check.sh` turun dari 7 menjadi **4 error / 10 warning**.
- Propagasi request ID terverifikasi pada layanan berjalan: `GET /health/live` dengan `X-Request-ID: phase3-verify-<ts>-<port>` mengembalikan header identik di `:8017`, `:8018`, `:8019`, dan journal `mcp-office-server` mencatat `{"event":"http_request","request_id":"phase3-verify-...","server":"office","method":"GET","path":"/health/live","status_code":200,"duration_ms":0.6}`. `:8002` (core) tidak mengembalikan header tersebut karena masih kode lama.
- `python3 scripts/ops/mcp_servers.py status` sesudah restart menandai `office/legal/ula` = `ready`, `core` = `n/a`; `health` JSON: `ready: 3`, `not_ready: []`, `readiness_unknown: [core]`.
- Verifikasi in-process (tanpa menyentuh layanan): ke-11 modul `servers.*.main` diimpor dan tabel route-nya diperiksa — semuanya memuat `/health`, `/health/live`, dan `/health/ready`.

## Batas dan tindak lanjut

- Tidak ada endpoint metrics atau dependency observability baru; tidak ada perubahan database, port, atau deployment.
- Tidak ada pengujian dengan layanan downstream production; retry/fallback dan metadata idempotensi tetap diuji dengan test doubles.
- **Belum terverifikasi**: readiness `core` dan readiness rantai penuh Orchestrator. Opsi langkah manusia:
  1. `sudo systemctl restart mcp-core-server.service` (satu-satunya server dengan unit system-level), lalu ulangi `bash scripts/ops/restart_mcp_servers.sh --dry-run` untuk memastikan deteksi pengelola benar.
  2. Hidupkan Decision (`:8009`) lalu Orchestrator (`:8010`); readiness Orchestrator memeriksa Decision sebagai satu-satunya dependensi keras dan harus `503` saat Decision mati.
  3. Bila `SYS_DB_*`/`POSTGRES_*` tidak tersedia pada lingkungan lain, biarkan `SKIP` + warning tampil; jangan mengisi nilai karangan atau mengubah berkas rahasia.
- Tiga kegagalan non-Fase 3 (SSE `:8000`, workspace hygiene, port registry) memerlukan tugas tersendiri; tidak diperbaiki di sini agar perubahan tetap atomik.
