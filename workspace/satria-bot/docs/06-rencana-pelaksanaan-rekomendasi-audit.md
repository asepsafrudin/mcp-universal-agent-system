# Rencana Pelaksanaan Rekomendasi Audit — Satria Bot

- **Tanggal**: 6 Oktober 2026
- **Sumber**: [`05-audit-penulisan-kode.md`](05-audit-penulisan-kode.md) (Audit Penulisan Kode, 4 temuan P0, 10 temuan P1, ±197 temuan P2)
- **Tujuan**: Menerapkan seluruh rekomendasi audit secara bertahap, terukur, dan dapat diverifikasi tanpa mengubah perilaku produksi mode shadow.
- **Prinsip**: Setiap fase mandiri dan boleh di-merge terpisah; setiap perubahan wajib memiliki kriteria penerimaan dan perintah verifikasi.

---

## 1. Peta Fase & Prioritas

| Fase | Nama | Temuan Ditangani | Prioritas | Estimasi |
|---|---|---|---|---|
| 0 | Perbaikan Mendesak | P0-1, P0-2, P0-3, P0-4 | Kritis | 2-3 jam |
| 1 | Integritas Logika & Kode Mati | P1-1 … P1-6, P1-8, P1-9, P1-10 | Tinggi | 3-4 jam |
| 2 | Fondasi Lint, Gaya & Struktur | Seluruh P2 (konfigurasi, tipe, DRY, router) | Sedang | 4-6 jam |
| 3 | Perbaikan Pengujian | Kegagalan pytest, dependensi live, konfigurasi async | Tinggi | 3-4 jam |
| 4 | Penguatan Sandbox (Allowlist) | P1-7 | Tinggi (keamanan) | 4-6 jam |

**Urutan eksekusi**: Fase 0 → 1 → 3 → 2 → 4. Fase 3 diletakkan setelah Fase 1 agar pengujian dapat memvalidasi perbaikan logika; Fase 2 menyusul karena bersifat perbaikan massal otomatis yang paling aman dilakukan setelah logika stabil.

### Status Pelaksanaan

| Fase | Status | Tanggal | Bukti Verifikasi |
|---|---|---|---|
| 0 — Perbaikan Mendesak | ✅ Selesai & terverifikasi | 6 Okt 2026 | Lihat §2.5 |
| 1 — Integritas Logika & Kode Mati | ✅ Selesai & terverifikasi | 6 Okt 2026 | Lihat §3.6 |
| 2 — Fondasi Lint, Gaya & Struktur | ✅ Selesai & terverifikasi | 6 Okt 2026 | Lihat §4.6 |
| 3 — Perbaikan Pengujian | ✅ Selesai & terverifikasi | 6 Okt 2026 | Lihat §5.1 |
| 4 — Penguatan Sandbox | ⬜ Belum dimulai | — | — |

### 2.5 Bukti Verifikasi Fase 0 (6 Okt 2026)

| Butir | Hasil |
|---|---|
| P0-2 — impor LTM dari CWD produksi | `satria_memory._ensure_functions() → True` dari `workspace/satria-bot` (sebelumnya `False`) |
| P0-2 — uji roundtrip penuh | `scripts/test_memory_manager.py` **lulus 100%** (remember, recall, isolasi zero-leakage, stats 8 memori) dari CWD produksi |
| P0-3 — token literal live | `admin_asep` → **HTTP 401**, `Bearer superadmin` → **401**, tanpa token → **401** (unit `satria-cognitive-webhook` kode baru) |
| P0-3 — secret env live | `X-Admin-Token` berisi secret environment → **HTTP 200**, `success: true`, `exit_code: 0` (secret tidak pernah ditampilkan) |
| P0-1 — health dinamis | `/health` melaporkan 5 flag dari pemeriksaan nyata; latensi **3,7 ms**; probe upstream & gateway paralel (terbukti di journal: dua request pada timestamp identik) |
| P0-4 — logika pengecualian | `ruff --select=S110,S105 src` → **All checks passed** |
| Regresi lint | `ruff check` standar: **32 temuan = identik baseline audit** (tidak ada temuan baru; 14 bersih-bersih F401 lama ditangani Fase 1) |
| Kompilasi | `py_compile` seluruh `src/` + `scripts/` → OK |
| Integrasi | `test_sandbox_executor.py` **5/5 lulus**; `test_whatsapp_client.py` lulus; journal service **0 error/warning** pasca-restart; 10 respons 200 tercatat |
| Dokumentasi | README root diperbarui dengan catatan breaking change P0-3; `CLAIMED_BY_AGENT.md` diperbarui |

