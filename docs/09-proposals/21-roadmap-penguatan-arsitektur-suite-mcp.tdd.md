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

- `bash scripts/ops/mcp_health_check.sh` — **berjalan sampai selesai** (sebelumnya berhenti fatal). Exit `1` dengan `7 error / 10 warning`:
  - Loader resmi memuat 8 variabel; tidak ada nilai kredensial tercetak.
  - PostgreSQL 5432 dan 5433 menerima koneksi; database `mcp` dan `mcp_knowledge` terhubung; Redis merespons; LTM/pgvector `HEALTHY`.
  - `4/11` server menjawab `/health` (core, office, ula, legal) tetapi **semuanya 404 pada `/health/live` dan `/health/ready`**, karena proses berjalan dimuat sebelum commit `3a985c2`.
  - `7/11` server tidak berjalan (profil on-demand) — dilaporkan sebagai warning, bukan kegagalan.
  - Error lain yang bersifat pra-Fase 3 dan tidak diubah: SSE `:8000` mati, Workspace Hygiene gagal (7 symlink `infrastructure/systemd/*` rusak + `CLAIMED_BY_AGENT.md` stale), audit Port Registry melaporkan konflik.
- `python3 scripts/ops/mcp_servers.py status` — `4/11 healthy, 0/11 ready`; empat server hidup ditandai `READY = n/a` (endpoint readiness belum tersedia pada proses lama).
- `python3 scripts/ops/mcp_servers.py health` — JSON memuat `ready: 0`, `not_ready: []`, `readiness_unknown: [core, office, legal, ula]`, `tool_mismatches: []`.
- Verifikasi in-process (tanpa menyentuh layanan): ke-11 modul `servers.*.main` diimpor dan tabel route-nya diperiksa — semuanya memuat `/health`, `/health/live`, dan `/health/ready`. Ini membuktikan **kode**, bukan layanan yang sedang berjalan.

## Batas dan tindak lanjut

- Tidak ada endpoint metrics atau dependency observability baru; tidak ada perubahan database, port, atau deployment.
- Tidak ada pengujian dengan layanan downstream production; propagasi request ID dan retry diuji dengan test doubles.
- **Belum terverifikasi secara operasional**: readiness pada layanan berjalan. Penyebab: proses yang hidup dijalankan sebelum commit `3a985c2` (HTTP 404 pada `/health/ready`). Opsi langkah manusia:
  1. Restart server modular (mis. `python3 scripts/ops/mcp_servers.py restart core office ula legal` atau unit systemd terkait) lalu ulangi `bash scripts/ops/mcp_health_check.sh`.
  2. Untuk readiness Orchestrator, hidupkan Decision (`:8009`) lalu Orchestrator (`:8010`), karena Decision adalah satu-satunya dependensi keras pada manifest.
  3. Bila `SYS_DB_*`/`POSTGRES_*` tidak tersedia pada lingkungan lain, biarkan `SKIP` + warning tampil; jangan mengisi nilai karangan atau mengubah berkas rahasia.
- Tiga kegagalan non-Fase 3 (SSE `:8000`, workspace hygiene, port registry) memerlukan tugas tersendiri; tidak diperbaiki di sini agar perubahan tetap atomik.