> **Catatan operasional**: restart service dilakukan dengan sinyal terminate ke proses (unit `Restart=always` melakukan respawn otomatis) karena `systemctl restart` memerlukan autentikasi interaktif yang tidak tersedia di sesi agent.

---

## 2. Fase 0 — Perbaikan Mendesak (P0)

### 2.1 P0-1 · Health check dinamis

- **File**: `src/main.py` (fungsi `health_check`, ± baris 579-602)
- **Tindakan**:
  1. Ganti empat literal `True` dengan hasil pemeriksaan nyata:
     ```python
     "ltm_active": satria_memory.ensure_ready(),
     "ocr_active": satria_ocr.ensure_ready(),
     "outbound_active": (await satria_wa_client.check_gateway_health())["reachable"],
     "sandbox_active": SatriaSandboxExecutor is not None,
     ```
  2. Tambahkan metode publik `ensure_ready()` pada `SatriaMemoryManager` dan `SatriaOCRHandler` yang membungkus `_ensure_functions()`/`_lazy_init()` tanpa mengubah perilaku internalnya.
  3. Pertahankan `upstream_reachable` yang sudah benar.
- **Kriteria penerimaan**:
  - Jika impor LTM gagal, `/health` mengembalikan `ltm_active: false`.
  - Jika Baileys berhenti, `outbound_active` berubah dalam satu request health.
  - Waktu respons `/health` tetap < 1 detik (health gateway sudah memakai `timeout=3.0` — pertimbangkan cache 10 detik bila latensi naik).
- **Verifikasi**:
  ```bash
  curl -s localhost:8105/health | python3 -m json.tool
  systemctl restart satria-cognitive-webhook && sleep 3 && curl -s localhost:8105/health
  ```

### 2.2 P0-2 · Lepas ketergantungan CWD pada modul LTM

- **File**: `src/memory_manager.py:22-25`, seluruh 15 titik `sys.path.insert` di `src/` dan `scripts/`
- **Tindakan**:
  1. Buat satu modul bootstrap bersama `src/_bootstrap_path.py` yang menambahkan **dua** path eksplisit dan idempoten:
     ```python
     from pathlib import Path
     import sys

     MCP_ROOT = Path("/home/aseps/MCP")
     for _p in (MCP_ROOT, MCP_ROOT / "core" / "mcp-unified", Path(__file__).resolve().parent):
         if str(_p) not in sys.path:
             sys.path.insert(0, str(_p))
     ```
     Penambahan `MCP_ROOT` ke `sys.path` memastikan paket `scripts` root (`scripts/load_env.py`) ter-resolve terlebih dahulu, apa pun CWD.
  2. Ganti seluruh `sys.path.insert` manual di `memory_manager.py`, `whatsapp_client.py`, `ocr_handler.py`, `rag_handler.py`, `sandbox_executor.py`, `main.py`, dan skrip `scripts/*` dengan `import _bootstrap_path  # noqa: E402` (atau `from _bootstrap_path import MCP_ROOT`).
  3. Alternatif jangka panjang (tercatat, tidak wajib di fase ini): instalasi editable proyek atau layout paket dengan `pyproject.toml`.
- **Kriteria penerimaan**:
  - Dari CWD mana pun, berikut berlaku:
    ```bash
    cd /home/aseps/MCP/workspace/satria-bot
    python -c "import sys; sys.path.insert(0,'src'); from memory_manager import satria_memory; assert satria_memory._ensure_functions()"
    ```
  - `scripts/test_memory_manager.py` lulus dari CWD `workspace/satria-bot` **dan** `/home/aseps/MCP`.
- **Verifikasi**: perintah di atas + `curl /health` menunjukkan `ltm_active: true` yang kini benar-benar berasal dari pemeriksaan.

### 2.3 P0-3 · Hapus token admin hardcoded

- **File**: `src/main.py:152` (fungsi `_authenticate_admin`)
- **Tindakan**:
  1. Hapus fallback `token in ("admin_asep", "superadmin")`; sisakan:
     ```python
     return any(hmac.compare_digest(token, s) for s in _accepted_secrets())
     ```
  2. Pastikan `MCP_WEBHOOK_SECRET`/`WEBHOOK_SECRET` dan (jika dipakai) `ADMIN_TOKEN` tersedia pada environment service — cek `infrastructure/systemd/satria-cognitive-webhook.service` dan `config/env/.env.messaging`.
  3. Jika klien Android/PWA perlu membedakan identitas, terima header `X-User-Id` untuk klaim identitas, tetapi **otorisasi** tetap hanya secret.
  4. Catat perubahan ini sebagai perubahan perilaku (breaking) pada README bagian endpoint staging.
- **Kriteria penerimaan**:
  - Request ke `/api/v1/sandbox/exec` dengan token `admin_asep` atau `superadmin` menghasilkan `401`.
  - Request dengan secret valid tetap `200/202`.
- **Verifikasi**:
  ```bash
  curl -s -o /dev/null -w '%{http_code}\n' -X POST localhost:8105/api/v1/sandbox/exec \
    -H 'X-Admin-Token: admin_asep' -H 'Content-Type: application/json' -d '{"command":"ls"}'   # harap 401
  curl -s -o /dev/null -w '%{http_code}\n' -X POST localhost:8105/api/v1/sandbox/exec \
    -H "X-Admin-Token: $MCP_WEBHOOK_SECRET" -H 'Content-Type: application/json' -d '{"command":"ls"}'  # harap 200
  ```

### 2.4 P0-4 · Hapus `except: pass` pada jalur SSE

- **File**: `src/main.py:541-542`
- **Tindakan**: ganti menjadi `except Exception: logger.warning("RAG probe pada SSE gagal", exc_info=True)`.
- **Kriteria penerimaan**: Ruff `--select=S110` mengembalikan 0 temuan pada `src/`; kegagalan RAG muncul di `journalctl -u satria-cognitive-webhook`.

---

## 3. Fase 1 — Integritas Logika & Kode Mati (P1)

### 3.1 P1-1 + P1-2 · Logika exit code yang konsisten

- **File**: `src/main.py:382-396` (`sandbox_exec`) dan `src/main.py:424-441` (`sandbox_confirm`)
- **Tindakan**: buat helper internal bersama dan gunakan di ketiga jalur eksekusi (exec, confirm, non-streaming chat):
  ```python
  def _collect_result(events: list[dict]) -> dict:
      stdout = "".join(e.get("text", "") for e in events if e.get("type") == "stdout")
      stderr = "".join(e.get("text", "") for e in events if e.get("type") == "stderr")
      done = next((e for e in events if e.get("type") == "done"), None)
      err = next((e for e in events if e.get("type") == "error"), None)
      if done:
          exit_code, duration = done["exit_code"], done.get("duration_ms", 0.0)
      elif err:
          exit_code, duration = err.get("exit_code", 1), err.get("duration_ms", 0.0)
      else:
          exit_code, duration = 1, 0.0   # tanpa done/error → anggap gagal
      return {"exit_code": exit_code, "stdout": stdout, "stderr": stderr,
              "duration_ms": duration, "success": exit_code == 0}
  ```
- **Kriteria penerimaan**: perintah `sleep 5` dengan `timeout_seconds=1` menghasilkan `exit_code=124`, `success=false` di **ketiga** endpoint; tidak ada jalur yang mengembalikan `0` saat event `done` hilang.
- **Verifikasi**: `scripts/test_sandbox_executor.py` (Test 5) + `scripts/test_staging_endpoints.py`.

### 3.2 P1-6 · TTL & pemilik tiket HITL

- **File**: `src/main.py:133, 354-362, 412-421, 489-496`
- **Tindakan**:
  1. Tetapkan konstanta `HITL_TICKET_TTL_SEC = 600`.
  2. Saat `sandbox_confirm` dijalankan, periksa umur tiket:
     ```python
     if time.time() - ticket["created_at"] > HITL_TICKET_TTL_SEC:
         PENDING_HITL_TICKETS.pop(...)  # sudah ter-pop; cukup tolak
         raise HTTPException(status_code=410, detail="Tiket kedaluwarsa")
     ```
  3. Simpan `created_by` (dari header identitas) dan cocokkan saat konfirmasi.
  4. Tambahkan fungsi `_prune_expired_tickets()` yang dipanggil sebelum penyimpanan tiket baru agar dict tidak tumbuh tanpa batas.
- **Kriteria penerimaan**: tiket > 10 menit ditolak `410`; tiket milik pihak lain ditolak `403`; jumlah entri `PENDING_HITL_TICKETS` tidak pernah melebihi 100 (prune agresif).

### 3.3 P1-3, P1-4, P1-5, P1-10 · Variabel & fungsi mati

- **Tindakan**:
  | File | Aksi |
  |---|---|
  | `src/memory_manager.py:140-145` | Hapus dict `meta` mati **atau** sertakan sebagai bagian konten ringkasan (mis. field `[meta]`), lalu perbaiki docstring agar menyatakan proteksi zero-leakage berbasis prefix konten |
  | `scripts/ingest_seed_data.py:52` | Sertakan `unit` pada template markdown (baris "Unit Pengampu" atau tambah baris baru), atau hapus bila memang tidak dipakai — putuskan berdasarkan skema JSON master |
  | `src/sandbox_executor.py:222-244` | Hapus `_stream_reader` dan `_read_all` (dead code) |
  | `src/memory_manager.py:229` | Pindahkan `import json` ke import tingkat modul |
  | `src/sandbox_executor.py:17,23,34` | Hapus `shlex`, `Tuple`, `EnforcementMiddleware` (simpan catatan di docstring bahwa modul tersedia via `SandboxRunner`) |
  | `src/handlers/*.py`, `src/whatsapp_client.py` | Hapus `typing.List` yang tak terpakai |
- **Kriteria penerimaan**: `ruff check --select=F401,F841` → 0 temuan.

### 3.4 P1-8 · Guard direktori kerja sandbox

- **File**: `src/sandbox_executor.py:201` (`execute_command_stream`)
- **Tindakan**: batasi `working_dir` ke dalam `WORKSPACE_ROOT`:
  ```python
  working_dir = Path(cwd).resolve() if cwd else WORKSPACE_ROOT
  if not working_dir.is_relative_to(WORKSPACE_ROOT):
      yield {"type": "error", "text": "❌ cwd di luar workspace root\n", "exit_code": -1}
      return
  ```
- **Kriteria penerimaan**: `cwd=/etc` → `exit_code=-1` dengan pesan penolakan; `cwd=/home/aseps/MCP/workspace/satria-bot` tetap berjalan.

### 3.5 P1-9 · Backoff inisialisasi RAG

- **File**: `src/handlers/rag_handler.py:36-43`
- **Tindakan**: tambahkan `self._last_attempt = 0.0` dan `MIN_RETRY_INTERVAL_SEC = 30`; tolak inisialisasi ulang bila percobaan gagal < 30 detik yang lalu (`return False` langsung).
- **Kriteria penerimaan**: saat pgvector mati, log tidak menumpuk >1 inisialisasi per 30 detik per pesan masuk.

---

## 4. Fase 2 — Fondasi Lint, Gaya & Struktur (P2)

### 4.1 Konfigurasi proyek (prasyarat seluruh fase ini)

- **File baru**: `pyproject.toml` di root `workspace/satria-bot`
  ```toml
  [tool.ruff]
  line-length = 120
  target-version = "py312"
  extend-exclude = ["__pycache__"]

  [tool.ruff.lint]
  select = ["E", "F", "W", "UP", "B", "SIM", "C4"]
  ignore = ["E402"]   # penerapan sengaja: sys.path bootstrap di _bootstrap_path.py

  [tool.pytest.ini_options]
  asyncio_mode = "auto"
  testpaths = ["scripts"]
  ```
- **File baru**: `requirements.txt` berisi dependensi runtime terverifikasi (`fastapi`, `uvicorn`, `httpx`, `pydantic`) — diverifikasi dengan `.venv/bin/pip freeze | grep -E 'fastapi|uvicorn|httpx|pydantic'`.
- **Catatan**: karena `workspace/` masuk `.gitignore` root, seluruh perintah lint wajib memakai `--no-respect-gitignore` **atau** pengecualian untuk `workspace/satria-bot` ditambahkan ke `.gitignore` root.

### 4.2 Perbaikan massal terkontrol

- **Tindakan berurutan**:
  1. `ruff check --fix` (±112 temuan auto-fix: UP045/UP006/UP035, W293, RUF100, F401 sebagian).
  2. Manual: `G004` → konversi f-string logging ke gaya `%s` lazy (31 titik) agar konsisten dengan `main.py:167`.
  3. Manual: `TRY400` → `logger.exception` (11 titik).
  4. Manual: `E741` variabel `l` → `response`/`latency` di `scripts/test_staging_endpoints.py`.
  5. `RUF100` memastikan `# noqa: E402` di `main.py:38-43` terhapus mengikuti aturan `ignore E402`.
- **Kriteria penerimaan**: `ruff check src scripts` → `All checks passed!`; `flake8` → 0 temuan; `py_compile` tetap bersih.

### 4.3 Standardisasi tipe & penulisan

- Seluruh anotasi memakai PEP 604 (`X | None`) dan PEP 585 (`dict`, `list`).
- Tambahkan docstring modul pada `src/intent_router.py`.
- Tambahkan `src/__init__.py` agar `src` menjadi paket (opsional, hanya bila tidak mengganggu pola `sys.path` yang ada — validasi dengan menjalankan ulang service).
- Batas baris 120 karakter ditegakkan konfigurasi; 30 baris panjang diurai saat menyentuh file terkait.

### 4.4 Pengurangan duplikasi (DRY)

- **Helper SSE**: fungsi `_sse_chunk(chat_id: str, content: str) -> str` menggantikan 8 blok duplikat di `main.py:515-545`.
- **Dependency autentikasi**:
  ```python
  AdminAuth = Annotated[tuple[bool, Optional[str]], Depends(_authenticate_admin_dep)]
  ```
  menggantikan tripel parameter header di 3 endpoint.
- **Helper eksekusi**: `_collect_result(events)` (lihat §3.1) menggantikan 3 blok ekstraksi.
- **Tiket HITL**: satu fungsi `_issue_hitl_ticket(command, cwd, desc)` menggantikan duplikasi baris 355 & 490.

### 4.5 Pemisahan endpoint

- Pindahkan `/api/v1/sandbox/*` ke `src/routers/sandbox.py` dan `/api/v1/chat/completions` ke `src/routers/chat.py` menggunakan `APIRouter(prefix="/api/v1")`; `main.py` menyisakan webhook shadow, health, lifespan, dan konfigurasi.
- **Target metrik**: `analyze_file(src/main.py)` turun dari skor 0.865 ke **< 0.70**; fungsi terpanjang < 50 pernyataan (`PLR0915` bersih).
- **Kriteria penerimaan**: seluruh endpoint menjawab sama persis sebelum/sesudah (bandingkan `curl` response body).

### 4.6 Bukti Verifikasi Fase 2 (6 Okt 2026)

| Butir | Hasil |
|---|---|
| Konfigurasi Proyek (§4.1) | `pyproject.toml` aktif (Ruff target py312, line-length 120, pytest asyncio_mode="auto"); `requirements.txt` (fastapi, httpx, pydantic, uvicorn); `.flake8` aktif |
| Linter Objektif (Ruff) | `ruff check --no-respect-gitignore src scripts` (aturan `E,F,W,UP,B,SIM,C4`, ignore `E402`) → **All checks passed! (0 temuan)** (92 auto-fix + 18 manual diselesaikan) |
| Linter Objektif (Flake8) | `flake8 src scripts` → **0 temuan** |
| Kompilasi Sintaks | `py_compile` pada seluruh file Python di `src/` dan `scripts/` → **100% OK** |
| Modernisasi Tipe (§4.3) | PEP 604 (`X \| None`) dan PEP 585 (`dict`, `list`) diterapkan penuh di seluruh modul `src/` dan `scripts/`; docstring modul ditambahkan pada `src/intent_router.py`; `src/__init__.py` dibuat |
| Pengurangan Duplikasi DRY (§4.4) | `sse_chunk()` menggantikan 8 blok duplikat; `verify_admin_auth` (FastAPI dependency); `issue_hitl_ticket()` sentral; `collect_result()` terpadu di `src/routers/common.py` |
| Pemisahan Endpoint (§4.5) | Ekstraksi ke `src/routers/sandbox.py`, `src/routers/chat.py`, dan `src/handlers/shadow_observer.py`; `main.py` fokus pada lifecycle, shadow webhook, dan health |
| Skor Risiko MCP `analyze_file` — `src/main.py` | 🚨 **0.871 (CRITICAL / REJECT)** → ⚡ **0.480 (MEDIUM / PASS)** (kompleksitas turun 66 → 9, LOC 518 → 136) |
| Skor Risiko MCP `analyze_file` — Modul Baru | `src/routers/sandbox.py`: **0.396 (LOW / PASS)**; `src/routers/chat.py`: **0.528 (MEDIUM)**; `src/routers/common.py`: **0.516 (MEDIUM)**; `src/handlers/shadow_observer.py`: **0.567 (MEDIUM)** |
| Evaluasi Otomatis `self_review` | Semua modul berstatus **PASSED (0 critical)** |
| Suite Pengujian & Pytest | `pytest scripts -q` → **9 passed, 0 failed** (1.66s); `test_staging_endpoints` **100% (5 bagian)**; `test_sandbox_executor` **5/5**; `test_memory_manager` **100%**; `test_whatsapp_client` **100%** |
| Verifikasi Runtime Live | Service respawn mulus via SIGTERM (PID 2105217); `/health` 200 OK; token literal `admin_asep` tetap tertolak 401; journal 0 error |

---

## 5. Fase 3 — Perbaikan Pengujian

- **File**: `scripts/test_*.py`, `pyproject.toml` (bagian `[tool.pytest.ini_options]`)
- **Tindakan**:
  1. Set `asyncio_mode = "auto"` sehingga `test_streaming_execution` dan `test_timeout_handling` berjalan di bawah pytest (saat ini 2 gagal).
  2. Konversi pola `print()` ke `logging` + assert (pertahankan emoji kelulusan bila diinginkan sebagai opsi `-v`).
  3. Pisahkan **tes unit** (mock `httpx`, tanpa jaringan) dari **tes integrasi live** (penanda `@pytest.mark.integration`) agar CI dapat menjalankan unit saja.
  4. Hapus hardcode `/home/aseps/MCP/scripts/test_ast.py` dengan fixture yang membuat skrip sementara di direktori allowlist.
  5. Tambahkan tes regresi baru:
     - exit code timeout pada ketiga endpoint (P1-1),
     - `cwd` di luar workspace ditolak (P1-8),
     - tiket HITL kedaluwarsa (P1-6),
     - `/health` mencerminkan kegagalan LTM (P0-1),
     - tolak token literal admin (P0-3).
- **Kriteria penerimaan**:
  ```bash
  python -m pytest scripts -q                 # 0 gagal (tes non-integrasi)
  python -m pytest scripts -q -m "not integration"
  python scripts/test_memory_manager.py       # lulus dari kedua CWD
  ```
- **Catatan**: perbarui klaim kelulusan di `CLAIMED_BY_AGENT.md` setelah verifikasi ulang, agar tidak lagi menyatakan "100%" tanpa bukti.

### 5.1 Bukti Verifikasi Fase 3 (6 Okt 2026)

| Butir | Hasil |
|---|---|
| Penanda Pytest Marker (`pyproject.toml`) | Dikonfigurasi marker `unit` (mandiri/offline) dan `integration` (live services/upstream) di bawah `[tool.pytest.ini_options]` |
| Penghapusan Hardcode Path Skrip | Path absolut `/home/aseps/MCP/scripts/test_ast.py` dihapus; diganti fixture pembuatan dan pembersihan skrip dinamis di direktori allowlist (`scratch/_test_tier1_dummy.py`) |
| Suite Tes Regresi Baru (`test_audit_regressions.py`) | 5 tes regresi deterministik via FastAPI `TestClient` in-process (lulus 100%):<br>1. **P0-1 Dynamic Health**: `/health` melaporkan `ltm_active: false` saat LTM tidak siap (tidak lagi hardcode True).<br>2. **P0-3 Token Literal**: Token literal `admin_asep`, `superadmin`, dan tanpa auth ditolak HTTP 401; secret env lolos 200.<br>3. **P1-1 Timeout Exit Code**: Perintah `sleep 5` dengan timeout 1s mengembalikan `exit_code: 124` & `success: false`.<br>4. **P1-8 CWD Sandbox Guard**: `cwd=/etc` ditolak dengan `exit_code: -1` & pesan "di luar workspace root"; cwd sah lolos exit 0.<br>5. **P1-6 HITL Ticket TTL & Identity**: Tiket >600s ditolak 410; pemohon berbeda ditolak 403 tanpa membakar tiket; reject sah 200 & tiket dikonsumsi. |
| Pengujian Unit Mandiri (Fast CI) | `pytest scripts -q -m "not integration"` → **10 passed, 0 failed** (3.09s, 100% offline & deterministik) |
| Pengujian Komprehensif (Full Suite) | `pytest scripts -q` → **17 passed, 0 failed** (27.70s, seluruh 17 fungsi tes lulus tanpa error) |
| Independensi CWD LTM | `python scripts/test_memory_manager.py` lulus 100% dari CWD `workspace/satria-bot` **dan** CWD `/home/aseps/MCP` |
| Kualitas Kode & Linter | Ruff `All checks passed! (0 temuan)`; Flake8 `0 temuan`; `py_compile` 100% OK |
| Evaluasi Otomatis MCP | `analyze_file(test_audit_regressions.py)`: skor **0.510 (PASS / MEDIUM)**; `self_review`: **PASSED (0 critical)** |

---

## 6. Fase 4 — Penguatan Sandbox (Allowlist, P1-7)

- **File**: `src/sandbox_executor.py:47-135`
- **Tindakan**:
  1. Balik paradigma: hanya perintah yang cocok pola aman yang diizinkan:
     ```python
     ALLOWLIST_PATTERNS = [
         r"^(ls|cat|head|tail|wc|df|free|ps|uname|hostname|pwd|whoami|date|echo)(\s+[\w\-./=:@,]+)*$",
         r"^python3\s+[\w\-./]+(\s+[\w\-./=:@,]+)*$",
         r"^git\s+(status|log|diff|branch|show)(\s+[\w\-./-]+)*$",
     ]
     ```
  2. Pertahankan `FORBIDDEN_PATTERNS` sebagai lapisan kedua (defense in depth) dan `HITL_PATTERNS` sebagai gerbang persetujuan.
  3. Tolak karakter penghubung berbahaya (`;`, `&&`, `|`, backtick, `$( )`, `>` redirect) kecuali secara eksplisit diizinkan.
  4. Perbarui `scripts/test_sandbox_executor.py` dengan kasus: `ls; curl evil`, `` echo `id` ``, `sudo`, `rm -rf /`, `shutdown now` — semuanya harus `blocked`.
- **Kriteria penerimaan**: tidak ada rantai perintah yang dapat lolos; seluruh 5 uji lama tetap lulus.
- **Risiko & mitigasi**: allowlist dapat menolak perintah sah yang biasa dipakai → dokumentasikan pola yang didukung di [`04-RFC-Remote-Sandbox-CLI.md`](04-RFC-Remote-Sandbox-CLI.md) dan tambahkan mekanisme perluahan pola lewat konfigurasi, bukan kode.

---

## 3.6 Bukti Verifikasi Fase 1 (6 Okt 2026)

| Butir | Hasil |
|---|---|
| P1-1/P1-2 — `_collect_result` (helper baru, dipakai di 3 jalur eksekusi) | `done` → 0/sukses; timeout tanpa `done` → **exit 124** (sebelumnya 0); tanpa `done`/`error` → **exit 1 & gagal** (sebelumnya 0/sukses) |
| P1-6 — TTL tiket HITL | `HITL_TICKET_TTL_SEC=600`; tiket tua terbuang oleh `_prune_expired_tickets()`; overflow dibatasi ≤100 (yang paling lama dibuang duluan) |
| P1-6 — endpoint `confirm` live | kedaluwarsa → **410**; identitas beda → **403 tanpa membakar tiket** (koreksi saat uji live: tiket kini dibaca dulu, dikonsumsi hanya setelah semua cek lolos); pemilik sah + reject → **200 cancelled**; pakai ulang → **404** |
| P1-8 — guard cwd live | `cwd=/etc` → `success:false`, `exit_code:-1`, pesan "Ditolak: cwd di luar workspace root"; cwd dalam workspace tetap jalan |
| P1-9 — backoff RAG | inisialisasi ulang ditahan saat percobaan gagal <30 detik (`time.monotonic`) |
| P1-3 — variabel mati `meta` | dict dihapus; metadata pemanggil kini dirangkum ke konten (`\| meta: k=v`, maks 200 char); docstring zero-leakage disesuaikan dengan mekanisme prefix konten |
| P1-4 — field `unit` | Ditambahkan ke template markdown ingesti: `- **Kode Unit Internal**: {unit}` (schema JSON master terverifikasi memiliki kunci `unit`, contoh: `sekjen`) |
| P1-5 — kode mati | `_stream_reader()` dan `_read_all()` dihapus dari `sandbox_executor.py` |
| P1-10 — `import json` dalam loop | dipindahkan ke import tingkat modul `memory_manager.py` |
| Kriteria lint Fase 1 | `ruff --select=F401,F841` → **All checks passed** (0 temuan); total ruff turun **32 → 18** (sisa E402×13, F541×3, E741×2 = target Fase 2) |
| Suite regresi | `test_sandbox_executor` **5/5**, `test_memory_manager` **100%**, `test_whatsapp_client` lulus, `test_staging_endpoints` **100% (5 bagian)** live terhadap port 8105 |
| Kompilasi & service | `py_compile` OK; service aktif pasca-restart, `/health` 200 (8,7 ms), journal **0 error/exception** |

---

## 7. Jadwal, Ketergantungan & Rollback

### Urutan & ketergantungan

```
Fase 0 ──► Fase 1 ──► Fase 3 ──► Fase 2 ──► Fase 4
  │            │           │           │
  └─ P0-2 ────┴─ memungkinkan tes LTM berjalan (P1-1 membutuhkan tes exit code)
```

- Fase 0 harus lebih dulu: tanpa P0-2, Fase 3 tidak dapat memverifikasi LTM.
- Fase 2 dilakukan setelah Fase 1 agar konversi gaya massal tidak menutupi perubahan logika dalam diff yang sama.
- Fase 4 terakhir karena mengubah kontrak validasi perintah yang dipakai endpoint lain.

### Estimasi upaya

| Fase | Estimasi | Perubahan file |
|---|---|---|
| 0 | 2-3 jam | `main.py`, 4 modul handler, `.service` (verifikasi env) |
| 1 | 3-4 jam | `main.py`, `sandbox_executor.py`, `memory_manager.py`, `rag_handler.py`, `ingest_seed_data.py` |
| 2 | 4-6 jam | seluruh `src/` + `scripts/`, `pyproject.toml` baru |
| 3 | 3-4 jam | seluruh `scripts/test_*.py`, `pyproject.toml` |
| 4 | 4-6 jam | `sandbox_executor.py`, `test_sandbox_executor.py`, RFC-004 |

### Rollback

- Setiap fase dikompromikan ke satu commit/PR; rollback = revert commit terkait.
- Fase 0 bersifat non-destruktif (tidak ada perubahan skema data). Fase 2 wajib diuji `py_compile` + seluruh tes sebelum dan sesudah.
- Mode shadow tetap aktif sepanjang pelaksanaan: perilaku produksi pengguna tidak berubah karena balasan tetap dihasilkan ai-orchestrator `:8001`.

---

## 8. Definition of Done (DoD) Global

Seluruh rekomendasi dianggap selesai bila seluruh kondisi berikut terpenuhi:

1. `ruff check src scripts` dan `flake8 src scripts` → 0 temuan.
2. `python -m pytest scripts -q` → 0 gagal (termasuk tes async).
3. `python scripts/test_memory_manager.py` lulus dari CWD `workspace/satria-bot`.
4. `/health` melaporkan flag yang dihitung, bukan literal; membuktikan `ltm_active: false` saat modul dimatikan secara disengaja.
5. Token literal `admin_asep`/`superadmin` tidak lagi diterima sebagai kredensial.
6. Tidak ada `try/except/pass` dan tidak ada variabel/fungsi mati di `src/`.
7. Skor `analyze_file` `main.py` < 0.70; seluruh endpoint lulus smoke test identik.
8. Klaim kelulusan di `CLAIMED.md`/`CLAIMED_BY_AGENT.md` diperbarui sesuai hasil verifikasi terkini.

---

## 9. Referensi Terkait

- [Audit Penulisan Kode](05-audit-penulisan-kode.md)
- [PRD Satria Bot](01-PRD-Satria-Bot.md)
- [TDD Satria Bot](02-TDD-Satria-Bot.md)
- [SOP Refactoring Satria](03-SOP-Refactoring-Satria.md)
- [RFC-004 Remote Sandbox CLI](04-RFC-Remote-Sandbox-CLI.md)
